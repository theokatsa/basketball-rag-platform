"""Answers the word-matching reader gives on the live site only (several seasons; added 2026-12-01).

fact_engine.answer asks this module first when the question is read on the live site (Query.live):
  plays and game flow       play_facts.py (buzzer-beaters, game-winners, comebacks, technicals, ...)
  the champion, a series    "Who won the 2025 Finals?", "Who won the West finals?", "How did the Knicks do in the playoffs?"
  postseason teams          "Which teams played in the 2025 play-in?", "Which teams made the playoffs in 2024?"
  player streaks            "Longest streak of 30-point games", "How many games in a row did Jokic have a double-double?"
  the last or first time    "When did the Celtics last lose?", "When did LeBron last score 40?"
  one game                  "What happened in the Lakers Celtics game on January 23, 2025?" (score by quarter, leaders, flow)
  parts of the game         "Who made the most threes in clutch time?", "most points in overtime", a quarter of one game
An evaluation pins one season and never gets here, so its answers are those of before.
"""

from __future__ import annotations

import re
from dataclasses import replace

import pandas as pd

from app.core.scope import scope
from app.services import league_data as data, play_facts, plays
from app.services import team_facts as tf
from app.services.metrics import PLAYER_BY_KEY
from app.services.query_planner import has
from app.services.question_reader import LEAST, MOST, Fact, Query, descending, describe_plan, ids_of, slice_games, wants_total, where_words

PERIOD = {1: "1st", 2: "2nd", 3: "3rd", 4: "4th"}


def answer(db, q: Query) -> Fact | None:
    low = q.low
    for handler in (play_facts.answer, champion, postseason_teams, player_streak, last_time, game_summary, game_log, parts):
        if (fact := handler(db, q)) is not None:
            return fact
    return None


def _day(d) -> str:
    return f"{d.day} {d:%B %Y}"


# ------------------------------------------------------------------ playoffs: the champion, series, who took part

CHAMPION = (r"won the (?:\d{4} )?(?:nba )?(?:championship|title|finals|chip|ring|trophy)|(?:nba )?champions?\b|win the (?:\d{4} )?(?:nba )?(?:championship|title|finals)"
            r"|who won it all|title winners?|larry o'?brien|who won the (?:\w+ )?(?:conference finals|series|round)|series (?:result|winner)s?|won the series")


def series(db) -> list[dict]:
    """Every playoff series of the scope: round, the two teams, wins, the winner (4 wins), its games."""
    games = data.team_games(db)
    games = games[games.game_id.astype(str).str[2] == "4"]
    out = []
    for key, rows in games.groupby(games.game_id.astype(str).str[:9]):
        wins = rows.groupby("team")["won"].sum()
        teams = list(wins.index)
        if len(teams) != 2:
            continue
        winner = next((t for t in teams if wins[t] >= 4), None)
        out.append({"round": int(key[7]), "teams": teams, "wins": {int(t): int(wins[t]) for t in teams}, "winner": winner, "games": rows[rows.team == teams[0]].sort_values("game_date"), "key": key})
    return sorted(out, key=lambda s: (s["round"], s["key"]))


def _series_words(s: dict, names) -> str:
    a, b = sorted(s["teams"], key=lambda t: -s["wins"][t])
    wa, wb = s["wins"][a], s["wins"][b]
    if s["winner"] is not None:
        return f"the {names[a]} beat the {names[b]} {wa}-{wb}"
    if wa == wb:
        return f"the {names[a]} and the {names[b]} were level {wa}-{wb}"
    return f"the {names[a]} led the {names[b]} {wa}-{wb}"


def champion(db, q: Query) -> Fact | None:
    low = q.low
    if scope().kind != "playoffs" or not (has(CHAMPION, low) or (q.round and has(r"who won|winner|who beat|result", low)) or (q.teams and has(r"how did|how far|series|eliminat\w*|knock\w* out|lost to|beat", low))):
        return None
    names = data.team_list(db)["full_name"]
    held = series(db)
    if not held:
        return Fact("Playoffs", f"No playoff series of {scope().season} is in the database.", "", plan=describe_plan(q, "Playoff series"))
    round_names = {1: "first round", 2: "second round", 3: "conference finals", 4: "Finals"}
    plan = describe_plan(q, "Playoff series from the game ids (round and series)")
    named = ids_of(q.teams + q.roster + q.opponents)
    if named and not has(CHAMPION, low) or (named and q.round is None and not has(r"finals|champion\w*|title", low)):
        own = [s for s in held if set(named) & set(s["teams"])]
        if len(named) >= 2:
            own = [s for s in own if set(named[:2]) <= set(s["teams"])] or own
        if not own:
            return Fact("Playoff series", f"The {' and '.join(names[t] for t in named)} played no playoff series in {scope().season}.", "", plan=plan)
        lines = [f"{round_names[s['round']]}: {_series_words(s, names)}" for s in own]
        last = own[-1]
        team = named[0]
        end = ""
        if len(named) == 1 and last["winner"] is not None:
            end = (f" The {names[team]} won the {scope().season[:2]}{scope().season[5:]} title." if last["round"] == 4 and last["winner"] == team else
                   f" They were knocked out in the {round_names[last['round']]}." if last["winner"] != team else "")
        answer = "; ".join(lines) + "." + end
        table = {"columns": ["Round", "Series", "Result"], "rows": [[round_names[s["round"]], " - ".join(names[t] for t in s["teams"]), " - ".join(str(s["wins"][t]) for t in s["teams"])] for s in own]}
        return Fact(f"{' and '.join(names[t] for t in named)} in the {scope().season} playoffs", answer[0].upper() + answer[1:], "Rounds and series from NBA.com's playoff game ids.", f"team:{team}", [], list(named), table, plan)
    rnd = q.round or (3 if has(r"conference finals?", low) else 4)
    chosen = [s for s in held if s["round"] == rnd]
    if rnd == 3 and has(r"\beast", low):
        chosen = [s for s in chosen if all(data.team_list(db).at[t, "conference"] == "East" for t in s["teams"])]
    elif rnd == 3 and has(r"\bwest", low):
        chosen = [s for s in chosen if all(data.team_list(db).at[t, "conference"] == "West" for t in s["teams"])]
    if not chosen:
        return Fact(round_names[rnd].capitalize(), f"The {round_names[rnd]} of {scope().season} are not in the database.", "", plan=plan)
    lines = [_series_words(s, names) for s in chosen]
    answer = "; ".join(lines) + "."
    final = chosen[0]
    if rnd == 4 and final["winner"] is not None:
        loser = next(t for t in final["teams"] if t != final["winner"])
        answer = f"The {names[final['winner']]} won the {scope().season} NBA title, beating the {names[loser]} {final['wins'][final['winner']]}-{final['wins'][loser]} in the Finals."
    games = pd.concat([s["games"] for s in chosen])
    detail = "Games: " + "; ".join(f"{_day(g.game_date)}: {names[g.team]} {int(g.points)}-{int(g.a_points)} {names[g.opp]}{' (OT)' if g.overtime else ''}" for g in games.itertuples()) + "."
    table = {"columns": ["Date", "Team", "Score", "Opponent"], "rows": [[f"{g.game_date:%Y-%m-%d}", names[g.team], f"{int(g.points)}-{int(g.a_points)}", names[g.opp]] for g in games.itertuples()]}
    winners = [s["winner"] for s in chosen if s["winner"] is not None]
    return Fact(f"{round_names[rnd].capitalize()} {scope().season}", answer[0].upper() + answer[1:], detail, f"team:{winners[0]}" if len(winners) == 1 else "league", [], winners or [t for s in chosen for t in s["teams"]], table, plan)


def postseason_teams(db, q: Query) -> Fact | None:
    low = q.low
    if scope().regular or not has(r"which teams|what teams|who (?:made|played in|was in|were in|qualified for|reached)|teams (?:in|that made|that played|that reached)|list (?:of )?(?:the )?teams|how many teams", low) or q.teams:
        return None
    names = data.team_list(db)["full_name"]
    games = data.team_games(db)
    plan = describe_plan(q, f"Teams in the {scope().label}")
    if scope().kind == "playin":
        lines = [f"{names[g.team]} beat {names[g.opp]} {int(g.points)}-{int(g.a_points)} on {_day(g.game_date)}" for g in games[games.won].itertuples()]
        teams = sorted(set(games.team), key=lambda t: names[t])
        answer = f"{len(teams)} teams played in the {scope().season} play-in: {', '.join(names[t] for t in teams)}. Results: " + "; ".join(lines) + "."
        return Fact(f"{scope().season} play-in", answer, "", "league", [], teams, None, plan)
    held = series(db)
    out = {}
    for s in held:
        for t in s["teams"]:
            out[t] = s["round"] if s["winner"] != t else s["round"] + 1
    order = sorted(out, key=lambda t: (-out[t], names[t]))
    reached = {1: "out in the first round", 2: "out in the second round", 3: "out in the conference finals", 4: "lost in the Finals", 5: "champions"}
    answer = f"{len(order)} teams made the {scope().season} playoffs: " + ", ".join(f"{names[t]} ({reached[out[t]]})" for t in order) + "."
    return Fact(f"{scope().season} playoff teams", answer, "From the playoff games held.", "league", [], order, {"columns": ["Team", "Finished"], "rows": [[names[t], reached[out[t]]] for t in order]}, plan)


# ------------------------------------------------------------------ player streaks

STREAK = r"streaks?|in a row|consecutive|straight games|games straight|successive"


def _streak_test(q: Query, frame: pd.DataFrame) -> tuple[pd.Series, str] | None:
    """The condition each game must meet, and its words."""
    low = q.low
    tests, words = [], []
    names = {"points": "points", "reb": "rebounds", "ast": "assists", "stl": "steals", "blk": "blocks", "tpm": "threes", "tov": "turnovers"}
    for column, op, value in q.thresholds:
        tests.append({">=": frame[column] >= value, ">": frame[column] > value, "<": frame[column] < value, "<=": frame[column] <= value, "==": frame[column] == value}[op])
        words.append(f"{'at least' if op == '>=' else 'more than' if op == '>' else 'fewer than' if op == '<' else 'at most' if op == '<=' else 'exactly'} {value:g} {names.get(column, column)}")
    if any(m.key == "triple_doubles" for m in q.metrics):
        tests.append(frame["triple_doubles"] >= 1)
        words.append("a triple-double")
    elif any(m.key == "double_doubles" for m in q.metrics):
        tests.append(frame["double_doubles"] >= 1)
        words.append("a double-double")
    if has(r"double figures|double[- ]digits?", low):
        tests.append(frame["points"] >= 10)
        words.append("at least 10 points")
    for pattern, column, said in ((r"(?:made|make|makes|hit|hits|with|making|hitting|had|have) (?:a|at least one|one or more) (?:three|3|three[- ]pointer|3[- ]pointer)|threes? made", "tpm", "a made three"),
                                  (r"(?:with|recorded|had|getting) (?:a|at least one) steal", "stl", "a steal"), (r"(?:with|recorded|had|getting) (?:a|at least one) block", "blk", "a block")):
        if has(pattern, low) and not any(w.endswith(names.get(column, "")) for w in words):
            tests.append(frame[column] >= 1)
            words.append(said)
    if not tests:
        return None
    hit = tests[0]
    for t in tests[1:]:
        hit = hit & t
    return hit, " and ".join(words)


def _runs(hit: pd.Series, dates: pd.Series) -> tuple[int, object, object, int]:
    """(the longest run of True, its first day, its last day, the run at the end)."""
    best, start, top = 0, None, (0, None, None)
    run = 0
    for ok, day in zip(hit, dates):
        if ok:
            run += 1
            start = day if run == 1 else start
            if run > top[0]:
                top = (run, start, day)
        else:
            run = 0
    return top[0], top[1], top[2], run


def player_streak(db, q: Query) -> Fact | None:
    low = q.low
    if not has(STREAK, low) or q.teams and not q.players and not q.roster:
        return None
    frame = slice_games(data.box_scores(db), q, "player_id")
    test = _streak_test(q, frame)
    if test is None:
        return None
    hit, condition = test
    frame = frame.assign(hit=hit.values)
    folk = data.people(db)
    plan = describe_plan(q, f"Longest run of games in a row with {condition} (games he played)")
    detail = "Streaks count the games a player played, in order; a game he missed does not break one. Within one season and kind of games."
    if q.players:
        lines = []
        for p in q.players:
            own = frame[frame.player_id == p["player_id"]]
            n, a, b, now = _runs(own.hit, own.game_date)
            lines.append(f"{p['full_name']}'s longest streak of games with {condition}{where_words(q)} in {scope().label} was {n} {'game' if n == 1 else 'games'}"
                         + (f", from {_day(a)} to {_day(b)}" if n > 1 else f", on {_day(a)}" if n == 1 else "")
                         + (f"; he ended it on a streak of {now}" if now > 1 and now != n else "") + ".")
        return Fact(f"Streaks of games with {condition}", " ".join(lines), detail, f"player:{q.players[0]['player_id']}", ids_of(q.players), plan=plan)
    roster = ids_of(q.roster)
    if roster:
        frame = frame[frame.team.isin(roster)]
    best = []
    for pid, own in frame.groupby("player_id"):
        n, a, b, _ = _runs(own.hit, own.game_date)
        if n:
            best.append((n, a, b, int(pid)))
    if not best:
        return Fact(f"Streaks of games with {condition}", f"No player had a game with {condition}{where_words(q)}.", detail, plan=plan)
    best.sort(key=lambda x: (-x[0], x[1]))
    name = lambda pid: folk.at[pid, "full_name"] if pid in folk.index else "?"  # noqa: E731
    top = best[:8]
    lead = [x for x in top if x[0] == top[0][0]]
    answer = "; ".join(f"{name(pid)}: {n} games in a row with {condition}, from {_day(a)} to {_day(b)}" for n, a, b, pid in lead) + f", the longest{where_words(q)} in {scope().label}."
    rest = [x for x in top if x not in lead]
    if rest:
        answer += " Next: " + ", ".join(f"{name(pid)} {n}" for n, a, b, pid in rest) + "."
    table = {"columns": ["#", "Player", "Games in a row", "From", "To"], "rows": [[k, name(pid), n, f"{a:%Y-%m-%d}", f"{b:%Y-%m-%d}"] for k, (n, a, b, pid) in enumerate(top, 1)]}
    return Fact(f"Longest streaks of games with {condition}", answer, detail, "league", [pid for *_, pid in top], [], table, plan)


# ------------------------------------------------------------------ the last (or first) time

LAST = r"(?:the )?last time|last (?:lost|lose|loss|won|win|victory|defeat|beat|scored|had|made|played)|most recent (?:loss|win|victory|defeat|time)|when (?:did|was|were) .{0,60}\blast\b"
FIRST = r"(?:the )?first time|first (?:loss|win|victory|defeat) of the (?:regular )?season|first (?:lost|won)"


def _held_scopes() -> list:
    """Every season and kind of games held, newest first: where "the last time" is looked for when no season is named."""
    from app.core.scope import Scope, chat_seasons
    seasons, postseason = chat_seasons()
    return [Scope(s, k) for s in sorted(seasons, reverse=True) for k in (("playoffs", "playin", "regular") if postseason else ("regular",)) if s <= scope().season]


def last_time(db, q: Query) -> Fact | None:
    from app.core.scope import use_scope
    low = q.low
    latest = bool(has(LAST, low))
    if not (latest or has(FIRST, low)) or not (q.teams or q.players or q.roster):
        return None
    if q.players and not (q.thresholds or any(m.key in ("double_doubles", "triple_doubles") for m in q.metrics)):
        return None
    named = bool(re.search(r"\b20\d\d\b|\bseason\b|playoffs?|play-?in|finals", q.text, re.I))
    scopes = [scope()] if named or not latest else _held_scopes()
    best = None
    for s in scopes:
        try:
            with use_scope(s):
                found = _last_in(db, q, latest)
        except Exception:  # noqa: BLE001 - that season or kind of games is not held
            db.rollback()
            continue
        if found and (best is None or found[0] > best[0]):
            best = found
        if found and named:
            break
    if best is None:
        return _last_in(db, q, latest, empty=True)
    return best[1]


def _last_in(db, q: Query, latest: bool, empty: bool = False) -> tuple | Fact | None:
    """(the day, the answer) of the last (or first) such game in the scope; empty: the answer when there is none."""
    low = q.low
    teams = data.team_list(db)
    if q.players:
        frame = slice_games(data.box_scores(db), q, "player_id")
        test = _streak_test(q, frame)
        if test is None:
            return None
        hit, condition = test
        rows = frame[hit.values & frame.player_id.isin(ids_of(q.players))]
        who = " and ".join(p["full_name"] for p in q.players)
        plan = describe_plan(q, f"{'Last' if latest else 'First'} game with {condition}")
        if empty or not len(rows):
            return Fact(f"Games with {condition}", f"{who} had no game with {condition}{where_words(q)} in the seasons held.", "", plan=plan) if empty else None
        r = rows.iloc[-1] if latest else rows.iloc[0]
        answer = (f"{'The last' if latest else 'The first'} time {who} had {condition}{where_words(q)} was on {_day(r.game_date)} ({scope().label}), "
                  f"{'at home against' if r.home else 'at'} the {teams.at[r.opp, 'full_name']}: {int(r.points)} points, {int(r.reb)} rebounds, {int(r.ast)} assists ({'won' if r.won else 'lost'}). "
                  f"{len(rows)} such {'game' if len(rows) == 1 else 'games'} in {scope().label}.")
        return r.game_date, Fact(f"Games with {condition}", answer, "", f"player:{q.players[0]['player_id']}", ids_of(q.players), plan=plan)
    team = (q.teams or q.roster)[0]
    games = slice_games(data.team_games(db), replace(q, won=None), "team")
    games = games[games.team == team["nba_team_id"]]
    others = [t for t in ids_of((q.teams + q.roster)[1:] + q.opponents) if t != team["nba_team_id"]]
    if others:  # "the last time the Lakers beat the Celtics"
        games = games[games.opp.isin(others)]
    if has(r"\blos[est]\w*|loss\w*|defeat\w*|beaten", low):
        games, what = games[~games.won], "loss"
    elif has(r"\bw[io]n\b|wins?|victor\w*|beat\b", low):
        games, what = games[games.won], "win"
    else:
        what = "game"
    against = f" against the {' and the '.join(teams.at[t, 'full_name'] for t in others)}" if others else ""
    plan = describe_plan(q, f"{'Last' if latest else 'First'} {what}")
    if empty or not len(games):
        return Fact(f"{team['full_name']}: {what}", f"The {team['full_name']} had no {what}{against}{where_words(q)} in the seasons held.", "", plan=plan) if empty else None
    g = games.iloc[-1] if latest else games.iloc[0]
    answer = (f"The {play_facts.possessive(team['full_name'])} {'last' if latest else 'first'} {what}{against}{where_words(q)} came on {_day(g.game_date)} ({scope().label}): "
              f"{int(g.points)}-{int(g.a_points)} {'at home against' if g.home else 'at'} the {teams.at[g.opp, 'full_name']}{' after overtime' if g.overtime else ''}.")
    return g.game_date, Fact(f"{team['full_name']}: {'last' if latest else 'first'} {what}", answer, "", f"team:{team['nba_team_id']}", [], [team["nba_team_id"]], plan=plan)


# ------------------------------------------------------------------ one game

SUMMARY = (r"what happened|how did (?:the|that) game go|recap|summary|summari[sz]e|box ?score|final score|\bscore\b|who won|results?|halftime|half[- ]time|"
           r"(?:at|by) (?:the )?half|quarter[- ]by[- ]quarter|by quarters?|each quarter|tell me about (?:the|that|this) game|who led|how close|lead changes")


def one_game(db, q: Query) -> pd.DataFrame | None:
    """The two rows (one per team) of the one game the question names, or None."""
    named = ids_of(q.teams + q.roster + q.opponents)
    if not named or not (q.dates or q.day or q.start is not None or q.round or q.last):
        return None
    games = slice_games(data.team_games(db), replace(q, opponents=[], won=None, home=None, keep=None, opp_ids=None), "team")
    if len(named) >= 2:
        games = games[games.team.isin(named) & games.opp.isin(named)]
    else:
        games = games[games.team.isin(named)]
    ids = games.game_id.unique()
    if len(ids) != 1:
        return None
    full = data.team_games(db)
    return full[full.game_id == ids[0]].sort_values("home")


def game_summary(db, q: Query) -> Fact | None:
    low = q.low
    if q.players or not (has(SUMMARY, low) or q.last == 1 or q.first == 1 or has(r"\b(?:last|first|most recent|latest) game\b", q.text)) \
            or has(r"\bwho (?:scored|had|made|grabbed|led|leads)|most (?:points|rebounds|assists|steals|blocks|threes)|leading (?:scorer|rebounder|passer)|top (?:scorer|rebounder|passer)|led (?:the )?\w+ in", low) \
            or (q.metrics and has(r"\bwho\b|which players?", low)):  # a player's number in that game, not the game's story
        return None
    two = one_game(db, q)
    if two is None:
        return None
    teams, folk = data.team_list(db), data.people(db)
    away, home = two.iloc[0], two.iloc[1]
    winner, loser = (home, away) if home.won else (away, home)
    periods = sorted(int(c[1:]) for c in two.columns if re.fullmatch(r"q\d+", c) and pd.notna(home[c]))
    line = lambda r: "-".join(f"{int(r[f'q{p}'])}" for p in periods)  # noqa: E731
    half = (int(away.q1 + away.q2), int(home.q1 + home.q2)) if {"q1", "q2"} <= set(two.columns) and pd.notna(home.q1) else None
    answer = (f"The {teams.at[winner.team, 'full_name']} beat the {teams.at[loser.team, 'full_name']} {int(winner.points)}-{int(loser.points)}"
              f"{' after ' + ('overtime' if len(periods) == 5 else f'{len(periods) - 4} overtimes') if len(periods) > 4 else ''} on {_day(home.game_date)}"
              f" ({scope().label}), at the {play_facts.possessive(teams.at[home.team, 'nickname'])} home.")
    if periods:
        answer += f" By quarter: {teams.at[away.team, 'abbreviation']} {line(away)}, {teams.at[home.team, 'abbreviation']} {line(home)}"
        answer += f" (halftime {teams.at[away.team, 'abbreviation']} {half[0]}-{half[1]} {teams.at[home.team, 'abbreviation']})." if half else "."
    box = data.box_scores(db)
    box = box[box.game_id == home.game_id]
    leaders = []
    for side in (away, home):
        own = box[box.team == side.team].sort_values(["points", "minutes"], ascending=False).head(3)
        leaders.append(f"{teams.at[side.team, 'nickname']}: " + ", ".join(f"{folk.at[r.player_id, 'full_name'] if r.player_id in folk.index else '?'} {int(r.points)} points, {int(r.reb)} rebounds, {int(r.ast)} assists" for r in own.itertuples()))
    answer += " Leaders: " + "; ".join(leaders) + "."
    flow = plays.games(scope().season) if plays.available(scope().season) else None
    if flow is not None:
        f = flow[(flow.game_id == home.game_id)].set_index("team")
        if len(f) == 2:
            answer += (f" Largest leads: {teams.at[away.team, 'abbreviation']} {int(f.at[away.team, 'largest_lead'])}, {teams.at[home.team, 'abbreviation']} {int(f.at[home.team, 'largest_lead'])};"
                       f" {int(f.at[home.team, 'lead_changes'])} lead changes and {int(f.at[home.team, 'times_tied'])} ties.")
        rows = plays.plays(scope().season)
        decided = rows[(rows.game_id == home.game_id) & rows.for_good & (rows.period == rows.last_period) & (rows.seconds <= plays.WINNER_SECONDS) & (rows.event == "fg")]
        for r in decided.itertuples():
            answer += f" Game-winner: {r.name}, {r.seconds:.1f} seconds left ({int(r.own_after)}-{int(r.opp_after)})."
    rows = box.sort_values("points", ascending=False).head(10)
    table = {"columns": ["Player", "Team", "MIN", "PTS", "REB", "AST", "FG", "3PT", "+/-"],
             "rows": [[folk.at[r.player_id, "full_name"] if r.player_id in folk.index else "?", teams.at[r.team, "abbreviation"], int(r.minutes), int(r.points), int(r.reb), int(r.ast), f"{int(r.fgm)}-{int(r.fga)}", f"{int(r.tpm)}-{int(r.tpa)}", f"{int(r.plus_minus):+d}"] for r in rows.itertuples()]}
    plan = describe_plan(q, "One game: score by quarter, leaders, and the flow from the play-by-play")
    return Fact(f"{teams.at[away.team, 'full_name']} at {teams.at[home.team, 'full_name']}, {_day(home.game_date)}", answer, "", f"game:{home.game_id}", [int(r.player_id) for r in rows.head(6).itertuples()], [int(away.team), int(home.team)], table, plan)


def one_game_line(db, q: Query, p: dict) -> str | None:
    """A player's line in the one game a slice holds: "On 25 December 2024, at home against the ... (won 118-104), X had ..."."""
    box = slice_games(data.box_scores(db), q, "player_id")
    own = box[box.player_id == p["player_id"]]
    if len(own) != 1:
        return None
    r = own.iloc[0]
    games = data.team_games(db)
    g = games[(games.game_id == r.game_id) & (games.team == r.team)]
    score = f" ({'won' if r.won else 'lost'} {int(g.iloc[0].points)}-{int(g.iloc[0].a_points)})" if len(g) else ""
    teams = data.team_list(db)
    return (f"On {_day(r.game_date)}, {'at home against' if r.home else 'at'} the {teams.at[r.opp, 'full_name']}{score}, {p['full_name']} had {int(r.points)} points, {int(r.reb)} rebounds and "
            f"{int(r.ast)} assists in {r.minutes:.0f} minutes, {int(r.fgm)} of {int(r.fga)} from the field, {int(r.tpm)} of {int(r.tpa)} from three and {int(r.ftm)} of {int(r.fta)} free throws,"
            f" with {int(r.stl)} steals, {int(r.blk)} blocks, {int(r.tov)} turnovers and a plus/minus of {int(r.plus_minus):+d}.")


LOG = r"game ?logs?|game[- ]by[- ]game|each game|every game|each of (?:his|her|the) (?:last )?\w* ?games|(?:list|show)(?: me)? (?:his |her )?(?:last \w+ )?games|box scores"


def game_log(db, q: Query) -> Fact | None:
    """"LeBron's game log", "Curry's last 5 games, game by game": one line per game, newest first."""
    if len(q.players) != 1 or not has(LOG, q.low):
        return None
    p = q.players[0]
    rows = slice_games(data.box_scores(db), q, "player_id")
    rows = rows[rows.player_id == p["player_id"]]
    if not (q.sliced or q.last):
        rows = rows.tail(10)
    rows = rows.iloc[::-1]
    plan = describe_plan(q, "Game log, newest first")
    if not len(rows):
        return Fact(f"{p['full_name']}: game log", f"{p['full_name']} played no games{where_words(q)} in {scope().label}.", "", plan=plan)
    teams = data.team_list(db)
    shown = rows.head(15)
    lines = [f"{_day(r.game_date)} {'vs' if r.home else 'at'} {teams.at[r.opp, 'abbreviation']} ({'W' if r.won else 'L'}): {int(r.points)} points, {int(r.reb)} rebounds, {int(r.ast)} assists"
             for r in shown.itertuples()]
    table = {"columns": ["Date", "Opponent", "Result", "MIN", "PTS", "REB", "AST", "FG", "3PT", "+/-"],
             "rows": [[f"{r.game_date:%Y-%m-%d}", f"{'vs' if r.home else 'at'} {teams.at[r.opp, 'abbreviation']}", f"{'W' if r.won else 'L'} {int(r.margin):+d}", int(r.minutes), int(r.points), int(r.reb), int(r.ast),
                       f"{int(r.fgm)}-{int(r.fga)}", f"{int(r.tpm)}-{int(r.tpa)}", f"{int(r.plus_minus):+d}"] for r in shown.itertuples()]}
    answer = f"{p['full_name']}{where_words(q) or ', last ' + str(len(rows)) + ' games'} in {scope().label}, newest first: " + "; ".join(lines) + (f"; and {len(rows) - len(shown)} more" if len(rows) > len(shown) else "") + "."
    return Fact(f"{p['full_name']}: game log", answer, f"Averages over these games: {rows.points.mean():.1f} points, {rows.reb.mean():.1f} rebounds, {rows.ast.mean():.1f} assists.",
                f"player:{p['player_id']}", [p["player_id"]], table=table, plan=plan)


# ------------------------------------------------------------------ parts of the game, through the calculation behind StatQuery

CLUTCH = r"clutch(?! games?| wins?| record)|crunch[- ]time|close and late|(?:when|with) the game (?:is |was )?on the line|late in close games"
LAST_TWO = r"(?:last|final|closing) (?:two|2) minutes"


def parts(db, q: Query) -> Fact | None:
    from app.services import query_executor
    from app.services.query_executor import QueryError
    from app.services.stat_query import StatQuery
    low = q.low
    quarter = tf.quarter(q)
    part = "clutch" if has(CLUTCH, low) else "last_2_minutes" if has(LAST_TWO, low) and has(r"close|clutch|tight", low) else None
    team_words = bool(has(r"teams?|franchises?", low)) or (bool(q.teams) and not q.players)
    if part is None and q.overtime and (q.metrics or has(r"scor\w*|points", low)) and not has(r"games?|record|how many times|longest|went to|go(?:es|ing)? to", low):
        part = "overtime"
    one_day = bool(q.dates) and len(q.dates) <= 2 and quarter is not None and not team_words
    if one_day:
        part = {("q1",): "q1", ("q2",): "q2", ("q3",): "q3", ("q4",): "q4", ("q1", "q2"): "first_half", ("q3", "q4"): "second_half"}[tuple(quarter[0])]
    if part is None:
        return None
    entity = "team" if team_words else "player"
    if entity == "team":
        metric_list = tf.team_metrics(q)
        metric = next((m for m in metric_list if m.key not in ("wins", "losses", "close")), None)
        key = metric.key if metric else "margin"  # "the best team in the clutch": by the score in that part
        down = descending(q, metric) if metric else not has(LEAST, low)
        total = bool(metric and metric.total is not None and wants_total(q, metric))
    else:
        metric = q.metrics[0] if q.metrics else PLAYER_BY_KEY["points"]
        key, down = metric.key, descending(q, metric)
        total = wants_total(q, metric) or (has(r"\bmost\b", low) and not has(r"per game|averag\w*|a game", low) and metric.total is not None)
    named_players = [p["full_name"] for p in q.players]
    named_teams = [t["full_name"] for t in q.teams] if entity == "team" else []
    on_teams = [t["full_name"] for t in (q.roster or (q.teams if entity == "player" else []))]
    if one_day:
        s = StatQuery(restated=q.text, entity="player", topic="single_game", players=named_players, on_teams=on_teams, dates=[d.strftime("%Y-%m-%d") for d in q.dates],
                      part=part, measure={"stat": key}, operation="rank", order="highest" if down else "lowest", limit=10)
    else:
        operation = "value" if (named_players or named_teams) else "rank"
        superlative = has(rf"\bwho\b|which (?:player|team)|{MOST}|{LEAST}", low)
        s = StatQuery(restated=q.text, entity=entity, topic="season", players=named_players, teams=named_teams, on_teams=on_teams,
                      opponents=[t["full_name"] for t in q.opponents], part=part, measure={"stat": key, "basis": "total" if total else "per_game"},
                      operation=operation, order="highest" if down else "lowest", limit=1 if superlative and operation == "rank" else 5)
    try:
        return query_executor.run(db, s)
    except QueryError as error:
        return Fact(f"{key.replace('_', ' ')} {s.part}", str(error), "", plan=describe_plan(q, f"Part of the game: {s.part}"))
