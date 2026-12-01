"""Single plays and game flow of every game held (regular season, play-in, playoffs), from the downloaded play-by-play.

    python scripts/build_plays.py                    every season held
    python scripts/build_plays.py --season 2024-25

Writes data/plays/<season>_plays.csv.gz and <season>_games.csv.gz (app/services/plays.py says what is in them), then
checks the final scores against the box scores: a game whose play-by-play ends on another score is reported.
Reads only local files and four queries per season and kind of games, so it is light on the database.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import pandas as pd  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.scope import SEASONS, Scope  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.services import play_by_play as pbp, plays  # noqa: E402
from app.services.cache import rows  # noqa: E402


def games_of(db, season: str, kind: str) -> dict[str, dict]:
    """Every game of one season and kind as play_by_play.parse wants it (away team first), with its day and score."""
    s = Scope(season, kind)
    teams = pd.DataFrame(rows(db, text(f"select nba_game_id, nba_team_id, is_home, game_date::text as game_date, points from {s.table('team_box_scores')} where {s.where()}")))
    if teams.empty:
        return {}
    players = pd.DataFrame(rows(db, text(f"""
        select b.player_id, b.nba_game_id, b.nba_team_id, p.full_name, p.nba_player_id from {s.table('player_box_scores')} b
        join players p on p.id = b.player_id where {s.where('b')}""")))
    out = {}
    for game_id, two in teams.groupby("nba_game_id"):
        if len(two) == 2:
            two = two.sort_values("is_home")
            out[game_id] = {"game_id": game_id, "teams": two.to_dict("records"), "players": [], "day": two.iloc[0]["game_date"]}
    for game_id, group in players.groupby("nba_game_id"):
        if game_id in out:
            out[game_id]["players"] = group.to_dict("records")
    return out


def build(db, season: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    all_plays, all_games, started = [], [], time.perf_counter()
    for kind in ("regular", "playin", "playoffs"):
        games = games_of(db, season, kind)
        missing, wrong = 0, []
        for n, (game_id, game) in enumerate(sorted(games.items()), 1):
            try:
                found = pbp.raw(game_id, download=False)
            except pbp.NotAvailable:
                missing += 1
                continue
            parsed = pbp.parse(found, game)
            got, flow = plays.game_rows(parsed, game, kind, game["day"])
            all_plays += got
            all_games += flow
            box = {t["nba_team_id"]: t["points"] for t in game["teams"]}
            if any(f["points"] != box.get(f["team"]) for f in flow):
                wrong.append(game_id)
            if n % 300 == 0:
                print(f"  {season} {kind}: {n}/{len(games)} games, {time.perf_counter() - started:.0f} s", flush=True)
        print(f"{season} {kind}: {len(games)} games, {missing} without play-by-play, {len(wrong)} whose last score differs from the box score"
              + (f" ({', '.join(wrong[:8])}{' ...' if len(wrong) > 8 else ''})" if wrong else ""), flush=True)
    play_frame = pd.DataFrame(all_plays, columns=plays.PLAY_COLUMNS)
    game_frame = pd.DataFrame(all_games, columns=plays.GAME_COLUMNS)
    plays.PLAYS_DIR.mkdir(parents=True, exist_ok=True)
    play_frame.to_csv(plays.path_of(season, "plays"), index=False, compression="gzip")
    game_frame.to_csv(plays.path_of(season, "games"), index=False, compression="gzip")
    print(f"{season}: {len(play_frame)} plays, {len(game_frame) // 2} games -> {plays.PLAYS_DIR}", flush=True)
    return play_frame, game_frame


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--season")
    args = parser.parse_args()
    with SessionLocal() as db:
        for season in [args.season] if args.season else sorted(SEASONS):
            build(db, season)


if __name__ == "__main__":
    main()
