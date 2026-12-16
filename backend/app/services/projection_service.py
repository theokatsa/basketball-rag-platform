"""Next-season projections, made by training/train_projections.py and read from models/projections.json.

Two views:
  next   the latest season projected into the next one, by the method refitted on every pair of seasons held
  check  the season before projected into the latest one by the test model (trained on every pair before it),
         kept beside what really happened, so the site can show how close the projections came
"""

import json
from functools import lru_cache
from pathlib import Path

MODEL_FILE = Path(__file__).resolve().parents[2] / "models" / "projections.json"


@lru_cache(maxsize=1)
def _load() -> dict:
    if not MODEL_FILE.exists():
        return {}
    return json.loads(MODEL_FILE.read_text(encoding="utf-8"))


def projections(view: str = "next") -> dict:
    data = _load()
    for season, held in data.get("seasons", {}).items():
        if held.get("view") == view:
            return {
                "view": view,
                "season": season,
                "next": held["next"],
                "trained_on": held["trained_on"],
                "test": data["test"],
                "test_result": data["test_result"],
                "players": held["players"],
                "actual": held.get("actual"),
            }
    return {"view": view, "season": None, "next": None, "trained_on": [], "test": None, "test_result": {}, "players": {}, "actual": None}


COMPARABLES_FILE = MODEL_FILE.with_name("comparables.json")


@lru_cache(maxsize=1)
def _comparables() -> dict:
    if not COMPARABLES_FILE.exists():
        return {}
    return json.loads(COMPARABLES_FILE.read_text(encoding="utf-8"))


def comparables(player_id: int) -> dict | None:
    """A player's historical comparables (training/train_comparables.py): the players most like him at his age since
    2000-01, what they did in the next three seasons, and the share who had a star season, with the method's test."""
    data = _comparables()
    row = data.get("players", {}).get(str(player_id))
    if row is None:
        return None
    meta = {k: data[k] for k in ("season", "pool", "k", "half_life", "star", "young") if k in data}
    return {**meta, **row, "test": data.get("test", {})}
