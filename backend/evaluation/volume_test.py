"""C2 of the scaling experiment: more scouts' data. Writes results/volume_test.md and .json.

    python -m evaluation.volume_test                    x1, x3, x6 the simulated scouts, then removes what it added

The site keeps what scouts look at (player_views: one row per player opened) and reads it at request time for
"most viewed", "trending", "users also viewed" and a scout's own activity. This measures how those reads and the
database grow when there are more scouts. The 600 simulated scouts of scripts/simulate_users.py are copied: each copy
gets a new account (flagged is_simulated, address @volume-test.invalid) and the views of a randomly chosen existing
scout, moved by a random number of days, so the copies behave like the originals. Real accounts, and the 600 and their
views, are never changed. At the end every added row is deleted and the tables are compacted (vacuum full), and the counts are
checked against the start.

The free Supabase plan holds 500 MB; the script stops growing before the database would pass 480 MB.
Each read is timed without the site's in-memory caches (they are cleared before every run): the database's work.
"""

import argparse
import json
import random
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from psycopg2.extras import execute_values  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import SessionLocal, engine  # noqa: E402
from app.services import audience_service, user_service  # noqa: E402

OUT = Path(__file__).parent / "results"
DOMAIN = "@volume-test.invalid"
LIMIT_MB = 480


def timed(fn, repeat=7):
    fn()
    runs = []
    for _ in range(repeat):
        audience_service._kept.clear()
        start = time.perf_counter()
        fn()
        runs.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(runs), 1)


def sizes(conn):
    return {
        "database_mb": round(conn.execute(text("select pg_database_size(current_database())")).scalar() / 2**20, 1),
        "views_mb": round(conn.execute(text("select pg_total_relation_size('player_views')")).scalar() / 2**20, 2),
        "users_mb": round(conn.execute(text("select pg_total_relation_size('app_users')")).scalar() / 2**20, 2),
        "scouts": conn.execute(text("select count(*) from app_users where is_simulated")).scalar(),
        "views": conn.execute(text("select count(*) from player_views")).scalar(),
    }


def measure(db, popular: int, scout: int) -> dict:
    return {
        "most viewed (30 days)": timed(lambda: audience_service.most_viewed(db, 30)),
        "most viewed (ever)": timed(lambda: audience_service.most_viewed(db, None)),
        "trending": timed(lambda: audience_service.trending(db)),
        "users also viewed (a popular player)": timed(lambda: user_service.also_viewed(db, popular)),
        "a scout's own activity": timed(lambda: user_service.activity(db, scout)),
        "record one view": timed(lambda: record_view_rolled_back(db, scout, popular)),
    }


def record_view_rolled_back(db, user_id: int, player_id: int):
    """The two statements of user_service.record_view, rolled back: no view is kept."""
    db.execute(text("select player_id, visit, viewed_at > now() - make_interval(mins => 30) as fresh from player_views where user_id = :u order by viewed_at desc limit 1"), {"u": user_id}).first()
    db.execute(text("insert into player_views (user_id, player_id, visit) select :u, id, 1 from players where id = :p"), {"u": user_id, "p": player_id})
    db.rollback()


def add_copies(conn, base_users: list[int], views_by_user: dict, start: int, count: int, rng: random.Random):
    raw = conn.connection.dbapi_connection.cursor()
    ids = []
    for n in range(start, start + count):
        raw.execute("insert into app_users (email, display_name, password_hash, state, is_simulated) values (%s, %s, %s, '{}'::jsonb, true) returning id",
                    (f"scout-{n}{DOMAIN}", f"Volume scout {n}", "!" + "x" * 40))
        ids.append(raw.fetchone()[0])
    rows = []
    for user in ids:
        source = rng.choice(base_users)
        shift = rng.uniform(-20, 20)
        rows += [(user, player, visit, when, shift) for player, visit, when in views_by_user[source]]
    execute_values(raw, "insert into player_views (user_id, player_id, visit, viewed_at) select v.u, v.p, v.v, least(v.t + make_interval(days => v.s::int), now()) "
                        "from (values %s) as v(u, p, v, t, s)", rows, template="(%s, %s, %s, %s::timestamptz, %s)", page_size=5000)
    conn.commit()
    return len(ids), len(rows)


def remove(conn):
    conn.execute(text(f"delete from player_views where user_id in (select id from app_users where email like '%{DOMAIN}')"))
    conn.execute(text(f"delete from app_users where email like '%{DOMAIN}'"))
    conn.commit()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--times", default="1,3,6", help="scouts as multiples of today's simulated scouts")
    parser.add_argument("--seed", type=int, default=20261217)
    parser.add_argument("--remove-only", action="store_true")
    args = parser.parse_args()
    rng = random.Random(args.seed)
    with engine.connect() as conn, SessionLocal() as db:
        if args.remove_only:
            remove(conn)
            print("removed", sizes(conn))
            return
        remove(conn)  # a run stopped half way leaves nothing behind
        start = sizes(conn)
        base_users = list(conn.execute(text("select id from app_users where is_simulated order by id")).scalars())
        views_by_user = {}
        for u, p, v, t in conn.execute(text("select v.user_id, v.player_id, v.visit, v.viewed_at from player_views v join app_users a on a.id = v.user_id where a.is_simulated")):
            views_by_user.setdefault(u, []).append((p, v, t))
        base_users = [u for u in base_users if u in views_by_user]
        popular = conn.execute(text("select player_id from player_views group by 1 order by count(distinct user_id) desc limit 1")).scalar()
        scout = base_users[0]
        per_view_mb = start["views_mb"] / max(1, start["views"])
        print("start:", start, flush=True)
        results = []
        added = 0
        try:
            for times in [int(x) for x in args.times.split(",")]:
                want = len(base_users) * (times - 1) - added
                if want > 0:
                    planned = start["database_mb"] + (added + want) * (start["views"] / len(base_users)) * per_view_mb * 1.3
                    if planned > LIMIT_MB:
                        print(f"x{times}: would reach about {planned:.0f} MB, above {LIMIT_MB} MB; stopping here", flush=True)
                        break
                    n_users, n_views = add_copies(conn, base_users, views_by_user, added, want, rng)
                    added += n_users
                    conn.execute(text("analyze player_views")); conn.commit()
                    print(f"x{times}: added {n_users} scouts, {n_views} views", flush=True)
                row = {"times": times, **sizes(conn), "ms": measure(db, popular, scout)}
                results.append(row)
                print(row, flush=True)
        finally:
            remove(conn)
            with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as auto:
                auto.execute(text("vacuum full analyze player_views")); auto.execute(text("vacuum full analyze app_users"))  # gives the space back (the free plan holds 500 MB)
            end = sizes(conn)
            print("end:", end, flush=True)
            assert end["scouts"] == start["scouts"] and end["views"] == start["views"], (start, end)

    names = list(results[0]["ms"])
    lines = [f"# Volume test: more scouts' data (evaluation/volume_test.py, {time.strftime('%Y-%m-%d %H:%M')})", "",
             f"Simulated scouts copied from today's {len(base_users)} (each copy: one scout's views, moved by up to 20 days); measured on Supabase "
             f"(free plan) over the network, without the site's caches; median of 7 runs. Removed afterwards: the counts are back to "
             f"{end['scouts']} scouts and {end['views']:,} views.", "",
             "| Scouts | Views | player_views MB | Database MB | " + " | ".join(names) + " |", "|---|---|---|---|" + "---|" * len(names)]
    lines += [f"| {r['scouts']:,} | {r['views']:,} | {r['views_mb']} | {r['database_mb']} | " + " | ".join(str(r["ms"][k]) for k in names) + " |" for r in results]
    if len(results) > 1:
        a, b = results[0], results[-1]
        lines += ["", f"Per scout: about {(b['views_mb'] - a['views_mb']) * 1024 / max(1, b['scouts'] - a['scouts']):.1f} KB of views "
                      f"({(b['views'] - a['views']) / max(1, b['scouts'] - a['scouts']):.0f} views each)."]
    report = "\n".join(lines) + "\n"
    print("\n" + report)
    (OUT / "volume_test.md").write_text(report, encoding="utf-8")
    (OUT / "volume_test.json").write_text(json.dumps({"start": start, "end": end, "levels": results}, indent=1, default=str), encoding="utf-8")


if __name__ == "__main__":
    main()
