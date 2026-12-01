"""Clutch time of every player in every regular-season game, from the downloaded play-by-play.

    python scripts/build_clutch_games.py                    every season held
    python scripts/build_clutch_games.py --season 2024-25

Writes data/clutch/<season>.csv.gz (app/services/clutch_pbp.py says what is in it), then checks each player's
season totals against NBA.com's clutch splits (player_part_stats, part "clutch"): if the two agree, the game
by game numbers can stand in for NBA.com's where only game by game will do (odd and even games).
Reads only local files and two queries a season, so it is light on the database.
"""

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.core.scope import SEASONS  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.services import clutch_pbp, play_by_play as pbp  # noqa: E402
from app.services.cache import rows  # noqa: E402

OUT_DIR = Path(__file__).resolve().parents[2] / "data" / "clutch"


def path_of(season: str) -> Path:
    return OUT_DIR / f"{season}.csv.gz"


def games_of(db, season: str) -> dict[str, dict]:
    """Every game of the regular season as play_by_play.parse wants it (away team first), from two queries."""
    teams = pd.DataFrame(rows(db, text("select nba_game_id, nba_team_id, is_home from team_box_scores where season = :s"), {"s": season}))
    players = pd.DataFrame(rows(db, text("""
        select b.*, p.full_name, p.nba_player_id from player_box_scores b join players p on p.id = b.player_id where b.season = :s"""), {"s": season}))
    out = {}
    for game_id, two in teams.groupby("nba_game_id"):
        if len(two) == 2:
            two = two.sort_values("is_home")
            out[game_id] = {"game_id": game_id, "teams": two.to_dict("records"), "players": []}
    for game_id, group in players.groupby("nba_game_id"):
        if game_id in out:
            out[game_id]["players"] = group.to_dict("records")
    return out


def build(db, season: str) -> pd.DataFrame:
    games = games_of(db, season)
    lines, missing, started = [], 0, time.perf_counter()
    for n, (game_id, game) in enumerate(sorted(games.items()), 1):
        try:
            found = pbp.raw(game_id, download=False)
        except pbp.NotAvailable:
            missing += 1
            continue
        parsed = pbp.parse(found, game)
        team_of = {p["player_id"]: p["nba_team_id"] for p in game["players"]}
        lines += clutch_pbp.game_lines(parsed, team_of, game["teams"][1]["nba_team_id"])
        if n % 250 == 0:
            print(f"  {season}: {n}/{len(games)} games, {time.perf_counter() - started:.0f} s", flush=True)
    frame = pd.DataFrame(lines, columns=clutch_pbp.COLUMNS)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path_of(season), index=False, compression="gzip")
    print(f"{season}: {len(games)} games, {missing} without play-by-play, {frame.game_id.nunique()} with clutch time, {len(frame)} player rows -> {path_of(season).name}")
    return frame


def check(db, season: str, frame: pd.DataFrame) -> dict:
    """Season totals against NBA.com's clutch splits, player by player."""
    nba = pd.DataFrame(rows(db, text("select player_id, gp, minutes, points, fga, fta, ast, tov, dreb, oreb from player_part_stats where season = :s and part = 'clutch'"), {"s": season}))
    if nba.empty:
        print(f"{season}: NBA.com clutch splits not loaded, nothing to check against")
        return {}
    nba = nba.groupby("player_id").sum()  # a traded player has a row per team
    mine = frame.assign(minutes=frame.seconds / 60).groupby("player_id")[["minutes", "points", "fga", "fta", "ast", "tov", "dreb", "oreb"]].sum()
    both = nba.join(mine, rsuffix="_pbp", how="left").fillna(0)
    out = {"season": season, "players": int(len(both))}
    print(f"{season}: {len(both)} players in NBA.com's clutch splits")
    for column in ("minutes", "points", "fga", "fta", "ast", "tov", "dreb", "oreb"):
        a, b = both[column].astype(float), both[f"{column}_pbp"].astype(float)
        exact = float((np.abs(a - b) < (1.0 if column == "minutes" else 0.5)).mean())
        out[column] = {"total_nba": float(a.sum()), "total_pbp": float(b.sum()), "exact": exact, "correlation": float(np.corrcoef(a, b)[0, 1]), "mean_abs_diff": float(np.abs(a - b).mean())}
        print(f"  {column:8s} NBA.com {a.sum():9.0f}  play-by-play {b.sum():9.0f}  same (within {'1 min' if column == 'minutes' else '0'}) {100 * exact:5.1f}%  "
              f"correlation {out[column]['correlation']:.4f}  mean difference {out[column]['mean_abs_diff']:.2f}")
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--season")
    parser.add_argument("--check-only", action="store_true", help="check the files already written")
    args = parser.parse_args()
    seasons = [args.season] if args.season else sorted(SEASONS)
    with SessionLocal() as db:
        for season in seasons:
            frame = pd.read_csv(path_of(season)) if args.check_only else build(db, season)
            check(db, season, frame)


if __name__ == "__main__":
    main()
