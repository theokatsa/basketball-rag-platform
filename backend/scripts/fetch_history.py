"""Older regular seasons' player totals, for training the projections only. Kept on this computer, not in Supabase.

    python scripts/fetch_history.py                  2000-01 .. 2022-23, skipping seasons already saved
    python scripts/fetch_history.py --first 2010-11  a shorter span

One request per season for the totals (points, shots, rebounds ...) and one for the rates (usage, PIE), from the
NBA's leaguedashplayerstats (through nba_api, whose headers the site accepts). A player traded mid-season is one row (his whole season). Writes
../data/history/<season>.parquet with the same raw totals the projections read from player_box_scores.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parents[2] / "data" / "history"
TOTALS = {"PLAYER_ID": "player_id", "PLAYER_NAME": "name", "AGE": "age", "GP": "games", "MIN": "minutes", "PTS": "points",
          "REB": "reb", "OREB": "oreb", "DREB": "dreb", "AST": "ast", "STL": "stl", "BLK": "blk", "TOV": "tov",
          "FGM": "fgm", "FGA": "fga", "FTM": "ftm", "FTA": "fta", "FG3A": "tpa", "PF": "pf"}


def table(season: str, measure: str) -> pd.DataFrame:
    from nba_api.stats.endpoints import leaguedashplayerstats

    for attempt in range(5):
        try:
            return leaguedashplayerstats.LeagueDashPlayerStats(
                season=season, per_mode_detailed="Totals", measure_type_detailed_defense=measure, timeout=80).get_data_frames()[0]
        except Exception as e:  # flaky network: wait and retry
            print(f"  {season} {measure}: {e!s:.120} (try {attempt + 1})")
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"gave up on {season} {measure}")


def season_name(start: int) -> str:
    return f"{start}-{str(start + 1)[2:]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--first", default="2000-01")
    ap.add_argument("--last", default="2022-23")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    for start in range(int(a.first[:4]), int(a.last[:4]) + 1):
        season = season_name(start)
        path = OUT / f"{season}.parquet"
        if path.exists():
            continue
        base = table(season, "Base")[list(TOTALS)].rename(columns=TOTALS)
        time.sleep(1.5)
        adv = table(season, "Advanced")[["PLAYER_ID", "USG_PCT", "PIE"]].rename(
            columns={"PLAYER_ID": "player_id", "USG_PCT": "usg_pct", "PIE": "pie"})
        base.merge(adv, on="player_id", how="left").to_parquet(path, index=False)
        print(f"{season}: {len(base)} players")
        time.sleep(1.5)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
