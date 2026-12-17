"""Questions across seasons: a StatQuery with span "each", "all" or "change", and the short line on
earlier seasons that follows an answer about the current season.

  each    the same query in every season named, side by side ("Brunson's points in each season",
          "the scoring leader of every season")
  all     the seasons added up ("most points over the last three seasons", "40-point games since 2023");
          minimums are per season (58 games a season), and season-only statistics (ratings, usage,
          scores) are not added up, because they are published for one season at a time
  change  from one season to the next ("did Jokic's assists go up?", "most improved scorer"): only
          players who qualify in both seasons are ranked

Every season is calculated by query_executor exactly as a one-season question would be, inside that
season's scope, so the numbers are the ones the season pages show.
"""

from __future__ import annotations

import re

import pandas as pd

from app.core.scope import KINDS, Scope, chat_seasons, scope, use_scope
from app.services import league_data as data
from app.services import query_executor as qx
from app.services.query_executor import QueryError
from app.services.question_reader import Fact, Query
from app.services.stat_query import Measure, StatQuery

ADDED_UP = ["minutes", "points", "fgm", "fga", "tpm", "tpa", "ftm", "fta", "oreb", "dreb", "reb", "ast", "stl", "blk", "tov", "pf", "plus_minus", "game_score", "double_doubles", "triple_doubles", "gp"]
TEAM_ADDED_UP = [*[c for c in data.SUMS], *[f"a_{c}" for c in data.SUMS], "margin", "won", "gp", "close_games", "close_wins"]
ATTRIBUTES = {"height", "weight", "age", "experience"}  # taken from the latest season, not added up
EARLIER_OPERATIONS = {"value", "compare", "rank"}


def seasons_of(s: StatQuery) -> list[str]:
    """The seasons a query spans, oldest first; none named: every season held up to the current one."""
    held = chat_seasons()[0]
    named = s.seasons or ([s.season] if s.span == "one" and s.season else [])
    if s.span == "change" and len(named) < 2:
        now = s.season or scope().season
        before = [x for x in sorted(held) if x < now]
        named = [before[-1], now] if before else [now]
    chosen = sorted(set(named)) if named else sorted(x for x in held if x <= scope().season)
    unknown = [x for x in chosen if x not in held]
    if unknown:
        raise QueryError(f"The database holds the {min(held)} to {max(held)} seasons, not {', '.join(unknown)}.", unknown_name=True)
    return chosen


def _words(seasons: list[str], kind: str) -> str:
    span = seasons[0] if len(seasons) == 1 else f"{seasons[0]} to {seasons[-1]}" if len(seasons) > 2 else f"{seasons[0]} and {seasons[1]}"
    return span + ("" if kind == "regular" else f" {KINDS[kind].lower()}")


def run(db, s: StatQuery) -> Fact:
    if s.topic == "roster":
        from app.services.history_service import roster_fact
        return roster_fact(db, s, seasons_of(s))
    if s.topic in ("other", "opinion"):
        raise QueryError("This kind of question is answered for one season at a time.")
    seasons = seasons_of(s)
    if s.span == "each":
        return _each(db, s, seasons)
    if s.span == "all":
        return _all(db, s, seasons)
    if s.span == "change":
        return _change(db, s, seasons)
    raise QueryError("Not a question across seasons.")


def _one(s: StatQuery) -> StatQuery:
    return s.model_copy(update={"span": "one", "seasons": [], "season": None})


# ------------------------------------------------------------------ each season side by side

def _each(db, s: StatQuery, seasons: list[str]) -> Fact:
    single = _one(s)
    results, missing = [], []
    for season in reversed(seasons):  # newest first
        with use_scope(season, s.season_type):
            try:
                results.append((season, qx.run(db, single)))
            except QueryError as error:
                if not error.unknown_name:
                    raise
                missing.append(season)
    if not results:
        raise QueryError(f"{' and '.join(s.players or s.teams) or 'They'} played in none of the seasons {_words(seasons, s.season_type)}.", unknown_name=True)
    answer = " ".join(f"{season}: {fact.answer}" for season, fact in results)
    if missing:
        answer += f" Not in {', '.join(missing)}: {' and '.join(s.players or s.teams)} did not play then."
    first = results[0][1]
    table = None
    if first.table:
        rank = s.operation in ("rank", "list", "count") and not (s.players or s.teams)
        keep = max(1, min(s.limit, 5)) if rank else None
        table = {"columns": ["Season", *first.table["columns"]],
                 "rows": [[season, *row] for season, fact in results if fact.table for row in (fact.table["rows"][:keep] if keep else fact.table["rows"])]}
    ids = list(dict.fromkeys(i for _, f in results for i in f.player_ids))
    teams = list(dict.fromkeys(i for _, f in results for i in f.team_ids))
    plan = [f"Seasons: each of {_words(seasons, s.season_type)}, side by side", *first.plan]
    return Fact(f"{first.title}, season by season", answer, " ".join(f.detail for _, f in results[:1] if f.detail), first.entity if len(results) == 1 else "league", ids[:12], teams[:12], table, plan)


# ------------------------------------------------------------------ the seasons added up

def _pooled_players(db, s: StatQuery, q: Query, seasons: list[str]) -> tuple[pd.DataFrame, StatQuery]:
    parts = []
    on = qx._teams(db, s.on_teams) if s.on_teams else []
    for season in seasons:
        with use_scope(season, s.season_type):
            frame = qx._season_frame(db, s, q)  # the whole game, or one part of it (game_parts)
            if on:  # players while on these teams: each season counts for the team the player ended it with
                frame = frame[frame["team"].isin([t["nba_team_id"] for t in on])]
            parts.append(frame.assign(_season=season))
    both = pd.concat(parts)
    if not len(both):
        return both, s
    total = both.groupby(level=0)[ADDED_UP].sum(min_count=1)  # what a part of the game does not record stays missing
    latest = both.sort_values("_season").groupby(level=0).tail(1).drop(columns=[c for c in ADDED_UP if c in both.columns])
    out = total.join(latest)
    out["seasons_played"] = both.groupby(level=0).size()
    return out, s.model_copy(update={"on_teams": []})


def _pooled_teams(db, s: StatQuery, q: Query, seasons: list[str]) -> pd.DataFrame:
    parts = []
    for season in seasons:
        with use_scope(season, s.season_type):
            parts.append(qx._season_frame(db, s, q).assign(_season=season))
    both = pd.concat(parts)
    columns = [c for c in TEAM_ADDED_UP if c in both.columns]
    out = both.groupby(level=0)[columns].sum(min_count=1).join(both.groupby(level=0)[["full_name", "conference", "nickname"]].last())
    return out.assign(team=out.index)


def _all(db, s: StatQuery, seasons: list[str]) -> Fact:
    single = _one(s)
    words = _words(seasons, s.season_type)
    with use_scope(seasons[-1], s.season_type):
        q = qx._slice(db, single)
    if q.last:
        raise QueryError("Last games are counted within one season; ask about one season, or each season.")
    used = [single.measure.stat, *single.measure.plus] if single.measure else []
    used += [c.stat for c in single.conditions]
    for key in used:
        metric = qx._metric(key, single.entity)
        if metric.season_only and key not in ATTRIBUTES:
            raise QueryError(f"{metric.label} is published for one season at a time, so it is not added up across seasons. Ask for each season instead.")
    if single.topic == "season":
        if single.entity == "player":
            frame, single = _pooled_players(db, single, q, seasons)
        else:
            frame = _pooled_teams(db, single, q, seasons)
        if not len(frame):
            raise QueryError(f"No games match in {words}.")
        with use_scope(seasons[-1], s.season_type):
            fact = qx._season(db, single, q, frame=frame, seasons=len(seasons), where_words=words)
    else:
        parts = []
        for season in seasons:
            with use_scope(season, s.season_type):
                parts.append(qx._game_rows(db, single, q).assign(season=season))
        rows = pd.concat(parts).reset_index(drop=True)
        with use_scope(seasons[-1], s.season_type):
            fact = qx._games(db, single, q, rows=rows, where_words=words)
    fact = qx.with_part_note(fact, single)
    fact.title = f"{fact.title}, {words} added up" if single.topic == "season" else f"{fact.title}, {words}"
    lead = fact.answer[:4]
    fact.answer = f"Over {words}: {fact.answer[0].lower() + fact.answer[1:] if lead in ('The ', 'Ther') else fact.answer}"
    averaged = single.topic == "season" and single.measure is not None and single.measure.basis != "total"  # totals need no minimum of games
    fact.plan = [f"Seasons: {words}, added up" + (" (at least 58 games a season for averages)" if averaged else ""), *fact.plan]
    return fact


# ------------------------------------------------------------------ from one season to the next

def _change(db, s: StatQuery, seasons: list[str]) -> Fact:
    if len(seasons) < 2:
        raise QueryError("A change needs two seasons; the database has no season before this one.")
    first, last = seasons[0], seasons[-1]
    single = _one(s)
    named = bool(single.players or single.teams)
    values, frames, notes = {}, {}, []
    for season in (seasons if named else (first, last)):  # someone named: every season asked about ("over the years")
        with use_scope(season, s.season_type):
            values[season], frames[season], measure, more = qx.season_values(db, single, minimums=not named)
            notes += [f"{n} in {season}" for n in more]
            where = " ".join(qx._slice(db, single).scope)  # "at home", "against the Los Angeles Lakers"
    words = f"from {first} to {last}" + ("" if s.season_type == "regular" else f" ({KINDS[s.season_type].lower()})")
    label = measure.label
    if named and len(seasons) > 2:
        return _change_over(db, single, seasons, values, measure, where, words)
    if named:
        with use_scope(last, s.season_type):
            try:
                subjects = qx._subjects(db, single)
            except QueryError:
                with use_scope(first, s.season_type):
                    subjects = qx._subjects(db, single)
        key = "player_id" if single.entity == "player" else "nba_team_id"
        parts, rows_out = [], []
        for p in subjects:
            a, b = values[first].get(p[key]), values[last].get(p[key])
            if a is None or b is None or pd.isna(a) or pd.isna(b):
                parts.append(f"{p['full_name']} did not play in both seasons")
                continue
            parts.append(f"{p['full_name']} {measure.show(a)} {label}{' ' + where if where else ''} in {first} and {measure.show(b)} in {last} ({_signed(_shown_change(a, b, measure), measure)})")
            rows_out.append([p["full_name"], measure.show(a), measure.show(b), _signed(_shown_change(a, b, measure), measure)])
        answer = "; ".join(parts) + "."
        table = {"columns": ["Player" if single.entity == "player" else "Team", first, last, "Change"], "rows": rows_out}
        ids = [p[key] for p in subjects]
        return Fact(f"{label}{' ' + where if where else ''} {words}", answer, "", f"{single.entity}:{ids[0]}" if len(ids) == 1 else "league", ids if single.entity == "player" else [], ids if single.entity == "team" else [],
                    table, [f"Seasons: {first} and {last}, the change between them", f"Measure: {label}", *([f"Only games {where}"] if where else [])])

    both = values[first].dropna().index.intersection(values[last].dropna().index)
    change = (values[last][both] - values[first][both]).dropna()
    order = change.sort_values(ascending=s.order == "lowest")
    if not len(order):
        return Fact(f"Change in {label} {words}", f"No one qualifies in both {first} and {last}.", "")
    names = frames[last]["full_name"]
    side = "rise" if s.order == "highest" else "drop"
    top = order.head(max(s.limit, 1))
    answer = f"Biggest {side} in {label} {words}: " + ", ".join(
        f"{k}. {names[i]} {_signed(_shown_change(values[first][i], values[last][i], measure), measure)} ({measure.show(values[first][i])} to {measure.show(values[last][i])})" for k, (i, v) in enumerate(top.items(), 1)) + "."
    detail = ("Qualified in both seasons: " + ", ".join(dict.fromkeys(notes)) + ".") if notes else ""
    table = {"columns": ["#", "Player" if single.entity == "player" else "Team", first, last, "Change"],
             "rows": [[k, names[i], measure.show(values[first][i]), measure.show(values[last][i]), _signed(_shown_change(values[first][i], values[last][i], measure), measure)] for k, (i, v) in enumerate(order.head(15).items(), 1)]}
    ids = [int(i) for i in order.index[:12]]
    return Fact(f"Change in {label} {words}", answer, detail, "league", ids if single.entity == "player" else [], ids if single.entity == "team" else [], table,
                [f"Seasons: {first} and {last}, the change between them", f"Measure: {label}", f"{'Biggest rise' if s.order == 'highest' else 'Biggest drop'} first, top {s.limit}",
                 *([f"Minimum: {', '.join(dict.fromkeys(notes))}"] if notes else [])])


def _shown_change(a: float, b: float, measure) -> float:
    """The change between the two numbers as shown (rounded), so "25.6 to 26.1" reads +0.5, not +0.4."""
    return round(float(b), measure.digits) - round(float(a), measure.digits)


def _change_over(db, single: StatQuery, seasons: list[str], values: dict, measure, where: str, words: str) -> Fact:
    """Someone named, over three or more seasons ("how has Booker's scoring changed over the years at home?"):
    every season, then the change from the first to the last season he played."""
    with use_scope(seasons[-1], single.season_type):
        try:
            subjects = qx._subjects(db, single)
        except QueryError:
            with use_scope(seasons[0], single.season_type):
                subjects = qx._subjects(db, single)
    key = "player_id" if single.entity == "player" else "nba_team_id"
    label, parts, rows_out = measure.label, [], []
    for p in subjects:
        held = [(x, values[x].get(p[key])) for x in seasons]
        played = [(x, v) for x, v in held if v is not None and not pd.isna(v)]
        if not played:
            parts.append(f"{p['full_name']} played in none of these seasons")
            continue
        listed = [f"{measure.show(v)} in {x}" for x, v in played]
        kind = "" if single.season_type == "regular" else f" in the {KINDS[single.season_type].lower()}"
        line = f"{p['full_name']}, {label}{' ' + where if where else ''}{kind}: {', '.join(listed[:-1])}{' and ' if len(listed) > 1 else ''}{listed[-1]}"
        if len(played) > 1:
            (x0, v0), (x1, v1) = played[0], played[-1]
            line += f" ({_signed(_shown_change(v0, v1, measure), measure)} from {x0} to {x1})"
        missing = [x for x, v in held if v is None or pd.isna(v)]
        if missing:
            line += f"; no games in {', '.join(missing)}"
        parts.append(line)
        change = _signed(_shown_change(played[0][1], played[-1][1], measure), measure) if len(played) > 1 else "–"
        rows_out.append([p["full_name"], *[measure.show(v) if v is not None and not pd.isna(v) else "–" for _, v in held], change])
    ids = [p[key] for p in subjects]
    table = {"columns": ["Player" if single.entity == "player" else "Team", *seasons, "Change"], "rows": rows_out}
    return Fact(f"{label}{' ' + where if where else ''}, {words}", "; ".join(parts) + ".", "", f"{single.entity}:{ids[0]}" if len(ids) == 1 else "league",
                ids if single.entity == "player" else [], ids if single.entity == "team" else [], table,
                [f"Seasons: {', '.join(seasons)}, each one, then the change from the first to the last", f"Measure: {label}", *([f"Only games {where}"] if where else [])])


def _signed(value: float, measure) -> str:
    shown = measure.show(abs(value))
    return f"{'+' if value >= 0 else '-'}{shown.lstrip('+-')}"


# ------------------------------------------------------------------ the line on earlier seasons

def earlier_line(db, s: StatQuery, fact: Fact) -> str:
    """For a question that named no season: the same question in the seasons before, in one sentence.
    "Earlier seasons: 2024-25 Shai Gilgeous-Alexander 32.7, 2023-24 Luka Dončić 33.9." Empty when it
    would not make sense (no table, a slice of the last games, an unknown name, other kinds of games)."""
    held = chat_seasons()[0]
    now = scope().season
    before = [x for x in sorted(held, reverse=True) if x < now]
    if (not before or s.season is not None or s.span != "one" or s.operation not in EARLIER_OPERATIONS or s.topic not in ("season", "single_game")
            or s.last_games or not fact.table or len(fact.table.get("rows") or []) == 0):
        return ""
    parts = []
    for season in before:
        with use_scope(Scope(season, scope().kind)):
            try:
                other = qx.run(db, s)
            except QueryError:
                continue
        if not other.table or not other.table.get("rows"):
            continue
        columns, rows_ = other.table["columns"], other.table["rows"]
        if s.players or s.teams:  # each one named: "Jalen Brunson 26.0"
            shown = ", ".join(f"{r[0]} {r[-1]}" for r in rows_ if r[-1] != "no data") if len(rows_) > 1 else (rows_[0][-1] if rows_[0][-1] != "no data" else "")
        else:  # the leader: "Shai Gilgeous-Alexander 32.7"
            shown = f"{rows_[0][1]} {rows_[0][-1]}" if columns[0] == "#" else ""
        if shown:
            parts.append(f"{season} {shown}")
    return f"Earlier seasons: {'; '.join(parts)}." if parts else ""


# ------------------------------------------------------------------ the best single season (live site, 2026-12-17)

# "The most minutes in a season", "highest win percentage in a single season": no season named, so every season
# held is a candidate; one season of a player or a team is one row. Read on one season, these questions answered
# for the current season only, which a hand-scored answer counted as half right.
ONE_SEASON_WORDS = re.compile(r"\b(?:in|during|for|over|of) (?:a|any|one|a single|any single|any one|one single) season\b|\bsingle[- ]season\b|\bseason records?\b|\bseason since\b", re.I)


ADDED_UP_WORDS = re.compile(r"\b(?:over|across|in|during) (?:the |these |those |all |his |her |their )?(?:last |past )?(?:\w+ )?seasons\b|\bcareer\b|\bsince\b|\bcombined\b|\bin total\b|\badded up\b", re.I)


# No season named and no word for "now": every season held is searched (the author's rule after the second hand-scored
# sample, 2026-12-17: "Booker vs the Thunder", "players who shot 50/40/90", "most points by a teenager in a game").
NOW_WORDS = re.compile(r"\bthis (?:season|year)\b|\bcurrent(?:ly)?\b|\bright now\b|\bso far\b|\blead(?:s|ing)?\b|\bleaders?\b|\btoday\b|\btonight\b"
                       r"|\blately\b|\brecent(?:ly)?\b|\bthese days\b|\blast \d+ games\b|\bnow\b"
                       # "which rookie is scoring the most?", "players are averaging 20": the present tense is this season
                       r"|\b(?:is|are|'s|'re) (?:\w+ )?(?:scoring|averaging|shooting|leading|playing|putting up|dropping)\b", re.I)


def _unnamed(s: StatQuery, english: str) -> bool:
    """No season named (the words or the model), nothing that means the current one."""
    return (len(chat_seasons()[0]) > 1 and s.season is None and not s.dates and not s.last_games and not s.months
            and not NOW_WORDS.search(english))


def best_season_wanted(s: StatQuery, english: str) -> bool:
    """Season numbers ranked or listed over every season held, one season of a player or team a row."""
    one = s.span == "one" and not s.seasons
    # span "all" with "in a season": one season of any, not the seasons added up ("most wins in a season since 2023")
    all_but_one = s.span == "all" and (bool(ONE_SEASON_WORDS.search(english)) or not ADDED_UP_WORDS.search(english))
    ranked = s.operation == "rank" and not (s.players or s.teams)
    listed = s.operation in ("list", "count") and bool(s.conditions) and not (s.players or s.teams)
    return (one or all_but_one) and _unnamed(s, english) and s.topic in ("season", "game_count") and (ranked or listed)


def every_game_wanted(s: StatQuery, english: str) -> bool:
    """Single games over every season held ("most points by a teenager in a game")."""
    return s.span == "one" and not s.seasons and _unnamed(s, english) and s.topic == "single_game" and s.operation == "rank" and not (s.players or s.teams)


def best_season(db, s: StatQuery) -> Fact:
    single = qx.counted_games(_one(s))
    seasons = seasons_of(s.model_copy(update={"span": "all", "season": None}))  # "since 2023": the seasons the model named
    if single.measure is None and single.topic == "season" and single.conditions:  # a list by its conditions: the first statistic's number
        c = next((c for c in single.conditions if c.stat not in qx.ATTRIBUTES), single.conditions[0])  # points, not the age
        single = single.model_copy(update={"measure": Measure(stat=c.stat, basis="per_game" if c.basis == "in_game" else c.basis)})
    entity, key = single.entity, ("player_id" if single.entity == "player" else "team")
    parts, label, show, notes, plan = [], None, None, [], []
    for season in seasons:
        with use_scope(season, s.season_type):
            teams = data.team_list(db)["full_name"]
            if single.topic == "season":
                try:
                    values, frame, measure, more = qx.season_values(db, single)
                    ids = qx._subjects(db, single)
                except QueryError as error:
                    if error.unknown_name:  # a named player who did not play that season
                        continue
                    raise
                label, show, notes = measure.label, measure.show, more or notes
                if ids:
                    values = values.reindex([p["player_id"] if entity == "player" else p["nba_team_id"] for p in ids]).dropna()
                if not len(values):
                    continue
                part = pd.DataFrame({"value": values, "name": [qx._name(frame, i) for i in values.index],
                                     "club": [teams.get(frame.loc[i, "team"], "") if entity == "player" else "" for i in values.index],
                                     "minutes": frame["minutes"].reindex(values.index) if "minutes" in frame else 0})
            else:  # games that meet the conditions, counted in each season
                q = qx._slice(db, single)
                rows = qx._game_rows(db, single, q)
                rows, _ = qx._group(db, single, rows, "team")
                whole = [c for c in single.conditions if c.basis != "in_game"]
                if whole:
                    kept = qx._filter(qx._season_frame(db, single, Query(text="")), single, whole, entity)
                    rows = rows[rows[key].isin(kept.index)]
                rows = qx._filter(rows, single, [c for c in single.conditions if c.basis == "in_game"], entity)
                if not len(rows):
                    continue
                counts = rows.groupby(key).size()
                first = rows.drop_duplicates(key).set_index(key)
                label = "games with " + (qx.conditions_words(single.conditions, entity) or "any condition") + (f" {' '.join(q.scope)}" if q.scope else "")
                show = lambda v: f"{int(v)}"  # noqa: E731
                part = pd.DataFrame({"value": counts, "name": first["full_name"].reindex(counts.index),
                                     "club": [teams.get(first.loc[i, "team"], "") if entity == "player" and "team" in first else "" for i in counts.index], "minutes": 0})
            parts.append(part.assign(season=season, id=part.index))
    words = _words(seasons, s.season_type)
    if single.topic == "season" and label and (where := " ".join(qx._slice(db, single).scope)):
        label = f"{label} {where}"  # "win percentage on the road": the slice was counted, now it is said (a diagnostic question, 2026-12-17)
    conditions = " and ".join(qx._condition_words(c, entity) for c in single.conditions)
    if not parts:
        if single.operation in ("list", "count") and conditions:
            closest = []
            for season in reversed(seasons):  # each season's closest, as one season's answer gives it (query_executor._closest_season)
                with use_scope(season, s.season_type):
                    try:
                        said = qx.run(db, single).answer
                    except QueryError:
                        continue
                if "Closest: " in said:
                    closest.append(f"{season}: " + said.split("Closest: ", 1)[1].split(" Qualified:")[0].rstrip("."))
            return Fact(f"Seasons with {conditions}, {words}", f"No {'player' if entity == 'player' else 'team'} had a season with {conditions} in {words}."
                        + (" Closest, by season: " + "; ".join(closest) + "." if closest else ""), "",
                        plan=[f"Seasons: {words}, each season on its own"])
        raise QueryError(f"Nothing matches in any season from {words}.")
    every = pd.concat(parts, ignore_index=True).dropna(subset=["value"])
    every = every.sort_values(["value", "minutes", "season"], ascending=[single.order != "highest", False, False]).reset_index(drop=True)
    if single.measure is not None and single.measure.stat in qx.ATTRIBUTES:  # height, age: a player once, not once a season
        every = every.sort_values(["value", "season"], ascending=[single.order != "highest", False]).drop_duplicates("id").reset_index(drop=True)  # his latest season
    if single.operation in ("list", "count"):
        who = lambda r: f"{r['name']} ({r['season']}{', ' + r['club'] if r['club'] else ''})"  # noqa: E731
        listed = every.head(qx.LISTED)
        answer = (f"{len(every)} {'player' if entity == 'player' else 'team'} seasons with {conditions} in {words}: "
                  + ", ".join(f"{who(r)} {show(r['value'])}" for _, r in listed.iterrows()) + (f" and {len(every) - len(listed)} more" if len(every) > len(listed) else "") + ".")
        table = {"columns": ["#", "Player" if entity == "player" else "Team", "Season", *(["Team"] if entity == "player" else []), label],
                 "rows": [[k, r["name"], r["season"], *([r["club"]] if entity == "player" else []), show(r["value"])] for k, (_, r) in enumerate(listed.head(25).iterrows(), 1)]}
        pairs = list(dict.fromkeys((int(r["id"]), r["season"]) for _, r in listed.iterrows()))[:12]
        detail = ("Qualified in each season: " + ", ".join(notes) + " (NBA.com leaderboard rule).") if notes else ""
        return Fact(f"Seasons with {conditions}, {words}", answer, detail, "league", [i for i, _ in pairs] if entity == "player" else [], [i for i, _ in pairs] if entity == "team" else [],
                    table, [f"Seasons: {words}, each season of a {'player' if entity == 'player' else 'team'} counted on its own", f"Kept: {conditions}"],
                    id_seasons=[x for _, x in pairs] if entity == "player" else None)
    side = ("most" if single.order == "highest" else "fewest") if single.topic == "game_count" else ("highest" if single.order == "highest" else "lowest")
    top = every.iloc[0]
    tied = every[every["value"] == top["value"]]
    who = lambda r: f"{r['name']} ({r['season']}{', ' + r['club'] if r['club'] else ''})"  # noqa: E731
    answer = f"{' and '.join(who(r) for _, r in tied.iterrows())}: {show(top['value'])} {label}, the {side} in a single season from {words}."
    rest = every.iloc[len(tied): len(tied) + max(NEXT_BEST, single.limit - 1)]
    if len(rest):
        answer += " Next: " + ", ".join(f"{who(r)} {show(r['value'])}" for _, r in rest.iterrows()) + "."
    now = scope().season
    current = every[every["season"] == now].head(1)
    if len(current) and current.index[0] >= len(tied) + len(rest):
        r = current.iloc[0]
        answer += f" In {now} the {side} is {r['name']} with {show(r['value'])}, number {current.index[0] + 1} of all seasons."
    shown = every.head(max(15, single.limit))
    table = {"columns": ["#", "Player" if entity == "player" else "Team", "Season", *(["Team"] if entity == "player" else []), label],
             "rows": [[k, r["name"], r["season"], *([r["club"]] if entity == "player" else []), show(r["value"])] for k, (_, r) in enumerate(shown.iterrows(), 1)]}
    pairs = list(dict.fromkeys((int(r["id"]), r["season"]) for _, r in shown.iterrows()))[:12]
    ids = [i for i, _ in pairs]
    detail = ("Qualified in each season: " + ", ".join(notes) + " (NBA.com leaderboard rule).") if notes else ""
    plan = [f"Seasons: {words}, each season of a {'player' if entity == 'player' else 'team'} counted on its own",
            f"{'Players' if entity == 'player' else 'Teams'} ranked by {label}, best single season first", *([f"Kept: {conditions}"] if conditions else [])]
    return Fact(f"Best single seasons by {label}, {words}", answer, detail, "league", ids if entity == "player" else [], ids if entity == "team" else [], table, plan,
                id_seasons=[x for _, x in pairs] if entity == "player" else None)


NEXT_BEST = 4

# "Most points in a season" can mean the season's total, the best average or the best single game (51, hand-scored):
# with no word for which, all three are given, each across every season held.
SAID_WHICH = re.compile(r"per game|\bppg\b|\brpg\b|\bapg\b|averag|\btotal\b|in a (?:single )?game|in one game|percentage|\bpct\b|%|\brate\b", re.I)
COUNTED = {"points", "rebounds", "reb", "assists", "ast", "steals", "stl", "blocks", "blk", "threes", "tpm", "three_pointers", "turnovers", "tov"}


def three_readings_wanted(s: StatQuery, english: str) -> bool:
    return (s.entity == "player" and s.topic == "season" and s.measure is not None and not s.measure.plus and s.measure.divide_by is None
            and s.measure.stat in COUNTED and not s.conditions and not s.players and s.order == "highest" and not SAID_WHICH.search(english)
            and bool(ONE_SEASON_WORDS.search(english)))  # "most points in a season", not "who is the best passer?"


def three_readings(db, s: StatQuery) -> Fact:
    total = best_season(db, s.model_copy(update={"measure": s.measure.model_copy(update={"basis": "total"}), "limit": 3}))
    average = best_season(db, s.model_copy(update={"measure": s.measure.model_copy(update={"basis": "per_game"}), "limit": 3}))
    game = run(db, s.model_copy(update={"topic": "single_game", "span": "all", "seasons": [], "measure": s.measure.model_copy(update={"basis": "per_game"}), "limit": 3}))
    rule = f" ({average.detail.removeprefix('Qualified in each season: ').rstrip('.')}; totals and single games need no minimum.)" if average.detail else ""
    answer = (f"\"In a season\" can be read three ways. Season total: {total.answer} Season average: {average.answer}{rule} Single game: {game.answer}")
    plan = [total.plan[0], "Read three ways, as the question does not say which: the season total, the season average and the best single game", *total.plan[1:]]
    pairs = list(dict.fromkeys([*zip(total.player_ids, total.id_seasons or []), *zip(average.player_ids, average.id_seasons or [])]))[:12]
    return Fact(f"{s.measure.stat.title()} in a season, read three ways", answer, total.detail, "league",
                [i for i, _ in pairs], [], total.table, plan, id_seasons=[x for _, x in pairs])
