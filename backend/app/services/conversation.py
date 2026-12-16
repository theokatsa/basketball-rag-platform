"""What the chat remembers between messages (live site, 2026-12-01).

Every answer leaves a short memo of what it was about (memo): the players and teams the question named, the ones the
answer named in order (the leader first, then the rows of its table), the one game it was about, the season and kind
of games, the statistic, and the stretch of games ("in December", "at home"). The memos are kept with the turn in
chat_messages, so a conversation keeps them across messages, page reloads and devices.

The next question is read against the memos of the last turns (resolve), before anything else reads it:
    "how many assists did he have?"         he = the one player the last question named, else the answer's leader
    "how did they do at home?"              they = the team the last question named, else the answer's first team
    "who scored the most in that game?"     that game = the last game an answer was about, written out with its day
    "and the second one?" / "the runner-up" the second row of the last answer's table
    "and in the playoffs?" / "and last season?" / "what about 2023-24?"   the last question again, in other games
    "and assists?" after a ranking          the same ranking for another statistic, over the same games
    a follow-up that names no season        stays in the season and kind of games of the turn it follows
and questions about the conversation itself are answered from the memos ("what did I ask before?", "what did you say
about LeBron?", "repeat the last answer"). The rewritten question is shown as the question understood, so a wrong
guess can be seen. Without memos (a new chat, the evaluations, test mode) nothing changes. The language-model reader
gets the earlier questions and the last answer as before (reader-6); this is for the word-matching reader.
"""

from __future__ import annotations

import re

from app.core.scope import CURRENT_SEASON, KINDS, Scope, use_scope
from app.services import league_data as data
from app.services.text_utils import normalize_name

KEEP_TURNS = 8  # memos read back for the next question
# A question across seasons (rag_service._ACROSS_WORDS): a follow-up naming only a kind of games keeps every season
ACROSS = re.compile(r"over the (?:years|seasons)|through the years|over time|year[- ]over[- ]year|year by year|season by season|\b(?:each|every) season\b"
                    r"|all (?:three|the|of the) seasons|across (?:the )?seasons|(?:last|past|previous) (?:two|three|\d) seasons|\bsince 20\d\d\b", re.I)
MONTH_WORDS = re.compile(r"(?:january|february|march|april|may|june|july|august|september|october|november|december)\b", re.I)
SLICE_LEAD = re.compile(r"^\s*(?:and|but|ok(?:ay)?|so|also|then|now)?[,\s]*(?:(?:what|how) about|how 'bout|what of|same (?:for|with)|and for)?\s*", re.I)
SLICE = re.compile(r"\s*(against|vs\.?|versus|at home|on the road|away|in wins|in losses|when|without|with"
                   rf"|in {MONTH_WORDS.pattern}|in (?:the|his|their|its) (?:last|first) \d+ games)", re.I)
LEAD = re.compile(r"^\s*(?:and|but|ok(?:ay)?|so|also|then|now)?[,\s]*(?:(?:what|how) about|how 'bout|what of|same (?:for|with)|and for|and in|and on|and at|and)\s+", re.I)
WHY = re.compile(r"^\s*(?:and|but|so|ok(?:ay)?|then)?[,\s]*(?:why|how come|what makes|explain why)\b", re.I)
HE = re.compile(r"\b(?:he|him|himself|she|her|this player|that player|the same player)\b", re.I)
HIS = re.compile(r"\b(?:his|her)\b", re.I)
THEY = re.compile(r"\b(?:they|them|this team|that team|the same team)\b", re.I)
THEIR = re.compile(r"\b(?:their|theirs)\b", re.I)
GAME = re.compile(r"\b(?:that|this|the same) (?:game|match|matchup|contest|night)\b|\bin it\b(?=\s*\??$)", re.I)
ORDINALS = {"first": 0, "top": 0, "second": 1, "third": 2, "fourth": 3, "fifth": 4, "sixth": 5, "seventh": 6, "eighth": 7, "last": -1}
ORDINAL = re.compile(r"\b(?:the )?(first|top|second|third|fourth|fifth|sixth|seventh|eighth|last) (?:one|player|team|guy|name|on the list|place)\b|\bnumber (one|two|three|four|five|[1-8])\b"
                     r"|\b(?:the )?runner[- ]up\b|\bsecond place\b", re.I)
NUMBERS = {"one": 0, "two": 1, "three": 2, "four": 3, "five": 4}
TIME_ONLY = re.compile(r"^(?:(?:in|during|for|from|over|of|the)\s+)*(?P<when>(?:20\d\d[-/]\d\d|20\d\d)(?: (?:regular )?season)?|(?:20\d\d )?(?:playoffs|play-?in|postseason|regular season|finals|conference finals|(?:first|second) round|conference semifinals)"
                       r"|last season|this season|the season before|a season ago|(?:the )?20\d\d (?:playoffs|play-?in|finals))(?:\s+(?:too|as well|instead))?\s*\??$", re.I)
SEASON_WORDS = re.compile(r"\s*\b(?:in|during|for|of)?\s*(?:the\s+)?(?:\b20\d\d[-/]\d\d\b|\b20\d\d\b)(?:\s+(?:regular season|playoffs|play-?in|postseason|season|finals|conference finals))?|"
                          r"\s*\b(?:in|during)\s+the\s+(?:playoffs|play-?in|postseason|regular season|finals|conference finals|first round|second round|conference semifinals)\b|\s*\b(?:last|this) season\b", re.I)
ABOUT_CHAT = re.compile(r"what (?:did|have) (?:i|we) (?:ask|asked|talk|talked|discuss|discussed)|(?:my|the) (?:last|previous|first|earlier) questions?|questions? (?:i|we) (?:asked|had)|"
                        r"what have we (?:talked|discussed|covered)|summar(?:y|i[sz]e) (?:of )?(?:our|this|the) (?:chat|conversation)|(?:repeat|say again) (?:that|the last answer|your last answer)|"
                        r"what did you (?:say|answer|tell me) (?:about|for|on) (?P<about>.+?)\??$|what was (?:your|the) (?:last|previous) answer", re.I)
def _day(d: str) -> str:
    year, month, day = (int(x) for x in d.split("-"))
    return f"{day} {['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'][month - 1]} {year}"


# ------------------------------------------------------------------ the memo of one turn

def memo(db, question: str, result: dict) -> dict:
    """What a turn was about, in names (they hold across seasons), for the questions after it."""
    season = (result.get("season") or {}).get("season") or CURRENT_SEASON
    kind = (result.get("season") or {}).get("kind") or "regular"
    out = {"question": question, "understood": result.get("understood") or question, "answer": (result.get("answer") or "")[:400], "provider": result.get("provider", ""),
           "season": season, "kind": kind, "players": [], "teams": [], "named_players": [], "named_teams": [], "rows": [], "game": None, "where": [], "stat": ""}
    # A list of who could take over someone's role (team_facts.replacement_answer): "why is Murray the one?" is about that.
    plan = [s for s in result.get("plan") or [] if isinstance(s, str)]
    out["replacing"] = next((s.removeprefix("Leaving: ") for s in plan if s.startswith("Leaving: ")), "")
    out["next_to"] = next((s.removeprefix("Next to: ") for s in plan if s.startswith("Next to: ")), "")
    out["candidate"] = next((s.removeprefix("Candidate: ") for s in plan if s.startswith("Candidate: ")), "")  # after "why Murray?"
    if result.get("provider") in ("declined", "clarify"):
        return out
    try:
        with use_scope(Scope(season, kind)):
            _fill(db, out, result)
    except Exception:  # noqa: BLE001 - a memo is a convenience; the answer stands without it
        db.rollback()
    return out


def _fill(db, out: dict, result: dict) -> None:
    from app.services.question_reader import parse
    folk, teams = data.people(db), data.team_list(db)
    q = parse(out["understood"], db)
    out["named_players"] = [p["full_name"] for p in q.players]
    out["named_teams"] = [t["full_name"] for t in q.teams + q.roster]
    out["where"] = list(q.scope)
    out["stat"] = q.metrics[0].label.lower() if q.metrics else ""
    out["counted"] = _counted(out["understood"], q)
    out["day"] = q.dates[0].strftime("%Y-%m-%d") if len(q.dates) == 1 else None  # "on Christmas 2024": a follow-up about "his team" is about that night
    players = [folk.at[i, "full_name"] for i in result.get("player_ids") or [] if i in folk.index]
    named_teams = [teams.at[i, "full_name"] for i in result.get("team_ids") or [] if i in teams.index]
    table = result.get("table") or {}
    columns = table.get("columns") or []
    for column in ("Player", "Name", "Team", "Duo"):
        if column in columns:
            k = columns.index(column)
            out["rows"] = [str(row[k]) for row in table.get("rows", [])[:10]]
            break
    known = set(folk["full_name"])
    out["players"] = list(dict.fromkeys([*out["named_players"], *players, *[r for r in out["rows"] if r in known]]))[:10]
    out["teams"] = list(dict.fromkeys([*out["named_teams"], *named_teams, *[r for r in out["rows"] if r in set(teams["full_name"])]]))[:6]
    out["game"] = _game(db, result, q, teams)


COUNTED = re.compile(r"game[- ]?winn(?:er|ing shot)s?|buzzer[- ]?beaters?|go[- ]ahead (?:shots|baskets)|game[- ]tying shots|and[- ]ones|technical fouls|technicals|flagrant fouls|ejections"
                     r"|double[- ]doubles|triple[- ]doubles|\d+[- ]point games|dunks|threes|three[- ]pointers|corner threes|blocks|steals|assists|rebounds|turnovers|points", re.I)


def _counted(understood: str, q) -> str:
    """What the question counted, in its own words ("game-winners", "40-point games"), for "how many did he have?"."""
    m = COUNTED.search(understood)
    return m.group().lower() if m else ""


PART_WORDS = {"q1": "the first quarter", "q2": "the second quarter", "q3": "the third quarter", "q4": "the fourth quarter",
              "first_half": "the first half", "second_half": "the second half", "overtime": "overtime"}
IN_PART = re.compile(r"^(.*) \((first|second|third|fourth) quarter\)$")


def _game(db, result: dict, q, teams) -> dict | None:
    """The game an answer was about, for "that game", "those points", "in that quarter": the one game it named, or the game
    of its first row (a ranking's leader: "the most points by a team in one quarter" is the Heat's first quarter against the
    Hornets). teams: the lead team first; part: the quarter or half the answer was about, if any."""
    games = data.team_games(db)
    entity = str(result.get("entity") or "")
    part = PART_WORDS.get(((result.get("query") or {}).get("part")) or "")
    lead = None  # the team of the first row, when the table names one
    found = games[games.game_id == entity.split(":", 1)[1]] if entity.startswith("game:") else games.iloc[0:0]
    table = result.get("table") or {}
    columns, rows = table.get("columns") or [], table.get("rows") or []
    if found.empty and "Date" in columns and rows:  # the first row: the answer's lead game
        row = dict(zip(columns, rows[0]))
        day = str(row["Date"])[:10]
        on_day = games[games.game_date.dt.strftime("%Y-%m-%d") == day]
        if "Team" in row:
            name = str(row["Team"])
            if m := IN_PART.match(name):
                name, part = m[1], f"the {m[2]} quarter"
            ids = teams.index[teams["full_name"] == name]
            found = on_day[on_day.team.isin(ids)]
            lead = int(ids[0]) if len(ids) else None
        elif "Player" in row:
            folk = data.people(db)
            ids = folk.index[folk["full_name"] == str(row["Player"])]
            box = data.box_scores(db)
            played = box[box.player_id.isin(ids) & (box.game_date.dt.strftime("%Y-%m-%d") == day)]
            found = on_day[on_day.game_id.isin(played.game_id) & on_day.team.isin(played.team)]
            lead = int(played.iloc[0].team) if len(played) else None
    if found.empty and len(q.dates) == 1:
        found = games[games.game_date.dt.normalize() == q.dates[0]]
        named = [t["nba_team_id"] for t in q.teams + q.roster + q.opponents]
        found = found[found.team.isin(named)] if named else found.iloc[0:0]
    if found.empty or found.game_id.nunique() != 1:
        return None
    g = found[found.team == lead].iloc[0] if lead is not None and (found.team == lead).any() else found.iloc[0]
    if part is None and len(q.dates) == 1:
        from app.services.team_facts import quarter
        if said := quarter(q):
            part = f"the {said[1]}"
    return {"id": str(g.game_id), "date": g.game_date.strftime("%Y-%m-%d"), "teams": [teams.at[int(g.team), "full_name"], teams.at[int(g.opp), "full_name"]], "part": part}


# ------------------------------------------------------------------ reading the next question

def _named(db, text: str) -> tuple[list[str], list[str]]:
    from app.services.query_planner import find_players, find_teams
    teams, rest = find_teams(text, data.team_list(db).to_dict("records"))
    people = find_players(rest, data.people(db)[["player_id", "full_name", "points"]].to_dict("records"))
    return [p["full_name"] for p in people], [t["full_name"] for t in teams]


def _possessive(name: str) -> str:
    return f"{name}'" if name.endswith("s") else f"{name}'s"


NAMES_A_YEAR = re.compile(r"\b20\d\d\b|\b(?:last|this|previous|current) season\b|a season ago|\b(?:january|february|march|april|may|june|october|november|december)\s+\d|christmas|yesterday|today", re.I)
NAMES_A_KIND = re.compile(r"playoffs?|play-?in|postseason|regular season|finals|\bround\b", re.I)
KIND_WORDS = {"playoffs": "playoffs", "playin": "play-in", "regular": "regular season"}


def _with_season(text: str, m: dict) -> str:
    """The follow-up stays in the season of the turn it follows unless it names one, and in its kind of games unless it
    names one: "how many did he hit in the playoffs?" after a question about 2024-25 is about the 2024-25 playoffs."""
    names_year, names_kind = bool(NAMES_A_YEAR.search(text)), bool(NAMES_A_KIND.search(text))
    if names_year:
        return text
    if m["season"] != CURRENT_SEASON:
        words = f" in {m['season']}" if names_kind or m["kind"] == "regular" else f" in the {m['season']} {KIND_WORDS[m['kind']]}"
    elif not names_kind and m["kind"] != "regular":
        words = f" in the {m['season']} {KIND_WORDS[m['kind']]}"
    else:
        return text
    stripped = text.rstrip(" ?.!")
    return f"{stripped}{words}{text[len(stripped):] or '?'}"


SHOW = re.compile(r"^\s*(?:ok(?:ay)?,?\s*)?(?:show|list|give|tell)(?: me)?(?: all)?(?: of)? (?:them|those|these|the list|those plays|the plays|which ones|all of them)\s*\??\s*$"
                  r"|^\s*(?:which|what) (?:ones|were they)\s*\??\s*$", re.I)


def _team_of(db, name: str, m: dict) -> str | None:
    """The team a player played for in the season of a memo (the last team, for a traded one)."""
    try:
        with use_scope(Scope(m["season"], m["kind"])):
            folk, teams = data.people(db), data.team_list(db)
            row = folk[folk["full_name"] == name]
            tid = row.iloc[0]["team"] if len(row) else None
            return teams.at[int(tid), "full_name"] if tid is not None and tid == tid and int(tid) in teams.index else None
    except Exception:  # noqa: BLE001 - "his team" stays as it is
        db.rollback()
        return None


THOSE = re.compile(r"\b(?:those|these|that|this|the same)\s+(?:\d+\s+)?(?:points?|rebounds?|boards|assists?|threes?|3s|three[- ]pointers?|shots?|baskets?|buckets?|steals?|blocks?"
                   r"|turnovers?|minutes|quarter|half|period|performance|stretch|run|comeback)\b", re.I)
GAME_ONLY = {"that game", "this game", "the same game", "that match", "that matchup", "that contest", "that night", "in it"}
OTHER_SIDE = re.compile(r"\b(?:the )?other (?:team|side)\b|\btheir opponents?\b|\bthe opponents?\b|\bthe opposition\b", re.I)
WANTS_PLAYERS = re.compile(r"\bwho\b|\bwhich players?\b|\bplayers?\b|\bscorers?\b|\bleading\b|\btop\b|\bled\b", re.I)
QUARTER = re.compile(r"\b(first|1st|second|2nd|third|3rd|fourth|4th) quarter\b|\b(first|second) half\b|\bovertime\b", re.I)
ORDINAL_WORD = {"1st": "first", "2nd": "second", "3rd": "third", "4th": "fourth"}


def _nicknames_in(db, text: str, game: dict) -> list[str]:
    """The game's teams named by nickname in any case: in a follow-up about that game, "the heat" is the Miami Heat."""
    teams = data.team_list(db)
    out = []
    for name in game["teams"]:
        row = teams[teams["full_name"] == name]
        if len(row) and re.search(rf"\b{re.escape(str(row.iloc[0]['nickname']))}\b", text, re.I):
            out.append(name)
    return out


def _team_on_day(db, player: str, day: str, at: dict) -> str | None:
    """The team a player played for on that day (in the season of the turn that remembered the game)."""
    try:
        with use_scope(Scope(at["season"], at["kind"])):
            folk, box, teams = data.people(db), data.box_scores(db), data.team_list(db)
            ids = folk.index[folk["full_name"] == player]
            rows = box[box.player_id.isin(ids) & (box.game_date.dt.strftime("%Y-%m-%d") == day)]
            return teams.at[int(rows.iloc[0].team), "full_name"] if len(rows) else None
    except Exception:  # noqa: BLE001 - the game is written out without it
        db.rollback()
        return None


def _into_game(db, text: str, m: re.Match, at: dict, players: list[str], teams: list[str]) -> str:
    """The follow-up written out for the remembered game (at: the turn that remembered it), in words the readers know.
    Players asked for ("who scored those points for the Heat?"): "Which Miami Heat players scored in the first quarter against
    the Charlotte Hornets on 7 November 2025?" (read back exactly, rag_service._offered), or "Who had the most assists for ...".
    A player named ("how many points did he score in that game?"): the reference becomes the quarter, his opponent and the day.
    "That game" and "that quarter" without a team are about both teams; "those points" are the answer's team's."""
    from app.services.metrics import PLAYER_METRICS, find_metrics
    game = at["game"]
    a, b = game["teams"]  # the answer's lead team first
    day = _day(game["date"])
    named = [t for t in dict.fromkeys([*teams, *_nicknames_in(db, text, game)]) if t in (a, b)]
    for full in named:  # "the heat" written as the team's full name, for every reader after this
        nickname = str(data.team_list(db).set_index("full_name").at[full, "nickname"])
        text = re.sub(rf"\b(?:the )?{re.escape(nickname)}\b", f"the {full}", text, flags=re.I) if full not in text else text
    m = GAME.search(text) or THOSE.search(text) or m
    game_only = m.group().lower() in GAME_ONLY
    both = (game_only or bool(re.match(r"(?:that|this|the same) (?:quarter|half|period)\b", m.group(), re.I))) and not named and not OTHER_SIDE.search(text)
    team = b if OTHER_SIDE.search(text) else named[0] if len(named) == 1 else a
    if players and (own := _team_on_day(db, players[0], game["date"], at)) in (a, b):
        team = own
    opp = b if team == a else a
    part = None if game_only else game.get("part")
    if q := QUARTER.search(text):  # the question's own quarter wins
        word = (q[1] or q[2] or "").lower()
        part = "overtime" if q.group().lower() == "overtime" else f"the {ORDINAL_WORD.get(word, word)} {'quarter' if q[1] else 'half'}"
    against = f"against the {opp} on {day}"
    rest = (text[:m.start()] + text[m.end():]).strip()
    metric = next(iter(find_metrics(rest, PLAYER_METRICS)), None)
    points = metric is None or metric.key == "points"
    before = re.sub(r"\b(?:in|from|during|of|for)\s+$", "", text[:m.start()]).rstrip()
    if players:  # the reference becomes where and when
        return f"{before} {('in ' + part + ' ') if part else ''}{against}{text[m.end():]}"
    if WANTS_PLAYERS.search(text) and not both:
        if points and part:
            return f"Which {team} players scored in {part} {against}" + {"playoffs": " in the playoffs", "playin": " in the play-in"}.get(at.get("kind", "regular"), "") + "?"
        if points:
            return f"Who scored the most points for the {team} {against}?"
        return f"Who had the most {metric.unit or metric.label.lower()} for the {team}{(' in ' + part) if part else ''} {against}?"
    if len(named) == 1:  # "how many points did the Heat score in that quarter?"
        return f"{before} {('in ' + part + ' ') if part else ''}{against}{text[m.end():]}"
    return f"{before} {('in ' + part + ' ') if part else ''}in the game between the {a} and the {b} on {day}{text[m.end():]}"


def _subject_player(memory: list[dict]) -> str | None:
    """The player "he" points at: the most recent turn about players, by the one player it named, else by its answer's
    leader ("who scored the most?" ... "how old is he?"); turns about a team are passed over."""
    for m in reversed(memory):
        if len(m["named_players"]) == 1:
            return m["named_players"][0]
        if m["players"] and not m["named_teams"]:
            return m["players"][0]
    return None


def _subject_team(memory: list[dict]) -> str | None:
    for m in reversed(memory):
        if len(m["named_teams"]) == 1:
            return m["named_teams"][0]
        if m["teams"] and not m["named_players"]:
            return m["teams"][0]
    return None


def resolve(db, question: str, memory: list[dict] | None) -> tuple[str, list[str]]:
    """The question rewritten so it stands on its own, and what was filled in (for the thinking steps)."""
    if not memory:
        return question, []
    last = memory[-1]
    notes: list[str] = []
    text = question.strip()
    players, teams = _named(db, text)
    follow_up = bool(LEAD.search(text) or HE.search(text) or HIS.search(text) or THEY.search(text) or THEIR.search(text) or GAME.search(text) or ORDINAL.search(text))

    # "and in the playoffs?", "what about last season?": the last question again, in other games
    rest = LEAD.sub("", text)
    if TIME_ONLY.match(rest.strip()) and not players and not teams:
        from app.services import season_compare
        if season_compare.wanted(last["understood"]):  # after seasons side by side: keep them, change the games or add a season
            when = TIME_ONLY.match(rest.strip())["when"]
            before = last["understood"].rstrip(" ?.!")
            if NAMES_A_KIND.search(when) and not NAMES_A_YEAR.search(when):
                before = re.sub(r"\s*\b(?:in |during )?(?:the )?(?:regular season|playoffs|play-?in|postseason)\b", "", before, flags=re.I).rstrip()
                text = f"{before} in the {re.sub(r'^(?:the )?', '', when, flags=re.I)}?"
                notes.append(f"The seasons compared before, in the {re.sub(r'^(?:the )?', '', when, flags=re.I)}")
            else:
                text = f"{before} or {when}?"
                notes.append(f"The seasons compared before, and {when}")
            return text, notes
        before = SEASON_WORDS.sub("", last["understood"]).strip().rstrip(" ?.")
        when = TIME_ONLY.match(rest.strip())["when"]
        names_kind, names_year = bool(NAMES_A_KIND.search(when)), bool(NAMES_A_YEAR.search(when))
        if names_kind and not names_year and ACROSS.search(last["understood"]):  # "over the years", then "and in the playoffs?": every season's playoffs
            when = re.sub(r'^(?:the )?', 'the ', when, flags=re.I)
        elif names_kind and not names_year:  # "and in the regular season?" after the 2024-25 playoffs: the 2024-25 regular season
            when = f"the {last['season']} {re.sub(r'^(?:the )?(?:20\d\d )?', '', when, flags=re.I)}"
        elif names_year and not names_kind and last["kind"] != "regular":  # "and in 2024?" after the playoffs: those playoffs
            when = f"the {when} {KIND_WORDS[last['kind']]}"
        elif re.match(r"(?:20\d\d )?(?:playoffs|play-?in|postseason|regular season|finals|conference|first round|second round)", when, re.I):
            when = f"the {when}"
        text = f"{before} in {when}?"
        notes.append(f"The question before, for {when}")
        return text, notes

    # "and against the Celtics?", "what about at home?", "and at home?": the last question again, for those games.
    # LEAD takes "and at" / "and in" as one opener, so the games are read after the opener's first word only.
    games_rest = SLICE_LEAD.sub("", text)
    if (m := SLICE.match(games_rest)) and LEAD.search(text) and not players and last["understood"]:
        rest = games_rest
        before = last["understood"].rstrip(" ?.!")
        if m[1].lower() in ("against", "vs", "vs.", "versus"):  # another opponent replaces the one before
            before = re.sub(r"\s*\b(?:against|vs\.?|versus)\s+(?:the\s+)?(?:[A-Z0-9][\w.'-]*\s?){1,4}", " ", before).rstrip()
        elif m[1].lower() in ("at home", "on the road", "away"):  # "and on the road?" after "at home"
            before = re.sub(r"\s*\b(?:at home|on the road|away(?: from home)?)\b", "", before).rstrip()
        elif m[1].lower() in ("in wins", "in losses"):
            before = re.sub(r"\s*\bin (?:wins|losses)\b", "", before).rstrip()
        elif m[1].lower().startswith("in ") and MONTH_WORDS.search(m[1]):  # "and in March?" after "in December"
            before = re.sub(rf"\s*\bin {MONTH_WORDS.pattern}", "", before, flags=re.I).rstrip()
        elif re.match(r"in (?:the|his|their|its) (?:last|first)", m[1], re.I):
            before = re.sub(r"\s*\bin (?:the|his|their|its) (?:last|first) \d+ games\b", "", before, flags=re.I).rstrip()
        text = f"{before} {rest.strip().rstrip('?')}?"
        notes.append("The question before, for these games")
        players, teams = _named(db, text)

    # "the second one", "number 3", "the runner-up": a row of the last list
    if m := ORDINAL.search(text):
        if m[1]:
            k = ORDINALS[m[1].lower()]
        elif m[2]:
            k = NUMBERS.get(m[2].lower(), None) if not m[2].isdigit() else int(m[2]) - 1
        else:
            k = 1
        listed = next((x["rows"] for x in reversed(memory) if len(x.get("rows") or []) > max(k or 0, 1)), None) if k is not None else None
        if listed and -len(listed) <= k < len(listed):
            name = listed[k]
            text = text[:m.start()] + name + text[m.end():]
            notes.append(f"“{m.group()}” is {name}, from the last list")
            players, teams = _named(db, text)

    # "why is Murray the ideal replacement?", "why him?", "why not the second one?" after a list of who could take over a
    # player's role: why that candidate, for the player who leaves (team_facts.replacement_why)
    # Only a question about the choice: "why did Murray score 40?" after the list is a question of its own.
    about_pick = WHY.match(text) and (HE.search(text) or len(text.split()) <= 4 or re.search(
        r"\bwhy not\b|\b(?:replac\w*|pick\w*|choice|chose|chosen|options?|candidates?|ideal|best|top|first|right one|number one|better|ahead|instead|rather|over|fit\w*|match\w*)\b", text, re.I))
    if about_pick and (gone := last.get("replacing")) and not teams:
        listed = [r for r in last.get("rows") or [] if r != gone]
        plain = normalize_name(text)
        pick = next((r for r in listed if any(len(w) > 2 and re.search(rf"(?<!\w){re.escape(w)}(?!\w)", plain) for w in normalize_name(r).split())), None)
        pick = pick or next((p for p in players if p != gone), None)
        if not pick and not players:  # "why him?", "why the first one?": the one just explained, else the first of the list
            pick = last.get("candidate") or (listed[0] if listed else None)
        if pick:
            text = f"Why is {pick} a good replacement for {gone}" + (f" next to {last['next_to']}" if last.get("next_to") else "") + "?"
            notes.append(f"Why {pick}, among the players who could replace {gone}")
            return text, notes

    # "show me them", "list them": the plays or games the last answer counted
    if SHOW.match(text) and last.get("counted"):
        text = f"List the {last['counted']}{(' ' + ' '.join(last['where'])) if last['where'] else ''}?"
        notes.append(f"The {last['counted']} of the last answer")

    # he, his: a player ("his team": the team he played for in that season); first, so "that game" below knows who
    if not players and (HE.search(text) or HIS.search(text)):
        name = _subject_player(memory)
        if name and (m := re.search(r"\b(?:his|her) team\b", text, re.I)) and (team := _team_of(db, name, last)):
            text = text[:m.start()] + f"the {team}" + text[m.end():]
            notes.append(f"“his team” is the {team}")
            teams = [team]
        if name and (HE.search(text) or HIS.search(text)):
            text = HE.sub(name, HIS.sub(_possessive(name), text))
            notes.append(f"“he” is {name}")
            players = [name]
    # they, their: a team (or the players of the last question)
    if not teams and (THEY.search(text) or THEIR.search(text)):
        name = _subject_team(memory)
        if name:
            text = THEIR.sub(_possessive(f"the {name}"), text)
            text = THEY.sub(f"the {name}", text, count=1)
            notes.append(f"“they” are the {name}")
            teams = [name]
        elif len(last["named_players"]) >= 2:
            names = " and ".join(last["named_players"])
            text = THEY.sub(names, THEIR.sub(_possessive(names), text), count=1)
            notes.append(f"“they” are {names}")

    # "that game", "those points", "in that quarter": the game (and the quarter) the last answers were about, written out
    if (m := GAME.search(text) or THOSE.search(text)) and not re.search(r"\b20\d\d-\d\d-\d\d\b|\bon \d{1,2} [A-Z][a-z]+ 20\d\d\b", text):
        at = next((x for x in reversed(memory) if x.get("game")), None)
        if at:
            said = m.group()
            text = _into_game(db, text, m, at, players, teams)
            a, b = at["game"]["teams"]
            notes.append(f"“{said}” is the {a} and {b} game of {_day(at['game']['date'])}" + (f", {at['game']['part']}" if at["game"].get("part") and said.lower() not in GAME_ONLY else ""))
            players, teams = _named(db, text)

    # "and the Hornets?" after a question about the Heat in that game: the same question about the other side
    game = next((x["game"] for x in reversed(memory) if x.get("game")), None)
    rest = LEAD.sub("", text).strip(" ?.!")
    if LEAD.search(question) and game and not players and len(rest.split()) <= 4 and not (GAME.search(question) or THOSE.search(question)):
        sides = [t for t in dict.fromkeys([*teams, *_nicknames_in(db, rest, game)]) if t in game["teams"]]
        a, b = game["teams"]
        before = last["understood"]
        if len(sides) == 1 and a in before and b in before:
            swapped = before.replace(a, "\0").replace(b, a).replace("\0", b)
            if swapped != before:
                notes.append(f"The question before, for the {sides[0]}")
                return _with_season(swapped, last) if not NAMES_A_YEAR.search(swapped) else swapped, notes

    # "and Jalen Brunson?", "what about the Knicks?": the question before about someone else, written out here so that its
    # season and kind of games are read with it
    if LEAD.search(question) and (players or teams) and len(LEAD.sub("", text).split()) <= 5 and not (GAME.search(question) or THOSE.search(question)):
        from app.services.question_reader import standalone
        renamed = standalone(text, last["understood"], db)
        if renamed != text:
            text = renamed
            notes.append("The question before, about someone else")

    # "how many did he hit?", "who has the most?": what is counted comes from the question before
    from app.services import play_facts
    from app.services.metrics import PLAYER_METRICS, find_metrics
    if follow_up and last.get("counted") and re.search(r"\bhow many\b|\bthe most\b|\bany\b", text, re.I) and not play_facts.topics(text.lower()) and not find_metrics(text, PLAYER_METRICS):
        text = re.sub(r"\b(how many|the most|any)\b", lambda m: f"{m[1]} {last['counted']}", text, count=1, flags=re.I)
        notes.append(f"Counting {last['counted']}, as before")

    # a play or a part of one game, with no game named: the game the last answers were about
    game = next((x["game"] for x in reversed(memory) if x.get("game")), None)
    if game and not teams and not re.search(r"\b20\d\d\b|\bon\s+\d", text) and (
            {"last_shot", "winner", "buzzer", "first", "go_ahead", "tying", "largest_lead", "lead_changes", "run"} & set(play_facts.topics(text.lower()))
            or re.search(r"\b(?:halftime|half[- ]time|at the half|by quarters?|quarter[- ]by[- ]quarter|final score|box ?score|who won)\b", text, re.I)):
        a, b = game["teams"]
        text = f"{text.rstrip(' ?.!')} in the game between the {a} and the {b} on {_day(game['date'])}?"
        notes.append(f"About the {a} and {b} game of {_day(game['date'])}")
        teams = [a, b]

    # "and assists?" after a ranking: the same ranking for another statistic, over the same games
    rest = LEAD.sub("", text).strip(" ?.")
    if LEAD.search(text) and not players and not teams and rest and len(rest.split()) <= 4 and last["stat"] and not last["named_players"] and not last["named_teams"]:
        if find_metrics(rest, PLAYER_METRICS) and re.search(r"\b(?:most|best|top|lead\w*|highest|who)\b", last["understood"], re.I):
            text = f"Who had the most {rest}{(' ' + ' '.join(last['where'])) if last['where'] else ''}?"
            notes.append(f"The same ranking as before, for {rest}")

    # one night: "How did his team do?" after "Who scored the most on Christmas 2024?" is about that night
    if follow_up and last.get("day") and not NAMES_A_YEAR.search(text) and not GAME.search(question) and not re.search(r"\bon\s+\d", text) \
            and re.search(r"\b(?:points|rebounds|assists|steals|blocks|threes|scored?|scoring|shoot\w*|do|did|play\w*|perform\w*|fare\w*|team)\b", text, re.I):
        stripped = text.rstrip(" ?.!")
        text = f"{stripped} on {_day(last['day'])}{text[len(stripped):] or '?'}"
        notes.append(f"On {_day(last['day'])}, the day of the last answer")

    # "who scored the most in the Finals?" right after the 2024 Finals: the Finals talked about, not this season's
    about_those = last["kind"] != "regular" and bool(NAMES_A_KIND.search(text)) and not NAMES_A_YEAR.search(text)
    if follow_up or notes or about_those:
        with_season = _with_season(text, last)
        if with_season != text:
            notes.append(f"Still about the {last['season']} {KINDS[last['kind']].lower()}")
            text = with_season
    return text, notes


# ------------------------------------------------------------------ questions about the conversation

def about_chat(question: str, memory: list[dict] | None) -> str | None:
    """An answer from the memos when the question is about the conversation itself, else None."""
    m = ABOUT_CHAT.search(question.strip())
    if not m:
        return None
    if not memory:
        return "This is the start of the conversation: nothing has been asked yet."
    if m.groupdict().get("about"):
        about = m["about"].strip().lower()
        said = [x for x in memory if about in (x["understood"] + " " + x["answer"]).lower() or any(about in n.lower() for n in x["players"] + x["teams"])]
        if not said:
            return f"Nothing in this conversation was about {m['about'].strip()}."
        return " ".join(f"You asked “{x['question']}”, and the answer was: {x['answer']}" for x in said[-3:])
    if re.search(r"repeat|say again|last answer|previous answer", question, re.I):
        return f"The last answer, to “{memory[-1]['question']}”, was: {memory[-1]['answer']}"
    if re.search(r"\bfirst\b", question, re.I):
        return f"Your first question here was “{memory[0]['question']}”."
    if re.search(r"\blast\b|previous", question, re.I) and not re.search(r"questions", question, re.I):
        return f"Your last question was “{memory[-1]['question']}”."
    listed = "; ".join(f"{k}. {x['question']}" for k, x in enumerate(memory, 1))
    return f"So far you asked {len(memory)} {'question' if len(memory) == 1 else 'questions'} (the last {KEEP_TURNS} are kept for follow-ups): {listed}."
