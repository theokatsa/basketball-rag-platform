"""A cache of whole answers for the pages that depend only on the data (2026-12-17, scaling part C).

The statistics change when a season is loaded, not between two requests, yet every request computed them again: a
player's seasons took 0.5 s, the season totals 1.1 s, similar players 2.6 s, mostly round trips to the database. Under
load the requests then waited for one of the database connections and failed after 30 s (load test, docs 32.6).

Here a GET answer to one of the paths below is kept for TTL seconds, keyed by the whole address (the season and the
kind of games are in it: ?season=&type=). When many people ask for the same page at once, one request computes it and
the others wait for that answer instead of each asking the database. Not cached: anything that depends on who asks
(account, chats, a scout's own activity, the session cookie), anything that writes, the chat questions, and errors.
"""

import asyncio
import time
from collections import OrderedDict

TTL = 600  # seconds: data pages change when a season is loaded
MAX_ENTRIES = 3000
MAX_BYTES = 2_000_000  # an answer larger than this (as sent, compressed or not) is not kept
CACHED = ("/players", "/teams", "/games", "/season-summary", "/team-summaries", "/seasons", "/insights", "/shots", "/form",
          "/playoffs", "/audience", "/aspects", "/evaluation/summary")


def _cacheable(path: str) -> bool:
    """Data pages only. /me, /auth, /chats, /judge and /ask are not in CACHED; under /players and /audience nothing
    depends on who asks (also-viewed and audience are counts over everyone)."""
    return path.startswith(CACHED)


class ResponseCache:
    def __init__(self, app):
        self.app = app
        self.entries: OrderedDict[str, tuple[float, int, list, bytes]] = OrderedDict()
        self.locks: dict[str, asyncio.Lock] = {}
        self.hits = self.misses = 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] != "GET" or not _cacheable(scope["path"]):
            return await self.app(scope, receive, send)
        headers = dict(scope.get("headers") or [])
        if b"authorization" in headers or b"cache-control" in headers and b"no-cache" in headers[b"cache-control"]:
            return await self.app(scope, receive, send)
        gzip = b"gzip" in headers.get(b"accept-encoding", b"")  # compressed and plain answers are kept apart
        key = scope["path"] + "?" + scope.get("query_string", b"").decode("latin-1") + ("|gzip" if gzip else "")
        if await self._replay(key, send):
            return
        lock = self.locks.setdefault(key, asyncio.Lock())
        async with lock:  # one request computes a page; the others asking for it at the same time wait for its answer
            if await self._replay(key, send):
                return
            self.misses += 1
            status, head, body = 500, [], []

            async def keep(message):
                nonlocal status, head
                if message["type"] == "http.response.start":
                    status, head = message["status"], list(message.get("headers") or [])
                elif message["type"] == "http.response.body":
                    body.append(message.get("body", b""))
                await send(message)

            await self.app(scope, receive, keep)
            whole = b"".join(body)
            if status == 200 and len(whole) <= MAX_BYTES and not any(k.lower() == b"set-cookie" for k, _ in head):
                self.entries[key] = (time.monotonic(), status, head, whole)
                self.entries.move_to_end(key)
                while len(self.entries) > MAX_ENTRIES:
                    self.entries.popitem(last=False)
        self.locks.pop(key, None)

    async def _replay(self, key, send) -> bool:
        hit = self.entries.get(key)
        if not hit or time.monotonic() - hit[0] > TTL:
            return False
        self.hits += 1
        _, status, head, body = hit
        await send({"type": "http.response.start", "status": status, "headers": head + [(b"x-cache", b"hit")]})
        await send({"type": "http.response.body", "body": body})
        return True
