"""Judgements the numbers can inform (StatQuery topic "opinion"): "Who is better, Tatum or Brown?", "Who deserves
MVP?", "Are the Knicks a contender?", "Is Jalen Brunson underrated?".

The system does not pretend that a statistic settles a judgement. It gathers the numbers a view would rest on and
the language model argues from them only (rag_service.OPINION_PROMPT): it cites each number and says what numbers
cannot show. Every number still comes from the database.

  players named          each one's season line, shooting, plus-minus, the site's scores and the team's record
  teams named            record, ratings, point difference, close games, the squad's strongest and weakest skills
  a measure, no names    the leaders by that measure (the query run as a ranking), then their season lines
  nothing named          players by the site's overall score; teams by net rating (the best teams)
A part of the game ("the best clutch player") adds the leaders in that part when its numbers are loaded.
"""

from __future__ import annotations

import pandas as pd

from app.core.scope import scope
from app.services import game_parts
from app.services import league_data as data
from app.services import query_executor as qx
from app.services.insight_service import SKILLS
from app.services.query_executor import Calculated, QueryError
from app.services.question_reader import Fact, Query, sum_players, sum_teams
from app.services.recommend_service import team_needs
from app.services.stat_query import Condition, Measure, StatQuery

SCORES_NOTE = ("Overall, offense and defense scores are this site's percentiles from 0 to 100 among players with enough minutes "
               "(87 = better than 87% of them), from box scores, shooting and tracking data.")
LEADERS = 5


def _value(frame: pd.DataFrame, key: str, entity: str, basis: str = "per_game") -> pd.Series:
    return Calculated(frame, Measure(stat=key, basis=basis), entity).values


def _player_lines(db, ids: list[int]) -> tuple[list[str], dict]:
    frame = sum_players(db, Query(text=""))
    teams = sum_teams(db, Query(text=""))
    names = data.team_list(db)
    keys = ["points", "rebounds", "assists", "steals", "blocks", "turnovers", "minutes", "ts", "three_pct", "plus_minus"]
    values = {k: _value(frame, k, "player") for k in keys}
    lines, rows = [], []
    for i in ids:
        if i not in frame.index:
            continue
        r = frame.loc[i]
        show = {k: qx._metric(k, "player").show(values[k].get(i)) for k in keys}
        team = names.loc[int(r.team)] if r.team == r.team and int(r.team) in names.index else None
        record = f"; his team, the {team.full_name}, is {int(teams.loc[team.nba_team_id, 'won'])}-{int(teams.loc[team.nba_team_id, 'gp'] - teams.loc[team.nba_team_id, 'won'])}" if team is not None and team.nba_team_id in teams.index else ""
        scores = ", ".join(f"{label} score {int(r[c])}" for c, label in (("overall_score", "overall"), ("offense_score", "offense"), ("defense_score", "defense")) if pd.notna(r.get(c)))
        extra = "; ".join(x for x in (
            f"usage {r.usg_pct:.1f}%" if pd.notna(r.get("usg_pct")) else "", f"net rating {r.net_rating:+.1f}" if pd.notna(r.get("net_rating")) else "", scores) if x)
        lines.append(
            f"{r.full_name} ({r.position or 'no position'}, age {int(r.age) if pd.notna(r.get('age')) else '?'}) in {int(r.gp)} games: {show['points']} points, {show['rebounds']} rebounds, {show['assists']} assists, "
            f"{show['steals']} steals, {show['blocks']} blocks and {show['turnovers']} turnovers per game in {show['minutes']} minutes; true shooting {show['ts']}, threes {show['three_pct']}; "
            f"plus/minus {show['plus_minus']} per game" + (f"; {extra}" if extra else "") + record + ".")
        rows.append([r.full_name, show["points"], show["rebounds"], show["assists"], show["ts"], int(r.overall_score) if pd.notna(r.get("overall_score")) else ""])
    return lines, {"columns": ["Player", "Points", "Rebounds", "Assists", "True shooting", "Overall score"], "rows": rows}


def _team_lines(db, ids: list[int]) -> tuple[list[str], dict]:
    frame = sum_teams(db, Query(text="")).assign(team=lambda f: f.index)
    keys = ["net_rating", "off_rating", "def_rating", "margin", "pace", "close", "three_pct", "opp_points"]
    values = {k: _value(frame, k, "team") for k in keys}
    ranks = {k: values[k].rank(ascending=qx._metric(k, "team").lower, method="min") for k in ("net_rating", "off_rating", "def_rating")}
    lines, rows = [], []
    for i in ids:
        if i not in frame.index:
            continue
        r = frame.loc[i]
        show = {k: qx._metric(k, "team").show(values[k].get(i)) for k in keys}
        needs = team_needs(db, int(i))
        ordered = sorted(needs.items(), key=lambda kv: kv[1])
        weak = [SKILLS[k] for k, z in ordered if z < -0.3][:3]
        strong = [SKILLS[k] for k, z in reversed(ordered) if z > 0.3][:3]
        squad = "; ".join(x for x in (f"strongest skills of the squad: {', '.join(strong)}" if strong else "", f"weakest: {', '.join(weak)}" if weak else "") if x)
        won, lost = int(r.won), int(r.gp - r.won)
        lines.append(
            f"The {r.full_name} are {won}-{lost}; net rating {show['net_rating']} ({int(ranks['net_rating'][i])} of {len(frame)}), offensive rating {show['off_rating']} ({int(ranks['off_rating'][i])}), "
            f"defensive rating {show['def_rating']} ({int(ranks['def_rating'][i])}); point difference {show['margin']} per game, {show['opp_points']} points allowed per game, pace {show['pace']}, "
            f"three-point percentage {show['three_pct']}; {show['close']} of games decided by 5 points or fewer won" + (f"; {squad}" if squad else "") + ".")
        rows.append([r.full_name, f"{won}-{lost}", show["net_rating"], show["off_rating"], show["def_rating"]])
    return lines, {"columns": ["Team", "Record", "Net rating", "Offensive rating", "Defensive rating"], "rows": rows}


def _leaders(db, s: StatQuery, measure: Measure, entity: str, part: str = "game") -> Fact:
    conditions = list(s.conditions)
    if measure.stat == "overall_score" and not conditions:  # a score has no games minimum of its own: regulars only
        conditions.append(Condition(stat="games", basis="total", op=">=", value=max(1, round(0.5 * float(data.people(db)["gp"].max())))))
    ranked = s.model_copy(update={"topic": "season", "operation": "rank", "entity": entity, "players": [], "teams": [], "measure": measure,
                                  "conditions": conditions, "limit": max(LEADERS, min(s.limit, 10)), "part": part})
    return qx.run(db, ranked)


def evidence(db, s: StatQuery) -> Fact:
    """One computed source with the numbers behind a view; its player ids bring their season documents along."""
    entity = "team" if s.teams and not s.players else s.entity
    found, plan = [], [f"Read as a judgement: {s.restated}" if s.restated else "Read as a judgement"]
    if s.players:
        subjects = qx._players(db, s.players)
        ids = [p["player_id"] for p in subjects]
        plan.append("Players: " + ", ".join(p["full_name"] for p in subjects))
    elif s.teams:
        subjects = qx._teams(db, s.teams)
        ids = [t["nba_team_id"] for t in subjects]
        plan.append("Teams: " + ", ".join(t["full_name"] for t in subjects))
    else:
        default = Measure(stat="overall_score") if entity == "player" else Measure(stat="net_rating")
        leaders = _leaders(db, s, s.measure or default, entity)
        ids = (leaders.player_ids if entity == "player" else leaders.team_ids)[:LEADERS]
        found.append(f"{leaders.answer} {leaders.detail}".strip())
        plan.append(f"Leaders by {(s.measure or default).stat.replace('_', ' ')}, the top {len(ids)}")
    if s.measure and (s.players or s.teams):  # the statistic the question turns on, for the ones named
        try:
            named = qx.run(db, s.model_copy(update={"topic": "season", "operation": "compare" if len(ids) > 1 else "value", "entity": entity, "part": s.part}))
            found.append(f"{named.answer} {named.detail}".strip())
        except QueryError:
            pass
    if s.part != "game" and not s.measure:
        try:
            part = _leaders(db, s, Measure(stat="points" if entity == "player" else "margin"), entity, s.part)
            found.append(f"{part.answer} {part.detail}".strip())
            plan.append(f"Leaders {game_parts.words(s.part)}")
        except QueryError:
            pass
    lines, table = _player_lines(db, ids) if entity == "player" else _team_lines(db, ids)
    if not lines:
        raise QueryError(f"No {'players' if entity == 'player' else 'teams'} to judge in {scope().label}.")
    found += lines
    detail = SCORES_NOTE if entity == "player" else "Ratings are points per 100 possessions; the skills compare the squad's minutes-weighted players with the average squad."
    title = f"Numbers behind a view: {', '.join(r[0] for r in table['rows'][:4])}"
    return Fact(title, " ".join(found), detail, "league", ids if entity == "player" else [], ids if entity == "team" else [], table, plan + ["The numbers behind a view, for the writer to argue from"])
