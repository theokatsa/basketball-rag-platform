import json
import logging
import socket
import time
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import DATABASE_URL

log = logging.getLogger(__name__)

# Eight connections stay open: one player profile asks for six things at once, and connections beyond the pool are
# opened and closed for every request. Supabase's session pooler allows about fifteen per project, so 8 + 4 fits.
engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_size=8, max_overflow=4, pool_recycle=1800)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

_DEFAULT_HOST = make_url(DATABASE_URL).host
# The last address each host name resolved to, kept on disk (.runtime is git-ignored) so a restart during a
# failed lookup still connects.
_CACHE = Path(__file__).resolve().parents[2] / ".runtime" / "db_address.json"


def _load_known() -> dict[str, str]:
    try:
        return json.loads(_CACHE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_known_address: dict[str, str] = _load_known()


def _remember(host: str, address: str) -> None:
    if _known_address.get(host) == address:
        return
    _known_address[host] = address
    try:
        _CACHE.parent.mkdir(exist_ok=True)
        _CACHE.write_text(json.dumps(_known_address), encoding="utf-8")
    except OSError:
        pass  # memory still has it


def _resolve(host: str, port: int, tries: int = 3) -> str | None:
    for attempt in range(tries):
        try:
            found = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            return next((f[4][0] for f in found if f[0] == socket.AF_INET), found[0][4][0])
        except OSError as error:
            last = error
            if attempt + 1 < tries:
                time.sleep(0.25 * (attempt + 1))
    log.warning("Name lookup for %s failed %d times (%s)", host, tries, last)
    return None


@event.listens_for(engine, "do_connect")
def _connect_by_known_address(dialect, connection_record, cargs, cparams):
    """The name lookup of the database host fails now and then on some networks ("Temporary failure in name
    resolution", "Bad DNS packet"), and every new connection needs one. Each connection looks the name up (with
    two quick retries); when that still fails, it connects to the address that worked last time instead of failing
    the request. libpq keeps the host name for TLS and uses hostaddr only to reach the server."""
    host = cparams.get("host") or _DEFAULT_HOST
    if not host or "hostaddr" in cparams:
        return
    known = _known_address.get(host)
    address = _resolve(host, cparams.get("port") or 5432, tries=1 if known else 3)
    if address:
        _remember(host, address)
    elif known:
        address = known
        log.warning("Using the last known address for %s", host)
    else:
        return  # never resolved: let the driver try, and report, as before
    cparams["hostaddr"] = address


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
