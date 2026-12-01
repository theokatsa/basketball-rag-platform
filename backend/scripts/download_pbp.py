"""Download NBA.com's play-by-play of every game of a season into data/pbp/ (one compressed file per game).

    python scripts/download_pbp.py --season 2024-25                 the regular season
    python scripts/download_pbp.py --season 2024-25 --postseason    the play-in and the playoffs
    python scripts/download_pbp.py --season 2024-25 --limit 20      only the first 20 missing games (a trial)
    python scripts/download_pbp.py --season 2024-25 --check         also add up each game and compare it with the box score

Safe to stop and run again: games already in data/pbp/ are skipped, and a file is only written whole.
The game pages read the same files (app/services/play_by_play.py) and fetch a missing game themselves.
"""

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from sqlalchemy import text  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.services import game_service, play_by_play as pbp  # noqa: E402

PAUSE = 0.6  # seconds between requests: stats.nba.com throttles bursts


def game_ids(db, season: str, postseason: bool) -> list[str]:
    table = "postseason_team_box_scores" if postseason else "team_box_scores"
    return [r[0] for r in db.execute(text(f"select distinct nba_game_id from {table} where season = :s order by 1"), {"s": season})]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--season", required=True)
    parser.add_argument("--postseason", action="store_true")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    with SessionLocal() as db:
        ids = game_ids(db, args.season, args.postseason)
    missing = [g for g in ids if not pbp.path_of(g).exists()]
    todo = missing[: args.limit] if args.limit else missing
    print(f"{args.season} {'postseason' if args.postseason else 'regular season'}: {len(ids)} games, {len(ids) - len(missing)} already here, downloading {len(todo)}", flush=True)
    started, failed = time.perf_counter(), []
    for n, game_id in enumerate(todo, 1):
        try:
            pbp.raw(game_id)
        except pbp.NotAvailable as error:
            failed.append(game_id)
            print(f"  {game_id}: {error}", flush=True)
            time.sleep(10)  # usually the network: give it a moment
        if n % 25 == 0 or n == len(todo):
            rate = (time.perf_counter() - started) / n
            print(f"  {n}/{len(todo)} done, {len(failed)} failed, about {rate * (len(todo) - n) / 60:.0f} min left", flush=True)
        time.sleep(PAUSE)
    if failed:
        print(f"{len(failed)} games failed; run the same command again to retry them", flush=True)
    if args.check:
        check([g for g in (todo if args.limit else ids) if pbp.path_of(g).exists()])


def check(ids: list[str]) -> None:
    """Every number of every player's line, play-by-play against box score."""
    agree = numbers = games = exact = 0
    fields, unresolved = Counter(), 0
    with SessionLocal() as db:
        for game_id in ids:
            game = game_service.get_game(db, game_id)
            if game is None:
                continue
            out = pbp.parse(pbp.raw(game_id, download=False), game)
            c = out["check"]
            games += 1
            agree, numbers = agree + c["agree"], numbers + c["numbers"]
            exact += not c["differences"]
            fields.update(d["field"] for d in c["differences"])
            unresolved += out["unresolved_names"]
    if games:
        print(f"check: {games} games; {agree}/{numbers} numbers agree ({100 * agree / numbers:.2f}%); {exact} games agree in every number; "
              f"differences by field {dict(fields.most_common())}; names not matched {unresolved}", flush=True)


if __name__ == "__main__":
    main()
