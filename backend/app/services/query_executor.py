"""Runs a StatQuery over the season tables: the calculation behind a question read by a language model,
or edited by a person on the Scout page.

Nothing in the query is trusted. Names are matched against the database, statistics against the metric
tables, and what cannot be calculated raises QueryError with the reason in plain words. Minimums follow
the NBA.com leaderboards (58 games; FG% 300 made, 3P% 82 made, FT% 125 made), scaled to a slice of the
season, unless the query states its own minimum of games, minutes or attempts.
"""

from __future__ import annotations

import difflib
import operator
import re

import numpy as np
import pandas as pd

from app.core.scope import scope
from app.services import game_parts
from app.services import league_data as data
from app.services.metrics import PLAYER_BY_KEY, TEAM_BY_KEY, Metric
from app.services.query_planner import PLAYER_ALIASES, base_name, find_players, find_teams
from app.services.question_reader import SEASON_MONTHS, Fact, Query, slice_games, sum_players, sum_teams
from app.services.stat_query import Measure, StatQuery

MONTHS = {1: "January", 2: "February", 3: "March", 4: "April", 10: "October", 11: "November", 12: "December"}
OPS = {">=": operator.ge, ">": operator.gt, "<=": operator.le, "<": operator.lt, "==": operator.eq}
OP_WORDS = {">=": "at least", ">": "more than", "<=": "at most", "<": "less than", "==": "exactly"}
STATED = {"games", "minutes", "fga", "fgm", "tpa", "tpm", "fta", "ftm"}  # a stated total on these replaces the default minimums
MADE = {"fg_pct": ("fgm", 300, "field goals made"), "three_pct": ("tpm", 82, "threes made"), "ft_pct": ("ftm", 125, "free throws made")}
NO_MINIMUM = {"height", "weight", "age", "experience", "games", "double_doubles", "triple_doubles", "overall_score", "offense_score", "defense_score"}
COUNTS = {"double_doubles", "triple_doubles"}  # their value is already a count, not an average
GAMES_MINIMUM, LISTED, NEXT = 58, 60, 4


class QueryError(ValueError):
    """The query cannot be run as it stands. The message says why, in words for the page.
    unknown_name: a player or team that is not in the season, a reason to decline rather than to try again."""

    def __init__(self, message: str, unknown_name: bool = False):
        super().__init__(message)
        self.unknown_name = unknown_name


# ------------------------------------------------------------------ names, statistics, words

def _same_person(asked: str, found: str) -> bool:
    """find_players forgives a lot ("Michael" alone finds a Michael); a name from a reader must match by surname."""
    asked = PLAYER_ALIASES.get(asked.strip().lower(), asked)
    a, f = base_name(asked).split(), base_name(found).split()
    if not a or not f:
        return False
    if len(a) == 1:
        return a[0] in f or bool(difflib.get_close_matches(a[0], f, n=1, cutoff=0.84))
    return a[-1] == f[-1] or difflib.SequenceMatcher(None, " ".join(a), " ".join(f)).ratio() >= 0.8


def _players(db, names: list[str], folk: pd.DataFrame | None = None, where: str | None = None) -> list[dict]:
    """folk: the players to look in (default: the scope's season); where: the words for it in an error."""
    folk = (data.people(db) if folk is None else folk)[["player_id", "full_name", "points"]].to_dict("records")
    found = []
    for name in names:
        match = find_players(name, folk, limit=1)
        if not match or not _same_person(name, match[0]["full_name"]):
            raise QueryError(f"No player called {name} played in {where or data.season_name(db)}.", unknown_name=True)
        found.append(match[0])
    return list({p["player_id"]: p for p in found}.values())


def _teams(db, names: list[str]) -> list[dict]:
    records = data.team_list(db).to_dict("records")
    found = []
    for name in names:
        match = find_teams(name, records)[0] or find_teams(name.title(), records)[0]
        if not match:
            raise QueryError(f"There is no NBA team called {name}.", unknown_name=True)
        found.append(match[0])
    return list({t["nba_team_id"]: t for t in found}.values())


def _metric(stat: str, entity: str) -> Metric:
    table = PLAYER_BY_KEY if entity == "player" else TEAM_BY_KEY
    if stat not in table:
        raise QueryError(f"“{stat.replace('_', ' ')}” is not kept for {entity}s.")
    return table[stat]


def _unit(metric: Metric, single: bool = False) -> str:
    unit = metric.unit or metric.label.lower()
    return unit[:-1] if single and unit.endswith("s") and not unit.endswith("ss") else unit


def _label(metric: Metric, extra: list[Metric], basis: str) -> str:
    names = " + ".join(_unit(p) for p in [metric, *extra])
    if metric.total is None or metric.key in COUNTS:
        return names if extra or metric.key in COUNTS else metric.label.lower()
    return {"per_game": f"{names} per game", "total": f"total {names}", "per_36": f"{names} per 36 minutes"}[basis]


def _condition_words(c, entity: str) -> str:
    metric = _metric(c.stat, entity)
    if metric.key in COUNTS and c.basis == "in_game" and c.op in (">=", ">") and c.value <= 1:
        return "a " + metric.label.lower()[:-1]  # "a triple-double"
    if c.basis == "in_game" and metric.key == "margin" and (c.op in ("<=", "<") and c.value < 0 or c.op in (">=", ">") and c.value > 0):
        return f"{'a loss' if c.value < 0 else 'a win'} by {abs(c.value):g} or more points"  # not "at most -20 point difference"
    if c.basis == "in_game" and metric.key == "margin" and (c.op in ("<=", "<") and c.value > 0 or c.op in (">=", ">") and c.value < 0):
        return f"a margin of {abs(c.value):g} points or fewer"
    if metric.key == "age" and c.basis != "in_game":  # not "less than 22 age in the season"
        return {"<": f"younger than {c.value:g}", "<=": f"aged {c.value:g} or younger", ">": f"older than {c.value:g}",
                ">=": f"aged {c.value:g} or older", "==": f"aged {c.value:g}"}[c.op]
    if c.basis == "in_game":
        return f"{OP_WORDS[c.op]} {metric.show(c.value) if metric.key == 'height' else f'{c.value:g}'} {_unit(metric)} in the game"
    value = metric.show(c.value) if metric.key in ("height", "weight") else f"{c.value:g}{metric.suffix}"
    label = metric.label.lower() if metric.total is None or c.basis not in ("per_game", "total") or metric.key in COUNTS else _label(metric, [], c.basis)
    return f"{OP_WORDS[c.op]} {value} {label}"


def conditions_words(conditions, entity: str) -> str:
    """The conditions in words; a band of margins reads as one ("a win by 1 to 5 points")."""
    margins = [c for c in conditions if c.stat == "margin" and c.basis == "in_game"]
    if len(margins) == 2:
        low, high = sorted(c.value for c in margins)
        if low > 0 or high < 0:
            band = f"a {'win' if low > 0 else 'loss'} by {abs(low if low > 0 else high):g} to {abs(high if low > 0 else low):g} points"
            return " and ".join([band, *(_condition_words(c, entity) for c in conditions if c not in margins)])
    return " and ".join(_condition_words(c, entity) for c in conditions)


def _clean(values) -> pd.Series:
    return pd.to_numeric(values, errors="coerce").replace([np.inf, -np.inf], np.nan)


def _values(frame: pd.DataFrame, metric: Metric, basis: str, entity: str) -> pd.Series:
    if basis == "total" and metric.total is not None:
        out = metric.total(frame)
    elif basis == "per_36" and metric.total is not None and entity == "player":
        out = metric.total(frame) * 36 / frame["minutes"]
    else:
        out = metric.value(frame)
    return _clean(pd.Series(out, index=frame.index))


class Calculated:
    """A measure over a frame, with the words and number format that go with it."""

    def __init__(self, frame: pd.DataFrame, m: Measure, entity: str, in_game: bool = False):
        self.metric = _metric(m.stat, entity)
        extra = [_metric(k, entity) for k in m.plus]
        self.ratio = m.divide_by is not None
        basis = "per_game" if in_game else m.basis
        if self.ratio:
            bottom = _metric(m.divide_by, entity)
            if any(p.total is None for p in [self.metric, *extra, bottom]):
                raise QueryError("A ratio is made from counting statistics, such as blocks and fouls.")
            top = sum(p.total(frame) for p in [self.metric, *extra])
            self.values = _clean(m.multiply * top / bottom.total(frame))
            share = "%" if m.multiply == 100 else ""
            self.label = f"{' + '.join(_unit(p) for p in [self.metric, *extra])} per {_unit(bottom, single=True)}" + (" (%)" if share else "")
            self.digits, self.suffix = (1, "%") if share else (2, "")
        elif entity == "team" and self.metric.key in ("wins", "losses") and basis == "per_game" and not extra:
            # wins per game is the win percentage (2026-12-17: it was shown as the count of wins)
            won = frame["won"] if self.metric.key == "wins" else frame["gp"] - frame["won"]
            self.values = _clean(100 * won / frame["gp"])
            self.label = "win percentage" if self.metric.key == "wins" else "loss percentage"
            self.digits, self.suffix = 1, "%"
        else:
            values = _values(frame, self.metric, basis, entity)
            for p in extra:
                values = values + _values(frame, p, basis, entity)
            self.values = values * m.multiply if m.multiply != 1 else values
            self.label = _label(self.metric, extra, basis) if not in_game else " + ".join(_unit(p) for p in [self.metric, *extra])
            whole = in_game and self.metric.total is not None or (basis == "total" and self.metric.total is not None) or self.metric.key in COUNTS
            self.digits, self.suffix = (0, "") if whole else (self.metric.digits, self.metric.suffix)
        self.uses = [(self.metric, basis), *[(p, basis) for p in extra]] + ([(self.metric, "rate")] if self.ratio else [])

    def show(self, value, at_least: int = 0) -> str:
        if value is None or pd.isna(value):
            return "no data"
        if self.metric.key == "height" and not self.ratio:
            return self.metric.show(value)
        return f"{value:{'+' if self.metric.signed and not self.ratio else ''}.{max(self.digits, at_least)}f}{self.suffix}"


# ------------------------------------------------------------------ the frames

def _slice(db, s: StatQuery) -> Query:
    q = Query(text="")
    q.opponents = _teams(db, s.opponents) if s.opponents else []
    if q.opponents and s.entity == "player" and s.on_teams:  # a team never plays itself: a follow-up kept the old opponent
        own = {t["nba_team_id"] for t in _teams(db, s.on_teams)}
        q.opponents = [t for t in q.opponents if t["nba_team_id"] not in own]
    q.home, q.won, q.last = s.home, s.won, s.last_games
    if s.months:
        q.months = {m for m in s.months if m in MONTHS}
        if not q.months:
            raise QueryError("The regular season runs from October to April.")
    words = {True: "at home", False: "on the road"}.get(s.home, ""), {True: "in wins", False: "in losses"}.get(s.won, "")
    q.scope = [w for w in words if w]
    if q.months:
        q.scope.append("in " + " and ".join(MONTHS[m] for m in sorted(q.months, key=SEASON_MONTHS.index)))
    if q.last:
        q.scope.append(f"in the last {q.last} games")
    if s.dates:
        try:
            q.dates = sorted({pd.Timestamp(d).normalize() for d in s.dates})
        except ValueError as error:
            raise QueryError(f"Not a day: {', '.join(s.dates)}.") from error
        q.scope.append("on " + " and ".join(f"{d.day} {d.strftime('%B %Y')}" for d in q.dates))
    if q.opponents:
        q.scope.append("against the " + " and ".join(t["full_name"] for t in q.opponents))
    if not scope().regular and s.restated and (rnd := _round_named(s.restated)):  # "the 2025 Finals": the Finals' games, not the whole playoffs
        q.round = rnd
        q.scope.append({1: "in the first round", 2: "in the second round", 3: "in the conference finals", 4: "in the Finals"}[rnd])
    if s.part != "game":  # the words go with the slice of games: "4.1 points per game in the fourth quarter"
        q.scope.append(game_parts.words(s.part))
    return q


def _round_named(text: str) -> int | None:
    """The playoff round a question names (game ids carry it: the eighth digit, 4 the Finals)."""
    low = text.lower()
    if re.search(r"conference finals?|(?:east|west)(?:ern)? (?:conference )?finals?", low):
        return 3
    if re.search(r"\bfinals?\b", low):
        return 4
    if re.search(r"conference semi-?finals?|second round", low):
        return 2
    if re.search(r"first round", low):
        return 1
    return None


def _whole_game(s: StatQuery) -> bool:
    return s.part == "game"


def _group(db, s: StatQuery, frame: pd.DataFrame, team_column: str) -> tuple[pd.DataFrame, list[str]]:
    words = []
    if s.entity == "player":
        on = _teams(db, s.on_teams or ([] if s.players else s.teams))
        if on:
            frame = frame[frame[team_column].isin([t["nba_team_id"] for t in on])]
            words.append("on the " + " and ".join(t["full_name"] for t in on))
        if s.positions:
            frame = frame[[any(p in str(pos) for p in s.positions) for pos in frame["position"]]]
            words.insert(0, " and ".join(p.lower() + "s" for p in s.positions))
        if s.rookies:
            frame = frame[frame["experience"] == 1]
            words.insert(0, "rookies")
    if s.conference:
        conference = frame[team_column].map(data.team_list(db)["conference"]) if team_column in frame else frame["conference"]
        frame = frame[conference == s.conference]
        words.append(f"in the {s.conference}ern Conference")
    return frame, words


def _season_frame(db, s: StatQuery, q: Query) -> pd.DataFrame:
    if not _whole_game(s):
        return game_parts.player_frame(db, s.part, q) if s.entity == "player" else game_parts.team_frame(db, s.part, q)
    return sum_players(db, q) if s.entity == "player" else sum_teams(db, q).assign(team=lambda f: f.index)


def _game_rows(db, s: StatQuery, q: Query) -> pd.DataFrame:
    if not _whole_game(s):
        if s.entity == "player" and q.dates:  # one game (or one day): counted from its play-by-play
            rows = game_parts.player_game_rows(db, s.part, q)
            people = data.people(db)[["full_name", "position", "experience", "age", "inches", "weight"]]
            return rows.join(people, on="player_id", how="inner").assign(gp=1)
        if s.entity == "player":
            raise QueryError(f"Players' numbers {game_parts.words(s.part)} are season totals: single games by quarter are not in the database, unless the question names the game's day.")
        rows = game_parts.team_game_rows(db, s.part, q)
        if s.part == "any_quarter" and s.topic == "single_game":  # say which quarter it was
            rows = rows.assign(full_name=rows["full_name"] + rows["period"].map(lambda p: f" ({['first', 'second', 'third', 'fourth'][int(p) - 1]} quarter)"))
        return rows.assign(gp=1)
    if s.entity == "player":
        rows = slice_games(data.box_scores(db), q, "player_id")
        people = data.people(db)[["full_name", "position", "experience", "age", "inches", "weight"]]
        rows = rows.join(people, on="player_id", how="inner")
    else:
        rows = slice_games(data.team_games(db), q, "team")
        rows = rows.join(data.team_list(db)[["full_name"]], on="team")
    return rows.assign(gp=1)


def _filter(frame: pd.DataFrame, s: StatQuery, conditions, entity: str) -> pd.DataFrame:
    for c in conditions:
        metric = _metric(c.stat, entity)
        values = _values(frame, metric, "per_game" if c.basis == "in_game" else c.basis, entity)
        frame = frame[OPS[c.op](values, c.value).fillna(False)]
    return frame


def _minimums(frame: pd.DataFrame, s: StatQuery, uses: list[tuple[Metric, str]], part: float, made_part: float | None = None) -> tuple[pd.DataFrame, list[str]]:
    """NBA.com leaderboard minimums for rates and averages, unless the query states a minimum itself.
    made_part: the share of a season's made shots that the minimum of made shots is scaled to (a part of the game)."""
    if s.entity != "player" or any(c.stat in STATED and c.basis != "per_game" for c in s.conditions):
        return frame, []
    uses = uses + [(_metric(c.stat, "player"), c.basis) for c in s.conditions if c.basis != "in_game"]
    notes, games = [], False
    for metric, basis in uses:
        if metric.key in MADE:
            column, least, words = MADE[metric.key]
            least = round(least * part) if made_part is None else max(1, round(least * made_part))
            frame = frame[frame[column] >= least]
            notes.append(f"at least {least} {words}")
        elif metric.key in NO_MINIMUM or (basis == "total" and metric.total is not None):
            continue
        else:
            games = True
    if games:
        frame = frame[frame["gp"] >= max(1, round(GAMES_MINIMUM * part))]
        notes.insert(0, f"at least {max(1, round(GAMES_MINIMUM * part))} games")
    return frame, list(dict.fromkeys(notes))


# ------------------------------------------------------------------ answers

def _who(entity: str, group: list[str]) -> str:
    """"guards on the Lakers", "rookies", "players in the Western Conference"."""
    if entity == "team":
        return " ".join(["teams", *group])
    if group and (group[0] == "rookies" or group[0].endswith(("guards", "forwards", "centers"))):
        return " ".join(group)
    return " ".join(["players", *group])


def _name(frame: pd.DataFrame, key) -> str:
    return str(frame.loc[key, "full_name"])


def _ordered(values: pd.Series, frame: pd.DataFrame, highest: bool) -> pd.Series:
    minutes = frame["minutes"].reindex(values.index) if "minutes" in frame else pd.Series(0, index=values.index)
    order = pd.DataFrame({"v": values, "m": minutes}).dropna(subset=["v"]).sort_values(["v", "m"], ascending=[not highest, False])
    return order["v"]


def _describe(s: StatQuery, q: Query, group: list[str], measure: str | None, notes: list[str], subjects: list[str]) -> list[str]:
    steps = [("Players" if s.entity == "player" else "Teams") + (": " + ", ".join(subjects) if subjects else "")]
    if group:
        steps.append("Group: " + ", ".join(group))
    if q.scope:
        steps.append("Games: " + ", ".join(q.scope))
    for c in s.conditions:
        steps.append("Condition: " + _condition_words(c, s.entity))
    if measure:
        steps.append("Measure: " + measure)
    steps.append({
        "rank": f"{'Highest' if s.order == 'highest' else 'Lowest'} first, top {s.limit}", "value": "The value for each one named",
        "compare": "Side by side", "count": "Counted", "average": "Averaged over everyone who qualifies", "sum": "Added up over everyone who qualifies",
        "list": "Everyone who qualifies",
    }[s.operation])
    if notes:
        steps.append("Minimum (NBA.com leaderboards): " + ", ".join(notes))
    return steps


def run(db, s: StatQuery) -> Fact:
    if not s.answerable:
        raise QueryError(f"This question is outside the {scope().season} {'regular-season' if scope().regular else scope().label.split(' ', 1)[1]} statistics.")
    if s.topic in ("other", "opinion"):
        raise QueryError("This kind of question is answered by the rule reader.")
    if s.dates and s.topic == "season":  # the games of one day: each one's line in the game is its number
        s = s.model_copy(update={"topic": "single_game"})
    s = counted_games(s)
    q = _slice(db, s)
    return with_part_note(_season(db, s, q) if s.topic == "season" else _games(db, s, q), s)


def _closeness(frame: pd.DataFrame, conditions, entity: str, basis_of) -> tuple[pd.Series, list[tuple]]:
    """How near each row came to every condition: the share of the mark reached, the worst condition counting
    (1 is met). Conditions on attributes (age, height) are kept as they are, not approached."""
    near, used = pd.Series(1.0, index=frame.index), []
    for c in conditions:
        metric = _metric(c.stat, entity)
        values = _values(frame, metric, basis_of(c), entity)
        if metric.key in ATTRIBUTES or c.op == "==" or not c.value:
            near = near.where(OPS[c.op](values, c.value).fillna(False), np.nan)
            continue
        share = values / c.value if c.op in (">=", ">") else c.value / values
        near = np.minimum(near, share.clip(upper=1.0))
        used.append((c, metric, values))
    return near.dropna(), used


def _closest_games(rows: pd.DataFrame, conditions, entity: str, teams) -> str:
    """"Nobody scored 70 in a loss" then the games that came closest (2026-12-17, a hand-scored answer)."""
    if not len(rows) or not conditions:
        return ""
    near, used = _closeness(rows, conditions, entity, lambda c: "per_game")
    if not len(near) or not used:
        return ""
    best = near.sort_values(ascending=False).head(3)

    def game(i) -> str:
        r = rows.loc[i]
        date = pd.Timestamp(r["game_date"])
        line = " and ".join(f"{v.loc[i]:.0f} {_unit(m)}" for _, m, v in used)
        return f"{r['full_name']} with {line} against the {teams.get(r['opp'], 'opponent')} on {date.day} {date.strftime('%B %Y')}"
    return " Closest: " + "; ".join(game(i) for i in best.index) + "."


def _closest_season(frame: pd.DataFrame, conditions, entity: str) -> str:
    """"No player shot 90/50/40" then the qualified players who came closest."""
    if not len(frame):
        return ""
    near, used = _closeness(frame, conditions, entity, lambda c: c.basis)
    if not len(near) or not used:
        return ""
    best = near.sort_values(ascending=False).head(3)
    short = lambda i: [f"{m.label.lower()} {m.show(v.loc[i]) if m.key in ('height', 'weight') else f'{v.loc[i]:.{m.digits}f}{m.suffix}'}" for c, m, v in used]  # noqa: E731
    return " Closest: " + "; ".join(f"{_name(frame, i)} ({', '.join(short(i))})" for i in best.index) + "."


LINE = [("points", "points"), ("reb", "rebounds"), ("ast", "assists"), ("stl", "steals"), ("blk", "blocks"), ("tov", "turnovers"), ("minutes", "minutes")]


def _against_line(db, s: StatQuery, frame: pd.DataFrame, ids: list[int], names: list[str]) -> str:
    """A player's games against a team: his whole line there and his season's, and how far apart they are
    (2026-12-17, a hand-scored answer asked for more than points and for a verdict the numbers back)."""
    season = _season_frame(db, s.model_copy(update={"opponents": [], "home": None, "won": None, "months": []}), Query(text=""))
    out = []
    for i, n in zip(ids, names):
        if i not in frame.index or i not in season.index or not frame.loc[i, "gp"]:
            continue
        there, whole = frame.loc[i], season.loc[i]
        per = lambda r, k: r[k] / r["gp"]  # noqa: E731
        pct = lambda r, made, tried: (100 * r[made] / r[tried]) if r[tried] else float("nan")  # noqa: E731
        line = lambda r: ", ".join(f"{per(r, k):.1f} {w}" for k, w in LINE) + f"; {pct(r, 'fgm', 'fga'):.1f}% from the field, {pct(r, 'tpm', 'tpa'):.1f}% from three"  # noqa: E731
        gap = per(there, "points") - per(whole, "points")
        shooting = pct(there, "fgm", "fga") - pct(whole, "fgm", "fga")
        verdict = ("well above his season scoring" if gap >= 4 else "above his season scoring" if gap >= 1.5 else
                   "well below his season scoring" if gap <= -4 else "below his season scoring" if gap <= -1.5 else "close to his season scoring")
        games = int(there["gp"])
        out.append(f" In {games} {'game' if games == 1 else 'games'} {' '.join(_slice(db, s).scope) or 'against them'}, {n} averaged {line(there)}."
                   f" His season: {line(whole)}. That is {abs(gap):.1f} points {'more' if gap >= 0 else 'fewer'} a game than his season average ({verdict}),"
                   f" shooting {abs(shooting):.1f} percentage points {'better' if shooting >= 0 else 'worse'} from the field.")
    if s.season is None:  # no season named: the head-to-head of every season held, then all of them together
        out.append(_against_seasons(db, s, ids, names))
    return "".join(out)


HOME_AWAY = re.compile(r"\bhome\b.{0,30}\b(?:away|road)\b|\b(?:away|road)\b.{0,30}\bhome\b", re.I)


def home_away(db, s: StatQuery) -> Fact | None:
    """"How does Gilgeous-Alexander play at home versus away?": the model compared nothing and gave his points per game
    (a diagnostic question, 2026-12-17). His whole line at home and on the road; a team's record and points."""
    if s.home is not None or not (s.players or s.teams) or not _whole_game(s) or s.topic not in ("season", "game_count"):
        return None
    entity = "player" if s.players else "team"
    s = s.model_copy(update={"entity": entity, "topic": "season", "won": None})
    found = _subjects(db, s)
    key = "player_id" if entity == "player" else "nba_team_id"
    sides = {}
    for home in (True, False):
        side = s.model_copy(update={"home": home})
        q = _slice(db, side)
        sides[home] = (_season_frame(db, side, q), " ".join(q.scope))
    pct = lambda r, made, tried: (100 * r[made] / r[tried]) if r[tried] else float("nan")  # noqa: E731
    out, rows = [], []
    for p in found:
        i, n = p[key], p["full_name"]
        lines = {}
        for home, (frame, words) in sides.items():
            if i not in frame.index or not frame.loc[i, "gp"]:
                continue
            r, gp = frame.loc[i], int(frame.loc[i, "gp"])
            if entity == "player":
                lines[home] = (f"{words}, {gp} games: " + ", ".join(f"{r[k] / gp:.1f} {w}" for k, w in LINE)
                               + f"; {pct(r, 'fgm', 'fga'):.1f}% from the field, {pct(r, 'tpm', 'tpa'):.1f}% from three", r["points"] / gp)
            else:
                lines[home] = (f"{words}: {int(r['won'])}-{gp - int(r['won'])}, {r['points'] / gp:.1f} points scored and {r['a_points'] / gp:.1f} allowed a game", r["points"] / gp)
        if len(lines) < 2:
            continue
        gap = lines[True][1] - lines[False][1]
        verdict = "about the same" if abs(gap) < 1.5 else f"{abs(gap):.1f} points a game more {'at home' if gap > 0 else 'on the road'}"
        out.append(f"{n} {lines[True][0]}. {lines[False][0][0].upper()}{lines[False][0][1:]}. Scoring: {verdict}.")
        rows += [[n, "Home", f"{lines[True][1]:.1f}"], [n, "Road", f"{lines[False][1]:.1f}"]]
    if not out:
        return None
    table = {"columns": ["Player" if entity == "player" else "Team", "Games", "Points per game"], "rows": rows}
    ids = [p[key] for p in found]
    return Fact(f"{' and '.join(p['full_name'] for p in found)}: at home and on the road", " ".join(out), "", f"{entity}:{ids[0]}" if len(ids) == 1 else "league",
                ids if entity == "player" else [], ids if entity == "team" else [], table,
                [f"{'Players' if entity == 'player' else 'Teams'}: " + ", ".join(p["full_name"] for p in found), "Games: at home, then on the road, side by side"])


NEAREST = re.compile(r"\bwho(?:'s| is)?\b.{0,20}\b(?:match(?:es|ing)?|equals?|mirrors?)\b|\b(?:closest|nearest|similar|same|comparable|close)\b.{0,40}?\b(?:to|as|with)\b", re.I)


def nearest_value(db, s: StatQuery, limit: int = 8) -> Fact | None:
    """"Who matches Booker's FGA?": the players whose value of one statistic is closest to one player's (a demo
    question, 2026-12-17; the model read it as an opinion, or as "exactly 0" or "exactly 18 shots", and found no one).
    Everyone who qualifies for the leaderboard of that statistic, ordered by the distance from his value."""
    if s.measure is None or len(s.players) != 1:
        return None
    pid = _players(db, s.players)[0]["player_id"]
    base = s.model_copy(update={"entity": "player", "topic": "season", "operation": "list", "players": [], "conditions": []})
    everyone, frame_all, measure, _ = season_values(db, base, minimums=False)
    if pid not in everyone.index or pd.isna(everyone.get(pid)):
        return None
    target = float(everyone[pid])
    values, frame, _, notes = season_values(db, base)
    gap = (values.drop(pid, errors="ignore").dropna() - target).abs().sort_values(kind="stable")[:limit]
    if gap.empty:
        return None
    who = _name(frame_all, pid)
    clubs = data.team_list(db)["full_name"]
    team = lambda k: str(clubs.get(frame_all.loc[k, "team"], "")) if "team" in frame_all else ""  # noqa: E731

    def diff(k) -> str:  # from the numbers as shown, so 26.0 against 26.1 is never "the same"
        digits = max(measure.digits, 1)
        d = round(float(values[k]), digits) - round(target, digits)
        if round(d, digits) == 0:
            return "the same"
        word = ("higher" if d > 0 else "lower") if measure.suffix == "%" or measure.metric.signed else ("more" if d > 0 else "fewer")
        return f"{abs(d):.{digits}f} {word}"
    lines = [f"{_name(frame, k)}{f' ({team(k)})' if team(k) else ''} {measure.show(values[k])} ({diff(k)})" for k in gap.index]
    q = _slice(db, base)
    same = int((values.drop(pid, errors="ignore").dropna().map(measure.show) == measure.show(target)).sum())
    tied = f" {same} other players have the same value; the first {min(same, limit)} are listed." if same > limit else ""
    answer = (f"{who}: {measure.show(target)} {measure.label} ({' '.join(q.scope) or data.season_name(db)}).{tied} Closest to him, of the players who qualify: "
              + "; ".join(lines) + ".")
    rows = [[who + " (asked)", team(pid), measure.show(target), ""]] + [[_name(frame, k), team(k), measure.show(values[k]), diff(k)] for k in gap.index]
    table = {"columns": ["Player", "Team", measure.label[:1].upper() + measure.label[1:], "Difference"], "rows": rows}
    return Fact(f"Closest to {who}: {measure.label}", answer, "", f"player:{pid}", [pid, *gap.index.tolist()], [], table,
                [f"Statistic: {measure.label}", f"Compared with: {who}, {measure.show(target)}", "Ordered by: the distance from his value, closest first",
                 *notes])


STAT_HINTS = {"fga": r"fga|field[- ]goal attempts|shots|shot attempts", "tpa": r"3pa|three[- ]point attempts|threes attempted|attempts from three",
              "fta": r"fta|free[- ]throw attempts|free throws attempted", "usage": r"usage", "points": r"point|scor|ppg", "rebounds": r"rebound|boards|rpg", "assists": r"assist|dimes|apg|playmak", "steals": r"steal",
              "blocks": r"block", "turnovers": r"turnover", "minutes": r"minute"}


def _stat_named(s: StatQuery) -> bool:
    """Whether the question named the statistic the model measured. "How did he play against them?" names none, and the
    model fills one in by habit (points, or points + rebounds + assists: a demo question, 2026-12-17)."""
    if s.measure is None or not s.restated:
        return True
    stats = [s.measure.stat, *s.measure.plus]
    if s.measure.divide_by:
        stats.append(s.measure.divide_by)
    def named(x: str) -> bool:
        metric = (PLAYER_BY_KEY if s.entity == "player" else TEAM_BY_KEY).get(x)
        # the statistic's own words ("effective field goal percentage", "turnover rate"; coverage sweep, 2026-12-17)
        return bool(re.search(STAT_HINTS.get(x, re.escape(x.replace("_", " ")[:4])), s.restated, re.I)
                    or metric is not None and re.search(metric.words, s.restated, re.I))
    return any(named(x) for x in stats)


def _against_seasons(db, s: StatQuery, ids: list[int], names: list[str]) -> str:
    from app.core.scope import chat_seasons, use_scope
    held = [x for x in sorted(chat_seasons()[0]) if x <= scope().season]
    if len(held) < 2:
        return ""
    out = []
    for i, n in zip(ids, names):
        rows = []
        for season in held:
            with use_scope(season):
                try:
                    there = _season_frame(db, s, _slice(db, s))
                except QueryError:
                    continue
            if i in there.index and there.loc[i, "gp"]:
                rows.append((season, there.loc[i]))
        if len(rows) < 2:
            continue
        def line(r) -> str:
            gp = r["gp"]
            fg = f", {100 * r['fgm'] / r['fga']:.1f}% from the field" if r["fga"] else ""
            return f"{int(gp)} {'game' if gp == 1 else 'games'}, {r['points'] / gp:.1f} points, {r['reb'] / gp:.1f} rebounds, {r['ast'] / gp:.1f} assists{fg}"
        total = pd.concat([r[["gp", "points", "reb", "ast", "fgm", "fga"]].astype(float) for _, r in rows], axis=1).sum(axis=1)  # the counting columns add up
        out.append(f" {n} against them, season by season: " + "; ".join(f"{season}: {line(r)}" for season, r in rows)
                   + f". All {len(rows)} seasons together: {line(total)}.")
    return "".join(out)


FLIP = {">=": "<=", ">": "<", "<=": ">=", "<": ">"}


def signed_margins(s: StatQuery) -> StatQuery:
    """"Lost the most games by 20 or more points": the model gives a loss (won false, or losses measured) with a margin of
    +20, but a game's margin is the team's points minus the opponent's, so a loss is negative and nothing matched (a demo
    question, 2026-12-17). A margin given as a positive number on lost games is the size of the loss: -20, the sign of the
    comparison turned. A positive margin on wins, or a signed one, is left as it is."""
    lost = s.won is False or (s.measure is not None and s.measure.stat == "losses")
    margins = [c for c in s.conditions if c.stat == "margin" and c.basis == "in_game"]
    if not lost or not margins or any(c.value < 0 for c in margins):
        return s
    turned = [c.model_copy(update={"op": FLIP[c.op], "value": -c.value}) if c in margins and c.value > 0 else c for c in s.conditions]
    # "a loss by 20 or more" already says lost: no "in losses" after it
    return s.model_copy(update={"conditions": turned, "won": None if s.topic == "game_count" and _margin_says_result(turned) else s.won})


def _margin_says_result(conditions) -> bool:
    """A margin that alone says won or lost: "by 20 or more" (>= 20, <= -20); "by 5 or fewer" (<= 5, >= -5) does not."""
    return any(c.stat == "margin" and c.basis == "in_game" and (c.op in (">=", ">") and c.value > 0 or c.op in ("<=", "<") and c.value < 0)
               for c in conditions)


def counted_games(s: StatQuery) -> StatQuery:
    """"Most losses by at least 20 points": wins, losses or games under a condition on single games are a count of those
    games. Read as season numbers, the condition was tested on the season's average (no team averages -20), so no team
    qualified (2026-12-17, a hand-scored answer)."""
    s = signed_margins(s)
    if s.topic == "season" and s.measure is not None and s.measure.stat in ("wins", "losses") and s.won is not None \
            and not any(c.basis == "in_game" for c in s.conditions):
        s = s.model_copy(update={"won": None})  # "how many games have the Celtics won at home?": not "30-0 at home in wins"
    if s.topic == "season" and any(c.basis == "in_game" for c in s.conditions) and (s.measure is None or s.measure.stat in ("wins", "losses", "games")):
        won = False if s.measure is not None and s.measure.stat == "losses" else True if s.measure is not None and s.measure.stat == "wins" else s.won
        if _margin_says_result(s.conditions):
            won = None  # "a loss by 20 or more points" already says it was lost
        return s.model_copy(update={"topic": "game_count", "measure": None, "won": won})
    return s


ATTRIBUTES = {"height", "weight", "age", "experience"}  # the player's own, the same in every part of the game


def with_part_note(fact: Fact, s: StatQuery) -> Fact:
    """An answer about a part of the game says where its numbers come from (game_parts.note)."""
    if not _whole_game(s) and (extra := game_parts.note(s.part, s.entity, one_day=bool(s.dates))):
        fact.detail = f"{fact.detail} {extra}".strip()
    return fact


def _check_part(s: StatQuery, measure: Calculated) -> None:
    """A part of the game keeps the counting statistics; ratings, usage and scores belong to the whole season."""
    if _whole_game(s):
        return
    for metric, _ in measure.uses:
        if metric.season_only and metric.key not in ATTRIBUTES:
            raise QueryError(f"{metric.label} is published for whole games only, not {game_parts.words(s.part)}.")
    if len(measure.values) and not measure.values.notna().any():  # no rows at all: nobody played, said further on
        raise QueryError(f"{measure.label.capitalize()} is not recorded {game_parts.words(s.part)} for {s.entity}s.")


def _subjects(db, s: StatQuery, folk: pd.DataFrame | None = None, where: str | None = None) -> list[dict]:
    if s.entity == "player":
        return _players(db, s.players, folk, where)
    return _teams(db, s.teams)


def _season(db, s: StatQuery, q: Query, frame: pd.DataFrame | None = None, seasons: int = 1, where_words: str | None = None) -> Fact:
    """frame: the summed rows to use (several seasons added up, see season_span); seasons: how many it holds,
    so that the games minimum is 58 a season; where_words: the seasons, for an unknown name."""
    entity = s.entity
    pooled = frame is not None
    frame = _season_frame(db, s, q) if frame is None else frame
    subjects = _subjects(db, s, frame.assign(player_id=frame.index) if pooled and entity == "player" else None, where_words)
    ids = [p["player_id"] if entity == "player" else p["nba_team_id"] for p in subjects]
    names = [p["full_name"] for p in subjects]
    part = min(float(seasons), float(frame["gp"].max()) / 82) if len(frame) else 1.0
    measure = Calculated(frame, s.measure, entity) if s.measure else None
    if measure and q.sliced and measure.metric.season_only:
        raise QueryError(f"{measure.metric.label} is kept for the whole season only, not for games {', '.join(q.scope)}.")
    if measure:
        _check_part(s, measure)
    made_part = game_parts.made_share(db, frame, seasons) if not _whole_game(s) and entity == "player" and len(frame) else None
    where = f" {' '.join(q.scope)}" if q.scope else ""

    if s.operation in ("value", "compare") or (ids and s.operation == "rank"):
        if not ids:
            raise QueryError("Name the players or teams to look up.")
        if not measure:
            raise QueryError("Say which statistic to look up.")
        values = measure.values.reindex(ids)
        if entity == "team" and measure.metric.key in ("wins", "losses"):
            parts = [f"the {n} were {int(frame.loc[i, 'won'])}-{int(frame.loc[i, 'gp'] - frame.loc[i, 'won'])}{where}" if i in frame.index else f"the {n} played no such games" for i, n in zip(ids, names)]
            answer = "; ".join(parts) + "."
            answer = answer[0].upper() + answer[1:]
        else:
            parts = [f"{n} {measure.show(values.get(i))} {measure.label}" if i in frame.index else f"{n} played no such games" for i, n in zip(ids, names)]
            answer = ("; ".join(parts) if len(parts) > 1 else parts[0]) + f"{where}."
            if len(ids) > 1 and values.notna().sum() > 1:
                high = values.idxmax() if s.order == "highest" else values.idxmin()
                answer += f" {names[ids.index(high)]} is {'higher' if s.order == 'highest' else 'lower'}."
        if entity == "player" and s.opponents and _whole_game(s):  # "Curry vs the Suns": his whole line there, against his season
            line = _against_line(db, s, frame, ids, names)
            if line and not _stat_named(s):  # "how did Jokić play against the Lakers?": no number was asked for, the line is the answer
                answer = line.strip()
            else:
                answer += line
        if entity == "team" and measure.metric.key in ("wins", "losses"):  # the record, as the answer says it (and the earlier seasons' line reads it)
            table = {"columns": ["Team", "Record"], "rows": [[n, f"{int(frame.loc[i, 'won'])}-{int(frame.loc[i, 'gp'] - frame.loc[i, 'won'])}" if i in frame.index else "no data"]
                                                         for i, n in zip(ids, names)]}
        else:
            table = {"columns": ["Player" if entity == "player" else "Team", measure.label], "rows": [[n, measure.show(values.get(i))] for i, n in zip(ids, names)]}
        return Fact(f"{' and '.join(names)}: {measure.label}{where}", answer, "", f"{entity}:{ids[0]}" if len(ids) == 1 else "league",
                    ids if entity == "player" else [], ids if entity == "team" else [], table, _describe(s, q, [], measure.label, [], names))

    frame, group = _group(db, s, frame, "team")
    before = frame
    frame = _filter(frame, s, s.conditions, entity)
    frame, notes = _minimums(frame, s, measure.uses if measure else [], part, made_part)
    group_words = " ".join(group)
    conditions = " and ".join(_condition_words(c, entity) for c in s.conditions)
    who = _who(entity, group)
    detail = ("Qualified: " + ", ".join(notes) + " (NBA.com leaderboard rule).") if notes else ""
    plan = _describe(s, q, group, measure.label if measure else None, notes, [])
    if not len(frame):
        closest = _closest_season(_minimums(before, s, measure.uses if measure else [], part, made_part)[0], s.conditions, entity) if s.conditions else ""
        return Fact(f"{who} {conditions}".strip(), f"No {who} {('with ' + conditions) if conditions else 'qualify'}{where}." + closest, detail, plan=plan)

    if s.operation in ("count", "list") or not measure:
        values = measure.values.reindex(frame.index) if measure else (_values(frame, _metric(s.conditions[0].stat, entity), s.conditions[0].basis, entity) if s.conditions else frame["gp"])
        order = _ordered(values, frame, s.order == "highest")
        listed = [_name(frame, i) for i in order.index[:LISTED]]
        more = f" and {len(order) - LISTED} more" if len(order) > LISTED else ""
        label = measure.label if measure else (_condition_words(s.conditions[0], entity).split(" ", 2)[-1] if s.conditions else "games")
        lead = f"{len(order)} {who}{' with ' + conditions if conditions else ''}{where}"
        answer = f"{lead}: {', '.join(listed)}{more}." if s.operation == "count" else f"{', '.join(listed)}{more} ({lead})."
        table = {"columns": ["#", "Player" if entity == "player" else "Team", label], "rows": [[k, _name(frame, i), measure.show(v) if measure else f"{v:g}"] for k, (i, v) in enumerate(order.head(LISTED).items(), 1)]}
        return Fact(f"{who} {conditions}{where}".strip(), answer, detail, "league", [int(i) for i in order.index[:12]] if entity == "player" else [], [int(i) for i in order.index[:12]] if entity == "team" else [], table, plan)

    values = measure.values.reindex(frame.index)
    if s.operation in ("average", "sum"):
        valid = values.dropna()
        total = valid.mean() if s.operation == "average" else valid.sum()
        what = "average" if s.operation == "average" else "total"
        answer = f"The {what} {measure.label} of the {len(valid)} {who}{' with ' + conditions if conditions else ''}{where} is {measure.show(total, at_least=1 if what == 'average' else 0)}."
        if len(valid) == 1:  # an "average" of one: say it is one player's own number (2026-12-17, a hand-scored answer)
            answer = f"Only one {who[:-1] if who.endswith('s') else who}{' with ' + conditions if conditions else ''}{where}: {_name(frame, valid.index[0])}, {measure.label} {measure.show(valid.iloc[0])}. There is no average to take."
        elif len(valid) <= LISTED:
            answer += " They are: " + ", ".join(f"{_name(frame, i)} {measure.show(v)}" for i, v in valid.sort_values(ascending=False).items()) + "."
        return Fact(f"{what.title()} {measure.label}", answer, detail, "league", [int(i) for i in valid.index[:12]] if entity == "player" else [], [], None, plan)

    order = _ordered(values, frame, s.order == "highest")
    if not len(order):
        return Fact(f"{who} by {measure.label}", f"No {who} have a {measure.label}{where}.", detail, plan=plan)
    side = "highest" if s.order == "highest" else "lowest"
    among = f" among {who}" if group_words or conditions else ""
    among += f" with {conditions}" if conditions else ""
    shown = order.head(max(s.limit, 1 + NEXT if s.limit == 1 else s.limit))
    if s.limit == 1:
        tied = [i for i, v in order.items() if v == order.iloc[0]]
        answer = f"{' and '.join(_name(frame, i) for i in tied)} with {measure.show(order.iloc[0])} {measure.label}{where}, the {side}{among}."
        rest = [i for i in shown.index if i not in tied]
        if rest:
            answer += " Next: " + ", ".join(f"{_name(frame, i)} {measure.show(order[i])}" for i in rest) + "."
    else:
        answer = f"The {side} {measure.label}{where}{among}: " + ", ".join(f"{k}. {_name(frame, i)} {measure.show(v)}" for k, (i, v) in enumerate(order.head(s.limit).items(), 1)) + "."
    table = {"columns": ["#", "Player" if entity == "player" else "Team", measure.label], "rows": [[k, _name(frame, i), measure.show(v)] for k, (i, v) in enumerate(shown.items(), 1)]}
    ids_out = [int(i) for i in shown.index]
    return Fact(f"{who.title()} by {measure.label}{where}", answer, detail, "league", ids_out if entity == "player" else [], ids_out if entity == "team" else [], table, plan)


def _games(db, s: StatQuery, q: Query, rows: pd.DataFrame | None = None, where_words: str | None = None) -> Fact:
    """rows: the games to use (several seasons, see season_span)."""
    entity = s.entity
    key = "player_id" if entity == "player" else "team"
    pooled = rows is not None
    rows = _game_rows(db, s, q) if rows is None else rows
    folk = rows.drop_duplicates("player_id").set_index("player_id", drop=False).assign(points=0) if pooled and entity == "player" else None
    subjects = _subjects(db, s, folk, where_words)
    ids = [p["player_id"] if entity == "player" else p["nba_team_id"] for p in subjects]
    names = [p["full_name"] for p in subjects]
    rows, group = _group(db, s, rows, "team")
    in_game = [c for c in s.conditions if c.basis == "in_game"]
    season = [c for c in s.conditions if c.basis != "in_game"]
    if season and pooled:
        raise QueryError("Across seasons, conditions on single games only (such as 30 points in the game).")
    if season:  # "players averaging 20 points": judged on the whole season
        whole = _filter(_season_frame(db, s, Query(text="")), s, season, entity)
        rows = rows[rows[key].isin(whole.index)]
    unfiltered = rows[rows[key].isin(ids)] if ids else rows
    rows = _filter(rows, s, in_game, entity)
    if ids:
        rows = rows[rows[key].isin(ids)]
    where = f" {' '.join(q.scope)}" if q.scope else ""
    group_words = " ".join(group)
    teams = data.team_list(db)["full_name"]
    if s.topic == "game_count" and s.operation in ("value", "compare") and not ids:
        s = s.model_copy(update={"operation": "list"})  # "at least 70 points in a loss": the games, not one team's count (it gave an empty answer)
    plan_measure = None

    if s.topic == "game_count":
        conditions = conditions_words(s.conditions, entity) or "any condition"
        counts = rows.groupby(key).size()
        plan = _describe(s, q, group, "games that meet the conditions", [], names)
        if ids:
            values = [int(counts.get(i, 0)) for i in ids]
            answer = "; ".join(f"{n} had {v} {'game' if v == 1 else 'games'} with {conditions}" for n, v in zip(names, values)) + f"{where}."
            return Fact(f"Games with {conditions}", answer, "", f"{entity}:{ids[0]}" if len(ids) == 1 else "league", ids if entity == "player" else [], ids if entity == "team" else [],
                        {"columns": ["Player" if entity == "player" else "Team", "Games"], "rows": [[n, v] for n, v in zip(names, values)]}, plan)
        top = counts.sort_values(ascending=s.order == "lowest")
        label = lambda i: rows.loc[rows[key] == i, "full_name"].iloc[0]  # noqa: E731
        who = _who(entity, group)
        if not len(top):
            return Fact(f"Games with {conditions}", f"No {who} had a game with {conditions}{where}." + _closest_games(unfiltered, in_game, entity, teams), "", plan=plan)
        if s.operation == "count":
            answer = f"There were {len(rows)} games with {conditions}{where}, by {len(top)} {who}. Most: " + ", ".join(f"{label(i)} {v}" for i, v in top.head(5).items()) + "."
        elif s.operation == "list":
            answer = ", ".join(f"{label(i)} ({v})" for i, v in top.head(LISTED).items()) + f": {who} with games of {conditions}{where}."
        else:
            first = top.iloc[0]
            tied = [i for i, v in top.items() if v == first]
            answer = f"{' and '.join(label(i) for i in tied)}: {first} {'game' if first == 1 else 'games'} with {conditions}{where}, the most." if s.order == "highest" else f"{' and '.join(label(i) for i in tied)}: {first} such games."
            rest = [i for i in top.index[: len(tied) + NEXT] if i not in tied]
            if rest:
                answer += " Next: " + ", ".join(f"{label(i)} {top[i]}" for i in rest) + "."
        table = {"columns": ["#", "Player" if entity == "player" else "Team", "Games"], "rows": [[k, label(i), int(v)] for k, (i, v) in enumerate(top.head(15).items(), 1)]}
        listed = [int(i) for i in top.index[:12]]
        return Fact(f"Most games with {conditions}", answer, "", "league", listed if entity == "player" else [], listed if entity == "team" else [], table, plan)

    if not s.measure:
        raise QueryError("Say which statistic decides the best game.")
    measure = Calculated(rows, s.measure, entity, in_game=True)
    if measure.metric.season_only:
        raise QueryError(f"{measure.metric.label} is kept for the whole season, not for single games.")
    _check_part(s, measure)
    plan_measure = measure.label
    order = _ordered(measure.values, rows, s.order == "highest")
    plan = _describe(s, q, group, plan_measure, [], names)
    if not len(order):
        return Fact(f"Games by {measure.label}", f"{' and '.join(names)} did not play{where}." if ids and q.dates else f"No game{where} matches.", "", plan=plan)
    if ids:  # each one's best game
        best = [order[rows.loc[order.index, key] == i].head(1) for i in ids]
        order = pd.concat([b for b in best if len(b)]) if any(len(b) for b in best) else order.head(0)
        if not len(order):
            return Fact(f"Games by {measure.label}", f"{' and '.join(names)} played no such games{where}.", "", plan=plan)

    def game(i) -> str:
        r = rows.loc[i]
        date = pd.Timestamp(r["game_date"])
        return f"{r['full_name']} {measure.show(order[i])} {measure.label} {'at home ' if r['home'] else ''}against the {teams.get(r['opp'], 'opponent')} on {date.day} {date.strftime('%B %Y')}"

    side = "highest" if s.order == "highest" else "lowest"
    head = order.head(max(s.limit, 1 + NEXT if s.limit == 1 else s.limit))
    one_game = entity == "player" and not pooled and (ids or s.limit > 1) and rows.loc[order.index, "game_id"].nunique() == 1
    if one_game:  # the players of one game ("who scored those 53 points?"): the game once, then each player
        if s.order == "highest" and (order > 0).any():
            order = order[order > 0]  # nobody is listed for scoring 0 when the question is who scored
        shown = order.head(max(s.limit, len(ids)))
        r = rows.loc[shown.index[0]]
        date = pd.Timestamp(r["game_date"])
        part = game_parts.words(s.part)
        lines = [f"{rows.loc[i, 'full_name']} {measure.show(v)}{' ' + measure.label if k == 0 else ''}" for k, (i, v) in enumerate(shown.items())]
        answer = (f"{(part + ' ') if part else ''}{'at home ' if r['home'] else 'on the road '}against the {teams.get(r['opp'], 'opponent')} on {date.day} {date.strftime('%B %Y')}: "
                  + ", ".join(lines) + ".")
        one_team = rows.loc[order.index, "team"].nunique() == 1
        if one_team and measure.digits == 0 and not measure.ratio and len(order) > 1:
            answer += f" Together {measure.show(order.sum())} {measure.label}" + (f" ({len(order) - len(shown)} more players not listed)" if len(order) > len(shown) else "") + "."
        head = shown
    elif ids or s.limit > 1:
        answer = "; ".join(game(i) for i in order.head(max(s.limit, len(ids))).index) + "."
    else:
        tied = [i for i in head.index if head[i] == head.iloc[0]]
        if len(tied) > 1:  # "most threes in a game": five games of 12, not "the highest. Next: 12, 12..."
            more = int((order == head.iloc[0]).sum())
            answer = (f"{more} games tied for the {side} in a game{where}" + (f" by {group_words}" if group_words else "") + ": "
                      + "; ".join(game(i) for i in tied) + (f"; and {more - len(tied)} more" if more > len(tied) else "") + ".")
            rest = [i for i in head.index if i not in tied]
            if rest:
                answer += " Next: " + "; ".join(game(i) for i in rest) + "."
        else:
            answer = f"{game(head.index[0])}, the {side} in a game{where}" + (f" by {group_words}" if group_words else "") + "."
            if len(head) > 1:
                answer += " Next: " + "; ".join(game(i) for i in head.index[1:]) + "."
    answer = answer[0].upper() + answer[1:]
    table = {"columns": ["#", "Player" if entity == "player" else "Team", "Opponent", "Date", measure.label],
             "rows": [[k, rows.loc[i, "full_name"], teams.get(rows.loc[i, "opp"], ""), str(pd.Timestamp(rows.loc[i, "game_date"]).date()), measure.show(v)] for k, (i, v) in enumerate(head.items(), 1)]}
    listed = [int(rows.loc[i, key]) for i in head.index]
    return Fact(f"Games by {measure.label}{where}", answer, "", "league", listed if entity == "player" else [], listed if entity == "team" else [], table, plan)


def season_values(db, s: StatQuery, minimums: bool = True) -> tuple[pd.Series, pd.DataFrame, Calculated, list[str]]:
    """The measure for everyone in the scope's season who qualifies (the group, the conditions and the
    leaderboard minimums of a ranking), for comparing one season with another (season_span.change)."""
    if not s.measure:
        raise QueryError("Say which statistic to compare.")
    q = _slice(db, s)
    frame = _season_frame(db, s, q)
    part = min(1.0, float(frame["gp"].max()) / 82) if len(frame) else 1.0
    measure = Calculated(frame, s.measure, s.entity)
    if q.sliced and measure.metric.season_only:
        raise QueryError(f"{measure.metric.label} is kept for the whole season only, not for games {', '.join(q.scope)}.")
    _check_part(s, measure)
    notes = []
    if minimums:
        made_part = game_parts.made_share(db, frame) if not _whole_game(s) and s.entity == "player" and len(frame) else None
        frame, _ = _group(db, s, frame, "team")
        frame = _filter(frame, s, s.conditions, s.entity)
        frame, notes = _minimums(frame, s, measure.uses, part, made_part)
    return measure.values.reindex(frame.index), frame, measure, notes
