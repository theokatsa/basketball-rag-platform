"""All-Star and All-NBA selections since 2000-01, for the "star season" of training/train_comparables.py. Kept on this
computer in ../data/history/awards.parquet (nba person id, season, award).

    python scripts/fetch_awards.py

One request per player (playerawards), for every player who was ever in a season's top TOP by Game Score per game
(20+ games) since 2000-01: All-Stars and All-NBA players are all among them. Safe to run again: players already
fetched are skipped.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

DATA = Path(__file__).resolve().parents[2] / "data" / "history"
OUT = DATA / "awards.parquet"
TOP = 80
KEEP = ("NBA All-Star", "All-NBA")


def candidates() -> set[int]:
    """NBA person ids of every player in a season's top TOP by Game Score per game (20+ games)."""
    from sqlalchemy import text

    from app.core.scope import SEASONS
    from app.db import SessionLocal
    from training import train_projections as tp

    with SessionLocal() as db:
        ids = dict(db.execute(text("select nba_player_id, id from players")).all())
        frames = {s: tp.load(db, s) for s in SEASONS}
    for path in sorted(DATA.glob("????-??.parquet")):
        if path.stem[:2] in ("19", "20") and path.stem not in frames:
            frames[path.stem] = tp.load_history(path.stem, ids)
    back = {v: k for k, v in ids.items()}
    out = set()
    for f in frames.values():
        out |= {back[p] for p in f[f["games"] >= 20]["production"].nlargest(TOP).index if p in back}
    return out


def main():
    from nba_api.stats.endpoints import playerawards

    wanted = sorted(candidates())
    done = pd.read_parquet(OUT) if OUT.exists() else pd.DataFrame(columns=["person_id", "season", "award", "team_number"])
    asked = set(done["person_id"].unique()) | set(done.attrs.get("asked", []))
    rows = [done]
    todo = [p for p in wanted if p not in asked]
    print(f"{len(wanted)} players, {len(todo)} to fetch", flush=True)
    for n, pid in enumerate(todo, 1):
        for attempt in range(5):
            try:
                d = playerawards.PlayerAwards(player_id=pid, timeout=60).get_data_frames()[0]
                break
            except Exception as e:  # flaky network: wait and retry
                print(f"  {pid}: {e!s:.80} (try {attempt + 1})", flush=True)
                time.sleep(5 * (attempt + 1))
        else:
            continue
        d = d[d["DESCRIPTION"].isin(KEEP)]
        # A player with no selection still gets a row, so a second run does not ask again.
        rows.append(pd.DataFrame({"person_id": [pid] * max(len(d), 1), "season": list(d["SEASON"]) or [None],
                                  "award": list(d["DESCRIPTION"]) or [None], "team_number": [str(x) for x in d["ALL_NBA_TEAM_NUMBER"]] or [None]}))
        if n % 50 == 0 or n == len(todo):
            pd.concat(rows, ignore_index=True).to_parquet(OUT, index=False)
            print(f"  {n}/{len(todo)}", flush=True)
        time.sleep(0.6)
    pd.concat(rows, ignore_index=True).to_parquet(OUT, index=False)
    print("done", flush=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
