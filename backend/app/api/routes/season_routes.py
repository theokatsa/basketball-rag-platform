from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.scope import CURRENT_SEASON, KINDS, SEASONS, scope
from app.db import get_db
from app.services.cache import cached, rows

router = APIRouter()


@router.get("/seasons")
def seasons(db: Session = Depends(get_db)):
    """The seasons the site offers, which kinds of games each one has, and the one it opens on."""
    def load():
        counts = rows(db, text("""
            select season, 'regular' as kind, count(*) as games from team_box_scores where is_home group by 1
            union all
            select season, case season_type when 'PlayIn' then 'playin' else 'playoffs' end, count(*)
            from postseason_team_box_scores where is_home group by 1, 2
        """))
        shots = {r["season"] for r in rows(db, text("select distinct season from shot_charts"))}
        # The All-Star break, read from the schedule: the longest run of days without games between
        # late January and early March (first and last day without games).
        breaks = {r["season"]: [r["first"], r["last"]] for r in rows(db, text("""
            select distinct on (season) season, (game_date + 1)::text as first, (next - 1)::text as last
            from (select season, game_date, lead(game_date) over (partition by season order by game_date) as next
                  from (select distinct season, game_date from team_box_scores) d) g
            where extract(month from game_date) in (1, 2, 3) and next - game_date > 2
              and to_char(game_date, 'MM-DD') between '01-25' and '03-10'
            order by season, next - game_date desc
        """))}
        found = {(r["season"], r["kind"]): r["games"] for r in counts}
        return {
            "current": CURRENT_SEASON,
            "kinds": [{"key": k, "label": v} for k, v in KINDS.items()],
            "seasons": [
                {"season": s, "current": s == CURRENT_SEASON, "shots": s in shots, "all_star_break": breaks.get(s),
                 "kinds": [{"key": k, "label": v, "games": found[(s, k)]} for k, v in KINDS.items() if found.get((s, k))]}
                for s in SEASONS
            ],
        }

    return cached("seasons", load)


@router.get("/season-summary")
def season_summary(db: Session = Depends(get_db)):
    """What the chosen season and kind of games hold: games, players, shots and defender matchups."""
    def load():
        s = scope()
        count = lambda table, what="count(*)", alias="": rows(db, text(f"select {what} as n from {s.table(table)} {alias} where {s.where(alias)}"))[0]["n"]  # noqa: E731
        return {
            "season": s.season, "kind": s.kind,
            "games": count("team_box_scores", "count(*) filter (where is_home)"),
            "players": count("player_box_scores", "count(distinct player_id)"),
            "shots": count("shot_charts"),
            "matchups": count("player_matchups"),
        }

    return cached("season_summary", load)
