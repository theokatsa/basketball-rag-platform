"""Team points in the paint, scored or allowed, from the shot charts (live site, 2026-12-17).

    "Which team allows the fewest points in the paint?"   allowed, fewest first
    "Which team scores the most points in the paint?"     scored, most first

The paint is NBA's own two zones of the shot chart: the restricted area and the rest of the paint. A made shot
there is two points (free throws and and-ones are not shots, so they are not counted). The model declined this
as not recorded (coverage sweep). No season named: the current season, as the shot charts are read per season.
"""
from __future__ import annotations

import re

import pandas as pd
from sqlalchemy import text

from app.core.scope import chat_seasons, scope, use_scope
from app.services.cache import rows
from app.services.question_reader import Fact
from app.services.shot_service import OPPONENT_SQL

PAINT = "sc.shot_zone_basic in ('Restricted Area', 'In The Paint (Non-RA)')"
ALLOWED = re.compile(r"\ballow\w*|\bconced\w*|\bg[ai]ve?s? up\b|\bgiven up\b|\bagainst\b|\bopponents?\b|\bdefen[cs]\w*|\bprotect\w*", re.I)


def wanted(english: str, players: list) -> bool:
    return not players and bool(re.search(r"\bpaint\b", english, re.I)) and bool(re.search(r"\bteams?\b|\bwhich\b|\bwho\b|\brank|\bleague\b|\bdefen[cs]e\b", english, re.I))


def answer(db, english: str, season: str | None = None, limit: int = 10) -> Fact | None:
    allowed = bool(ALLOWED.search(english))
    fewest = bool(re.search(r"\b(?:fewest|least|lowest|worst|less)\b", english, re.I))
    if allowed and re.search(r"\bbest\b", english, re.I) and not fewest:
        fewest = True  # "best paint defence": fewest allowed
    held = sorted(chat_seasons()[0])
    with use_scope(season if season in held else scope().season):
        team = "o.nba_team_id" if allowed else "t.nba_team_id"
        sql = text(f"""
            select {team} as team_id, count(distinct sc.nba_game_id) as games,
                   sum(case when {PAINT} then sc.shot_made::int else 0 end) as made,
                   sum(case when {PAINT} then 1 else 0 end) as tried
            from {scope().table("shot_charts")} sc join teams t on t.id = sc.team_id
            join teams o on o.abbreviation = {OPPONENT_SQL}
            where {scope().where("sc")} group by 1""")
        frame = pd.DataFrame(rows(db, sql))
        label = scope().label
    if frame.empty:
        return None
    names = {r["nba_team_id"]: r["full_name"] for r in rows(db, text("select nba_team_id, full_name from teams"))}
    frame["ppg"] = 2 * frame["made"] / frame["games"]
    frame["pct"] = 100 * frame["made"] / frame["tried"].where(frame["tried"] > 0)
    frame = frame.sort_values("ppg", ascending=fewest).head(limit)
    side = "allowed" if allowed else "scored"
    order = "fewest first" if fewest else "most first"
    lines = [f"{names.get(r.team_id, r.team_id)}: {r.ppg:.1f} points a game ({int(r.made)} of {int(r.tried)} in the paint, {r.pct:.1f}%, {int(r.games)} games)"
             for r in frame.itertuples()]
    table = {"columns": ["Team", f"Paint points {side} per game", "Made", "Tried", "FG%", "Games"],
             "rows": [[names.get(r.team_id, str(r.team_id)), f"{r.ppg:.1f}", int(r.made), int(r.tried), f"{r.pct:.1f}%", int(r.games)] for r in frame.itertuples()]}
    plan = [f"Seasons: {label}", f"Points in the paint {side}: made shots in the restricted area and the rest of the paint, two points each; free throws not counted",
            f"Ordered by: per game, {order}"]
    return Fact(f"Points in the paint {side}, {label}", f"{label}: points in the paint {side} per game, {order}. " + "; ".join(lines) + ".", "",
                "league", [], [int(i) for i in frame["team_id"]], table, plan)


def teams(db) -> list[dict]:
    """Points in the paint per game for every team of the scope's season, scored and allowed (team page)."""
    from app.services.cache import cached

    def side(allowed: bool) -> pd.DataFrame:
        team = "o.nba_team_id" if allowed else "t.nba_team_id"
        sql = text(f"""
            select {team} as team_id, count(distinct sc.nba_game_id) as games, sum(case when {PAINT} then sc.shot_made::int else 0 end) as made
            from {scope().table("shot_charts")} sc join teams t on t.id = sc.team_id join teams o on o.abbreviation = {OPPONENT_SQL}
            where {scope().where("sc")} group by 1""")
        frame = pd.DataFrame(rows(db, sql))
        if frame.empty:
            return frame
        frame["ppg"] = 2 * frame["made"] / frame["games"]
        return frame.set_index("team_id")

    def load():
        scored, allowed = side(False), side(True)
        if scored.empty:
            return []
        out = pd.DataFrame({"scored": scored["ppg"], "allowed": allowed["ppg"]}).dropna()
        out["scored_rank"] = out["scored"].rank(ascending=False, method="min").astype(int)
        out["allowed_rank"] = out["allowed"].rank(ascending=True, method="min").astype(int)  # 1st: fewest allowed
        return [{"team_id": int(i), "scored": round(float(r.scored), 1), "allowed": round(float(r.allowed), 1),
                 "scored_rank": int(r.scored_rank), "allowed_rank": int(r.allowed_rank)} for i, r in out.iterrows()]

    return cached("team_paint", load)
