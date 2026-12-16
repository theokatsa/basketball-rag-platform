"""Older regular seasons game by game: every player's box score and every shot, for training Find similar only.
Kept on this computer, not in Supabase.

    python scripts/fetch_history_games.py                  2022-23 back to 2000-01, skipping seasons already saved
    python scripts/fetch_history_games.py --last 2015-16   stop after this season

Per season: one request for all player box scores (leaguegamelog) and one per team for the shot charts
(shotchartdetail, as scripts/ingest_season.py does). Writes ../data/history/games/<season>_box.parquet and
<season>_shots.parquet (player, game, where and what kind of shot). Player ids are the NBA's.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "data" / "history" / "games"
TEAMS = [1610612737 + k for k in range(30)]  # the NBA's 30 franchise ids, stable across moves and renames
BOX = {"PLAYER_ID": "player_id", "TEAM_ID": "team_id", "GAME_ID": "game_id", "GAME_DATE": "game_date", "MIN": "minutes",
       "PTS": "points", "FGM": "fgm", "FGA": "fga", "FG3M": "tpm", "FG3A": "tpa", "FTM": "ftm", "FTA": "fta", "OREB": "oreb",
       "DREB": "dreb", "REB": "reb", "AST": "ast", "STL": "stl", "BLK": "blk", "TOV": "tov", "PF": "pf"}
SHOTS = {"PLAYER_ID": "player_id", "GAME_ID": "game_id", "ACTION_TYPE": "action", "SHOT_TYPE": "shot_type",
         "SHOT_DISTANCE": "feet", "LOC_X": "loc_x", "LOC_Y": "loc_y"}


def fetch(make, what: str) -> pd.DataFrame:
    for attempt in range(6):
        try:
            return make().get_data_frames()[0]
        except Exception as e:  # flaky network: wait and retry
            print(f"  {what}: {e!s:.100} (try {attempt + 1})", flush=True)
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"gave up on {what}")


def main():
    from nba_api.stats.endpoints import leaguegamelog, shotchartdetail

    ap = argparse.ArgumentParser()
    ap.add_argument("--first", default="2022-23", help="newest season to fetch")
    ap.add_argument("--last", default="2000-01", help="oldest season to fetch")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for start in range(int(a.first[:4]), int(a.last[:4]) - 1, -1):
        season = f"{start}-{str(start + 1)[2:]}"
        if (OUT / f"{season}_shots.parquet").exists():
            continue
        t = time.time()
        box = fetch(lambda: leaguegamelog.LeagueGameLog(season=season, player_or_team_abbreviation="P", timeout=120), f"{season} box")
        box = box[list(BOX)].rename(columns=BOX)
        box["game_date"] = pd.to_datetime(box["game_date"])
        shots = []
        for team in TEAMS:
            time.sleep(0.8)
            frame = fetch(lambda: shotchartdetail.ShotChartDetail(team_id=team, player_id=0, season_nullable=season, season_type_all_star="Regular Season",
                                                                  context_measure_simple="FGA", timeout=120), f"{season} shots of {team}")
            if len(frame):
                shots.append(frame[list(SHOTS)].rename(columns=SHOTS))
        shots = pd.concat(shots, ignore_index=True)
        box.to_parquet(OUT / f"{season}_box.parquet", index=False)
        shots.to_parquet(OUT / f"{season}_shots.parquet", index=False)  # written last: its presence means the season is done
        print(f"{season}: {len(box)} box scores, {len(shots)} shots, {time.time() - t:.0f}s", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
