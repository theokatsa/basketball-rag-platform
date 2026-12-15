"""A player's (or a team's) seasons side by side: "Was Tatum better this season or last season?" (2026-12-15).

season_span.py answers one statistic across seasons ("Brunson's points in each season", "did Jokic's assists go
up?"). This answers the whole season against another, which the structured query has no field for:

  "Compare Luka Doncic this season vs last season"
  "Shai Gilgeous-Alexander 2024-25 vs 2025-26"
  "Was Anthony Edwards better in the 2024-25 playoffs or the 2023-24 playoffs?"
  "Compare Brunson's regular season and playoffs in 2024-25"
  "Compare Tatum's 2023-24 season with Brown's 2024-25 season"      (one player per season, in order)
  "Were the Knicks better this season or last?"

Each side is a season and a kind of games (regular season, playoffs, play-in), counted inside its own scope from
the same box scores the season pages use, so every number matches them. "Better" is a judgement; the answer says
what it is judged on: Game Score per game (one number for a whole box score line) for players, with Game Score per
36 minutes when the minutes changed, and wins and the average margin for teams.

Live site only (several seasons); an evaluation pins one season and never gets here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pandas as pd

from app.core.scope import KINDS, Scope, chat_seasons, scope, use_scope
from app.services import league_data as data
from app.services.question_reader import Fact

_KIND_WORDS = r"regular[- ]season|playoffs?|post-?season|play-?in"
_KIND_AFTER = re.compile(rf"^\W{{0,3}}(?:(?:'s|s')\s+)?(?:{_KIND_WORDS})", re.I)
_KIND_BEFORE = re.compile(rf"(?:{_KIND_WORDS})\W*(?:of|in|during|for)?\s*(?:the\s+)?$", re.I)
_MENTIONS = [  # (pattern, how far back from the current season; None: the season is in the match)
    (re.compile(r"\b(20\d\d)\s*[-/–]\s*(\d\d)\b"), None),
    (re.compile(r"\b(?:this|current|the current) (?:season|year)\b|\bthis (?=(?:regular season|post-?season|playoffs?|play-?in)\b)", re.I), 0),
    (re.compile(r"\b(?:last|previous|prior) (?:season|year)\b|\ba (?:season|year) ago\b|\blast (?=(?:regular season|post-?season|playoffs?|play-?in)\b)"
                r"|(?<=\bor )last\b(?! \w*\s*(?:game|night|week|month))|(?<=\bvs )last\b|(?<=\bvs\. )last\b|(?<=\bversus )last\b|(?<=\bthan )last\b", re.I), 1),
    (re.compile(r"\btwo (?:seasons|years) ago\b|\b(?:the )?(?:season|year) before last\b", re.I), 2),
    (re.compile(r"(?:(?<=\bin )|(?<=\bof )|(?<=\bduring )|(?<=\bthe )|(?<=\bhis )|(?<=\bher )|(?<=\btheir ))(20\d\d)\b(?!\s*[-/–]\s*\d)"
                r"|\b(20\d\d)(?=\s+(?:regular season|playoffs?|post-?season|play-?in|finals|season)\b)(?<!\d[-/–]\d\d)", re.I), "year"),
]
_COMPARE = re.compile(r"\bcompar\w*|\bvs\.?(?!\w)|\bversus\b|\bbetter\b|\bworse\b|\bdifferen\w*|\bthan\b|\bor\b|\bchang\w*|\bimprov\w*|\bdeclin\w*"
                      r"|\bfrom\b.+\bto\b|\bside by side\b|\bagainst\b|\bstack up\b|\bmatch up\b|\band\b", re.I)


@dataclass(frozen=True)
class Side:
    season: str
    kind: str

    def words(self) -> str:
        return self.season if self.kind == "regular" else f"{self.season} {KINDS[self.kind].lower()}"

    def phrase(self) -> str:
        """As it reads after "in": "2024-25", "the 2024-25 playoffs"."""
        return self.season if self.kind == "regular" else f"the {self.words()}"

    def order(self) -> tuple:
        return (self.season, ("regular", "playin", "playoffs").index(self.kind))

    def few(self, games: int) -> bool:
        """Few games for this kind: a regular season under 20, playoffs or play-in under 6."""
        return games < (20 if self.kind == "regular" else 6)


def _kind_near(text: str, start: int, end: int) -> tuple[str | None, bool]:
    """The kind of games named right after a season ("2024-25 playoffs"), else right before it ("the playoffs this
    season"); and whether it came before (then it may be said once for every season named)."""
    if m := _KIND_AFTER.search(text[end:end + 26]):
        return _kind_of(m.group()), False
    if m := _KIND_BEFORE.search(text[max(0, start - 22):start]):
        return _kind_of(m.group()), True
    return None, False


def _kind_of(word: str) -> str:
    word = word.lower()
    if "play-in" in word or "playin" in word or "play in" in word:
        return "playin"
    if "regular" in word:
        return "regular"
    return "playoffs"


def sides(english: str) -> list[Side]:
    """The seasons and kinds of games a question names, in the order it names them (repeats dropped)."""
    held = sorted(chat_seasons()[0])
    now = scope().season
    earlier = [s for s in held if s <= now]
    found: list[tuple[int, str, str | None, bool]] = []
    taken: list[tuple[int, int]] = []
    for pattern, back in _MENTIONS:
        for m in pattern.finditer(english):
            if any(a <= m.start() < b for a, b in taken):
                continue
            if back is None:
                season = f"{m.group(1)}-{m.group(2)}"
            elif back == "year":
                year = int(m.group(1) or m.group(2))
                season = f"{year - 1}-{str(year)[2:]}"
            else:
                season = earlier[-1 - back] if len(earlier) > back else f"{int(now[:4]) - back}-{str(int(now[:4]) - back + 1)[2:]}"
            taken.append(m.span())
            found.append((m.start(), season, *_kind_near(english, m.start(), m.end())))
    found.sort()
    kinds_named = {_kind_of(k.group()) for k in re.finditer(_KIND_WORDS, english, re.I)}
    if len({f[1] for f in found}) <= 1 and {"regular", "playoffs"} <= kinds_named | ({"regular"} if re.search(r"\bregular\b", english, re.I) else set()):
        # One season (or none: the current one), the regular season against the playoffs.
        season = found[0][1] if found else now
        return [Side(season, "regular"), Side(season, "playoffs")]
    # One kind of games, said once before the seasons ("in the playoffs this season or last"): it holds for all of them.
    alone = next(iter(kinds_named)) if len(kinds_named) == 1 and not any(k and not before for _, _, k, before in found) else None
    out: list[Side] = []
    for _, season, kind, before in found:
        kind = alone or kind
        side = Side(season, kind or alone or "regular")
        if side not in out:
            out.append(side)
    return out


def wanted(english: str) -> bool:
    """Two or more seasons (or kinds of games) named, with words that compare them."""
    if len(chat_seasons()[0]) < 2 or not _COMPARE.search(english):
        return False
    return len(sides(english)) >= 2


# ------------------------------------------------------------------ the numbers of one side

def _games(rows: pd.DataFrame, q) -> pd.DataFrame:
    """The games the question keeps, in each season alike: home or away, wins or losses, opponents, months, first or last N."""
    if q is None:
        return rows
    if q.home is not None:
        rows = rows[rows["home"] == q.home]
    if q.won is not None:
        rows = rows[rows["won"] == q.won]
    if q.opponents:
        rows = rows[rows["opp"].isin({int(t["nba_team_id"]) for t in q.opponents})]
    if q.months:
        rows = rows[pd.to_datetime(rows["game_date"]).dt.month.isin(q.months)]
    if q.first:
        rows = rows.sort_values("game_date").head(q.first)
    if q.last:
        rows = rows.sort_values("game_date").tail(q.last)
    return rows


def _held(side: Side) -> bool:
    seasons, postseason = chat_seasons()
    return side.season in seasons and (side.kind == "regular" or postseason)


def _player_line(db, player_id: int, side: Side, q=None) -> dict | None:
    try:
        with use_scope(Scope(side.season, side.kind)):
            box = data.box_scores(db)
            rows = _games(box[box["player_id"] == player_id], q)
            if not len(rows):
                return None
            people = data.people(db)
            person = people.loc[player_id] if player_id in people.index else None
    except Exception:  # noqa: BLE001 - that kind of games is not held for that season
        db.rollback()
        return None
    t = rows[data.SUMS].sum()
    gp = len(rows)
    shots = t["fga"] + 0.44 * t["fta"]
    minutes = t["minutes"] / gp
    return {
        "gp": gp, "min": minutes, "pts": t["points"] / gp, "reb": t["reb"] / gp, "ast": t["ast"] / gp, "stl": t["stl"] / gp, "blk": t["blk"] / gp,
        "tov": t["tov"] / gp,
        "fg": 100 * t["fgm"] / t["fga"] if t["fga"] else None, "three": 100 * t["tpm"] / t["tpa"] if t["tpa"] else None,
        "ft": 100 * t["ftm"] / t["fta"] if t["fta"] else None, "ts": 100 * t["points"] / (2 * shots) if shots else None,
        "gmsc": rows["game_score"].mean(), "gmsc36": 36 * rows["game_score"].sum() / t["minutes"] if t["minutes"] else None,
        "pm": rows["plus_minus"].mean(),
        # published for the whole season only: not shown for some of its games
        "net": None if person is None or (q is not None and q.scope) or pd.isna(person["net_rating"]) else float(person["net_rating"]),
        "usg": None if person is None or (q is not None and q.scope) or pd.isna(person["usg_pct"]) else float(person["usg_pct"]),
    }


def _team_line(db, team_id: int, side: Side, q=None) -> dict | None:
    try:
        with use_scope(Scope(side.season, side.kind)):
            games = data.team_games(db)
            rows = _games(games[games["team"] == team_id], q)
    except Exception:  # noqa: BLE001
        db.rollback()
        return None
    if not len(rows):
        return None
    t = rows[["fgm", "fga", "tpm", "tpa"]].sum()
    return {
        "gp": len(rows), "w": int(rows["won"].sum()), "l": int(len(rows) - rows["won"].sum()), "pct": 100 * rows["won"].mean(),
        "pts": rows["points"].mean(), "allowed": rows["a_points"].mean(), "margin": rows["margin"].mean(),
        "fg": 100 * t["fgm"] / t["fga"] if t["fga"] else None, "three": 100 * t["tpm"] / t["tpa"] if t["tpa"] else None,
        "reb": rows["reb"].mean(), "ast": rows["ast"].mean(), "tov": rows["tov"].mean(),
    }


def _f(v, digits: int = 1, suffix: str = "", signed: bool = False) -> str:
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return "–"
    return f"{'+' if signed and v > 0 else ''}{v:.{digits}f}{suffix}"


PLAYER_COLUMNS = [("Games", "gp", 0, "", False), ("MIN", "min", 1, "", False), ("PTS", "pts", 1, "", False), ("REB", "reb", 1, "", False),
                  ("AST", "ast", 1, "", False), ("STL", "stl", 1, "", False), ("BLK", "blk", 1, "", False), ("TOV", "tov", 1, "", False),
                  ("FG%", "fg", 1, "%", False), ("3P%", "three", 1, "%", False), ("FT%", "ft", 1, "%", False), ("TS%", "ts", 1, "%", False),
                  ("GmSc", "gmsc", 1, "", False), ("+/−", "pm", 1, "", True), ("Net rating", "net", 1, "", True), ("USG%", "usg", 1, "%", False)]
TEAM_COLUMNS = [("Games", "gp", 0, "", False), ("Won", "w", 0, "", False), ("Lost", "l", 0, "", False), ("Win %", "pct", 1, "%", False),
                ("PTS", "pts", 1, "", False), ("Allowed", "allowed", 1, "", False), ("Margin", "margin", 1, "", True), ("FG%", "fg", 1, "%", False),
                ("3P%", "three", 1, "%", False), ("REB", "reb", 1, "", False), ("AST", "ast", 1, "", False), ("TOV", "tov", 1, "", False)]
# A named statistic leads the answer: question words -> (column key, label)
NAMED = [(r"\bpoints?\b|scor\w*|\bppg\b", "pts", "points per game"), (r"rebound\w*|\bboards\b|\brpg\b", "reb", "rebounds per game"),
         (r"assists?|\bapg\b|playmak\w*", "ast", "assists per game"), (r"steals?", "stl", "steals per game"), (r"blocks?", "blk", "blocks per game"),
         (r"turnovers?", "tov", "turnovers per game"), (r"true shooting|\bts%?\b|efficien\w*", "ts", "true shooting"),
         (r"three[- ]point\w*|\bthrees?\b|\b3p%?\b|from three|from deep", "three", "three-point percentage"),
         (r"free throws?|\bft%?\b", "ft", "free-throw percentage"), (r"field goal|\bfg%?\b|shooting", "fg", "field-goal percentage"),
         (r"minutes", "min", "minutes per game"), (r"plus[- ]minus|\+/-", "pm", "plus/minus per game"), (r"net rating", "net", "net rating"),
         (r"usage", "usg", "usage rate"), (r"game score", "gmsc", "Game Score per game")]


def _named_stat(english: str) -> tuple[str, str] | None:
    for words, key, label in NAMED:
        if re.search(words, english, re.I):
            return key, label
    return None


# ------------------------------------------------------------------ the answer

def read(db, english: str):
    """A Fact comparing the seasons a question names, a reason to decline (str), or None when it is not such a question."""
    if not wanted(english):
        return None
    named = sides(english)
    seasons, postseason = chat_seasons()
    for side in named:
        if side.season not in seasons:
            return f"The database holds the {min(seasons)} to {max(seasons)} seasons, not {side.season}."
        if side.kind != "regular" and not postseason:
            return "The playoffs and the play-in are not held here."
    from app.services.history_service import everyone
    from app.services.query_planner import find_players
    from app.services.question_reader import parse
    q = parse(english, db)
    if q.dates or q.day or q.start is not None or q.end is not None or q.rest is not None or q.round or q.opp_ids is not None or q.keep is not None or q.with_players:
        return (f"Seasons side by side can be narrowed to home or away games, wins or losses, games against a team, a month, or the first "
                f"or last games of each season, not to {', '.join(q.scope) or 'these games'}: those are tied to one season.")
    people = find_players(english, everyone(db).to_dict("records"), limit=4)
    if people:
        def place(p):
            last = p["full_name"].split()[-1]
            m = re.search(re.escape(last), english, re.I)
            return m.start() if m else len(english)
        people = sorted(people, key=place)
        if len(people) == 1:
            return _players(db, english, [(people[0], side) for side in named], q)
        if len(people) == len(named):  # "Tatum's 2023-24 season with Brown's 2024-25 season": in order
            return _players(db, english, list(zip(people, named)), q)
        return None
    teams = q.teams
    if len(teams) == 1:
        return _teams(db, english, teams[0], named, q)
    return None


def _players(db, english: str, pairs: list[tuple[dict, Side]], q=None) -> Fact | str:
    pairs = sorted(pairs, key=lambda x: x[1].order())  # oldest first, so "→" reads forward in time
    where = " ".join(q.scope) if q is not None else ""  # "at home", "against the Los Angeles Lakers"
    lines, missing = [], []
    for person, side in pairs:
        line = _player_line(db, int(person["player_id"]), side, q)
        (lines if line else missing).append((person, side, line))
    one = len({p["player_id"] for p, _ in pairs}) == 1
    who = pairs[0][0]["full_name"]
    label = (lambda p, s: s.words()) if one else (lambda p, s: f"{p['full_name']}, {s.words()}")
    at = (lambda p, s: f"in {s.phrase()}") if one else (lambda p, s: f"for {p['full_name']} ({s.words()})")
    gone = "; ".join(f"{p['full_name']} played no games{' ' + where if where else ''} in {s.phrase()}" for p, s, _ in missing)
    if len(lines) < 2:
        if not lines:
            return f"{gone}." if gone else "Nothing to compare."
        p, s, line = lines[0]
        return f"Nothing to compare: {gone}. In {s.phrase()} {p['full_name']} averaged {_f(line['pts'])} points, {_f(line['reb'])} rebounds and {_f(line['ast'])} assists in {line['gp']} games."
    table = {"columns": ["Season" if one else "Player, season", *[c[0] for c in PLAYER_COLUMNS]],
             "rows": [[label(p, s), *[_f(line[k], d, suf, sig) if k != "gp" else line[k] for _, k, d, suf, sig in PLAYER_COLUMNS]] for p, s, line in lines]}
    parts = []
    stat = _named_stat(english)
    if stat and stat[0] != "gmsc":
        key, words = stat
        suffix = "%" if key in ("fg", "three", "ft", "ts", "usg") else ""
        values = [f"{_f(line[key], 1, suffix)} {at(p, s)}" for p, s, line in lines]
        lead = f"{who + ', ' if one else ''}{words}: {', '.join(values[:-1])} and {values[-1]}"
        if len(lines) == 2 and lines[0][2][key] is not None and lines[1][2][key] is not None:
            lead += f" ({_f(lines[1][2][key] - lines[0][2][key], 1, ' points' if suffix else '', True)} from the first to the second)"
        parts.append(lead + ".")
    # Every side, oldest first: "25.6 → 26.1 points, ..." (three seasons: "27.1 → 25.6 → 26.1").
    arrow = lambda key, suffix="": " → ".join(_f(line[key], 1, suffix) for _, _, line in lines)
    moves = [f"{arrow('pts')} points", f"{arrow('reb')} rebounds", f"{arrow('ast')} assists", f"true shooting {arrow('ts', '%')}"]
    games = [str(line["gp"]) for _, _, line in lines]
    listed = lambda xs: " against ".join(xs) if len(xs) == 2 else ", ".join(xs[:-1]) + " and " + xs[-1]
    if one:
        head = f"{who}{' ' + where if where else ''}, " + listed([s.words() for _, s, _ in lines])
    else:
        head = listed([f"{p['full_name']} ({s.words()})" for p, s, _ in lines]) + (f", {where}" if where else "")
    parts.append(f"{head}: {', '.join(moves)} per game, in {', '.join(games[:-1])} and {games[-1]} games.")
    best = max(lines, key=lambda x: x[2]["gmsc"])
    rest = [x for x in lines if x is not best]
    gap = best[2]["gmsc"] - max(x[2]["gmsc"] for x in rest)
    scores = ", ".join(f"{_f(line['gmsc'])} {at(p, s)}" for p, s, line in lines)
    if gap < 1.0:
        verdict = f"By Game Score per game (one number for the whole box-score line) it is about even: {scores}."
    elif one:
        verdict = f"By Game Score per game (one number for the whole box-score line), he was better in {best[1].phrase()}: {scores}."
    else:
        verdict = f"By Game Score per game (one number for the whole box-score line), {best[0]['full_name']} ({best[1].words()}) was better: {scores}."
    minutes = [line["min"] for _, _, line in lines]
    if max(minutes) - min(minutes) >= 4 and all(line["gmsc36"] is not None for _, _, line in lines):
        verdict += " Minutes changed (" + " and ".join(f"{_f(m)}" for m in minutes) + " a game), so per 36 minutes: " + \
                   ", ".join(f"{_f(line['gmsc36'])} {at(p, s)}" for p, s, line in lines) + "."
    small = [f"{line['gp']} {'game' if line['gp'] == 1 else 'games'} {at(p, s)}" for p, s, line in lines if s.few(line["gp"])]
    if small:
        verdict += f" Only {' and '.join(small)}, so {'that side says' if len(small) == 1 else 'those say'} less."
    parts.append(verdict)
    if gone:
        parts.append(f"Left out: {gone}.")
    sides_words = ", ".join(label(p, s) for p, s, _ in lines)
    title = (f"{who}: {sides_words}" if one else f"Seasons compared: {sides_words}") + (f", {where}" if where else "")
    plan = [f"Seasons compared: {' · '.join(dict.fromkeys(s.words() for _, s, _ in lines))}", f"Sides: {sides_words}", "Each side counted from that season's box scores (per game), as the season pages count it",
            "Better judged by Game Score per game (and per 36 minutes when minutes changed)", *([f"Only games {where}, in every season alike"] if where else [])]
    ids = list(dict.fromkeys(int(p["player_id"]) for p, _, _ in lines))
    return Fact(title, " ".join(parts), "", f"player:{ids[0]}" if len(ids) == 1 else "league", ids, [], table, plan)


def _teams(db, english: str, team: dict, named: list[Side], q=None) -> Fact | str:
    named = sorted(named, key=lambda x: x.order())
    where = " ".join(q.scope) if q is not None else ""
    lines, missing = [], []
    for side in named:
        line = _team_line(db, int(team["nba_team_id"]), side, q)
        (lines if line else missing).append((side, line))
    name = team["full_name"]
    gone = "; ".join(f"the {name} played no games in {s.phrase()}" for s, _ in missing)
    if len(lines) < 2:
        return f"Nothing to compare: {gone}." if gone else "Nothing to compare."
    table = {"columns": ["Season", *[c[0] for c in TEAM_COLUMNS]],
             "rows": [[s.words(), *[_f(line[k], d, suf, sig) if d or k not in ("gp", "w", "l") else line[k] for _, k, d, suf, sig in TEAM_COLUMNS]] for s, line in lines]}
    record = ", ".join(f"{line['w']}–{line['l']} in {s.phrase()} (margin {_f(line['margin'], 1, '', True)})" for s, line in lines)
    best = max(lines, key=lambda x: (x[1]["pct"], x[1]["margin"]))
    close = all(abs(best[1]["margin"] - line["margin"]) < 1.0 and abs(best[1]["pct"] - line["pct"]) < 4 for s, line in lines if s != best[0])
    verdict = (f"About even by wins and average margin." if close
               else f"Better in {best[0].phrase()}, judged by winning percentage and average margin per game.")
    parts = [f"The {name}{' ' + where if where else ''}: {record}.", verdict]
    stat = _named_stat(english)
    if stat and stat[0] in ("pts", "reb", "ast", "tov", "fg", "three"):
        key, words = stat
        parts.insert(1, f"{words.capitalize()}: " + ", ".join(f"{_f(line[key], 1, '%' if key in ('fg', 'three') else '')} in {s.phrase()}" for s, line in lines) + ".")
    if gone:
        parts.append(f"Left out: {gone}.")
    words = ", ".join(s.words() for s, _ in lines)
    return Fact(f"The {name}: {words}", " ".join(parts), "", "team", [], [int(team["nba_team_id"])], table,
                [f"Seasons compared: {' · '.join(s.words() for s, _ in lines)}", "Each side counted from that season's team box scores", "Better judged by winning percentage and average margin"])
