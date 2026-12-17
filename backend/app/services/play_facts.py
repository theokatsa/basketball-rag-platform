"""Questions about single plays and the flow of games, answered from the play-by-play index (plays.py). Live site only.

    "Who hit buzzer-beaters this season?"            "Did Stephen Curry hit any game-winners?"
    "Who took the last shot for the Knicks on Christmas 2024?"   "What was the longest made shot of the season?"
    "Who had the most and-ones?"                     "Who scored the first basket of the 2024-25 season?"
    "Who got the most technical fouls?"              "What was the biggest comeback of the season?"
    "Which game had the most lead changes?"          "Which team blew the biggest lead?"   "Biggest run in a game"

Every answer says how the play was defined (plays.py) and lists the plays with the day, the opponent, the clock and the
score before and after, so each one can be checked against the game page's play-by-play.
"""

from __future__ import annotations

import re
from contextvars import ContextVar

import pandas as pd

from app.core.scope import KINDS, scope
from app.services import league_data as data, plays
from app.services.query_planner import has
from app.services.question_reader import LEAST, Fact, Query, describe_plan, ids_of, slice_games, where_words

SHOT_TOPICS = {
    "buzzer": r"buzzer[- ]?beat\w*|at the buzzer|beat(?:s|ing)? the buzzer|as time (?:ran|runs|expired) out|walk[- ]?off",
    "winner": r"game[- ]?winn\w*|game[- ]?winning|winning (?:shots?|baskets?|buckets?|threes?|3s?|jumpers?|layups?|dunks?|free throws?|points?)|won (?:the|a) game (?:with|on) (?:a|the|his)",
    "go_ahead": r"go[- ]ahead (?:shots?|baskets?|buckets?|threes?|3s?|jumpers?|layups?|dunks?|free throws?|points?|scores?)",
    "tying": r"(?:game[- ])?tying (?:shots?|baskets?|buckets?|threes?|3s?|jumpers?|layups?|dunks?|free throws?)|tied (?:it|the game) (?:up )?(?:with|on)|(?:sent|send|sends|forced?|forces|forcing) (?:it |the game )?(?:in)?to (?:overtime|ot)|forced? (?:an )?(?:overtime|ot)",
    "last_shot": r"(?:last|final) (?:shots?|baskets?|buckets?|field goals?|looks?|attempts?)(?! of the (?:season|year))|took the (?:last|final) shot",
    "longest": r"longest (?:made )?(?:shots?|threes?|3s?|baskets?|field goals?|jumpers?|buckets?)|deepest (?:shots?|threes?|3s?)|half[- ]?court(?: shots?| heaves?| threes?| buzzer[- ]?beaters?)?|heaves?|from (?:the )?logo|logo (?:shots?|threes?)",
    "late": (r"closest to the (?:final |end of the |game[- ]ending )?(?:buzzer|horn|end of (?:the )?(?:game|quarter|regulation))|(?:latest|last[- ]second|final[- ]seconds?) (?:made )?(?:shots?|baskets?|buckets?|threes?|3s?|makes?|field goals?|jumpers?)"
             r"|(?:least|fewest seconds|less) time (?:left|remaining|on the clock)|clutchest (?:shots?|baskets?|buckets?|threes?|3s?|makes?|jumpers?|plays?)|latest in the (?:game|quarter)"
             r"|\b(?:\d+|one|two|three|four|five|ten) (?:seconds?|minutes?) of (?:close |tight |clutch )?(?:games?|regulation|the fourth)"),  # "final" may be blanked (the Finals)
    "and_one": r"and[- ]?ones?|and[- ]1s?|(?:three|four|3|4)[- ]point plays?",
    "first": r"first (?:basket|bucket|points?|field goal|shot made|score)s? of (?:the|a|each|every|their) (?:game|season|night|nba season|regular season)|opening (?:basket|bucket)s?|scored (?:the )?first (?:basket|points?)",
}
FOUL_TOPICS = {
    "technical": r"technicals?|technical fouls?|techs?",
    "flagrant": r"flagrants?|flagrant fouls?",
    "ejection": r"eject\w*|thrown out|tossed",
}
GAME_TOPICS = {
    "comeback": (r"comebacks?(?! player)|came back|come back|coming back|rall(?:y|ied|ies|ying) (?:back )?from|overc[oa]m\w* (?:a |an )?(?:\d+[- ]point )?(?:deficit|hole)|(?:biggest|largest) deficits? (?:overcome|erased)"
                 r"|erased? (?:a |an )?(?:\d+[- ]point )?deficit|(?:won|wins?|winning) (?:\w+ )?(?:after|when|despite) (?:trailing|being down|falling behind)(?: by)?(?! at| going| entering| after)"),
    "blown": (r"blown? (?:any |a |an |the |their )?(?:most |biggest |largest )?(?:\d+[- ]point )?leads?|blow(?:s|ing)? (?:any |a |an |the |their )?(?:most |biggest |largest )?(?:\d+[- ]point )?leads?"
              r"|blew (?:any |a |an |the |their |his )?(?:most |biggest |largest )?(?:\d+[- ]point )?leads?|collaps\w+|squander\w*|(?:biggest|largest) leads? (?:lost|blown|given up|surrendered)|lost (?:a|an|the|their) (?:\d+[- ]point )?lead"),
    "largest_lead": r"(?:largest|biggest|max(?:imum)?) leads?|led by the most",
    "lead_changes": r"lead changes?|times? (?:the (?:score|game) was )?tied|ties\b|back[- ]and[- ]forth|see[- ]?saw",
    "run": r"(?:biggest|longest|largest|best|scoring|\d+[- ]0) runs?|unanswered points?|points? in a row",
    "overtimes": r"(?:double|triple|quadruple)[- ]overtimes?|(?:two|three|four|2|3|4) overtimes|[234]ot|multiple overtimes",
}
PERIOD_NAMES = {1: "first quarter", 2: "second quarter", 3: "third quarter", 4: "fourth quarter", 5: "overtime", 6: "second overtime", 7: "third overtime", 8: "fourth overtime"}
DEFINITIONS = {
    "buzzer": "A buzzer-beater here is a made field goal with 1.0 second or less on the clock that was the last shot of its quarter or overtime.",
    "winner": "A game-winner here is the winning team's go-ahead field goal after which it never trailed or was tied again, made in the last {window} of the game.",
    "go_ahead": "A go-ahead shot put the team in front from tied or behind; counted in the last {window} of the fourth quarter or overtime.",
    "tying": "A game-tying shot brought the team level from behind; counted in the last {window} of the fourth quarter or overtime.",
    "forced_ot": "These shots tied the game in the last seconds and sent it to overtime.",
    "last_shot": "The last field goal attempt of the game, made or missed.",
    "longest": "Distances as NBA.com's play-by-play gives them, in feet from the basket.",
    "late": "Made field goals ranked by the time left on the clock when they went in (0.0 seconds is at the buzzer); at the same time, shots that put the team ahead or level come first, then the earlier date.",
    "and_one": "An and-one here is a made field goal followed by one free throw of the same player at the same moment (a three-point play, or a four-point play after a three).",
    "first": "The first made field goal of the game.",
    "technical": "Technical fouls called on players in the game (the kind that counts toward a suspension); team, coach, delay-of-game and flopping technicals are left out, and one the league rescinded later is still counted.",
    "flagrant": "Flagrant fouls, type 1 and type 2.",
    "ejection": "Ejections of players, as NBA.com's play-by-play records them.",
    "comeback": "A comeback is measured by the largest deficit the winning team overcame, from the play-by-play score.",
    "blown": "A blown lead is the largest lead a team held in a game it lost.",
    "largest_lead": "The largest lead a team held at any moment of the game.",
    "lead_changes": "Lead changes count the times the team in front changed; times tied, the times the score became level after the first basket.",
    "run": "A run is points scored by one team in a row, without the other team scoring.",
    "overtimes": "Games that needed more than one overtime.",
}
SOURCE = "Counted from NBA.com's play-by-play."

# Several seasons at once ("the 5 longest shots in all the seasons you have"): answer_across sets them, and every
# answer below then counts the plays of those seasons together; otherwise the plays of the one season in scope.
_span: ContextVar[tuple[tuple[str, ...], str] | None] = ContextVar("play_span", default=None)
_KIND_PLURAL = {"regular": "regular seasons", "playoffs": "playoffs", "playin": "play-in tournaments"}


def _label() -> str:
    """The games counted, in words: "2024-25", "2024-25 playoffs", or "the 2023-24 to 2025-26 regular seasons"."""
    span = _span.get()
    if not span:
        return scope().label
    seasons, kind = span
    return f"the {seasons[0]} {_KIND_PLURAL[kind]}" if len(seasons) == 1 else f"the {seasons[0]} to {seasons[-1]} {_KIND_PLURAL[kind]}"


def answer_across(db, q: Query, seasons: list[str], kind: str = "regular") -> Fact | None:
    """A play question over several seasons together, from each season's play-by-play index."""
    held = tuple(x for x in sorted(seasons) if plays.available(x))
    if not held:
        return None
    token = _span.set((held, kind))
    try:
        fact = answer(db, q)
    finally:
        _span.reset(token)
    if fact is not None:
        fact.plan = [f"Seasons: {held[0]} to {held[-1]} ({KINDS[kind].lower()})" if len(held) > 1 else f"Seasons: {held[0]}"] + list(fact.plan or [])
    return fact


def count_of(n: int, name: str) -> str:
    """"1 game-winner", "3 game-winners", "1 technical foul"."""
    return f"{n} {name[:-1] if n == 1 and name.endswith('s') else name}"


def possessive(name: str) -> str:
    """"the Lakers' lead", "the Thunder's lead"."""
    return f"{name}'" if name.endswith("s") else f"{name}'s"


def topics(low: str) -> list[str]:
    found = [k for table in (SHOT_TOPICS, FOUL_TOPICS, GAME_TOPICS) for k, words in table.items() if has(words, low)]
    if "lead_changes" in found and has(r"\bties\b", low) and len(found) > 1:
        found.remove("lead_changes")
    return found


def _window(low: str, default: float) -> tuple[float, str]:
    """"in the last 10 seconds", "in the final minute", "in the last two minutes": seconds, and in words."""
    words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10, "a": 1}
    if m := re.search(r"\b(?:last|final|closing)\s+(\d+|one|two|three|four|five|ten|a)?\s*(seconds?|minutes?)\b", low, re.I):
        n = words.get((m[1] or "one").lower(), None) or int(m[1])
        seconds = n * (60 if m[2].lower().startswith("minute") else 1)
        return float(seconds), f"{n} {m[2].lower().rstrip('s')}{'s' if n > 1 else ''}"
    if default >= 60:
        return default, f"{int(default // 60)} minute{'s' if default >= 120 else ''}"
    return default, f"{int(default)} seconds"


_NUMBER_WORDS = {"three": 3, "five": 5, "ten": 10, "seven": 7, "four": 4, "six": 6, "eight": 8, "two": 2, "twenty": 20, "fifteen": 15}


def _how_many(low: str, default: int) -> int:
    """"the 5 latest shots", "top ten": how many to list (at most 25)."""
    if m := re.search(r"\b(?:top|the|name|list|show|give me)\s+(\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\b(?! seasons?| games?| quarters?| seconds?| minutes?)", low):
        return min(int(m[1]) if m[1].isdigit() else _NUMBER_WORDS[m[1]], 25)
    return default


def _period_filter(low: str, rows: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    if m := re.search(r"\b(first|1st|second|2nd|third|3rd|fourth|4th)[- ](?:quarter|period)\b", low, re.I):
        n = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4}[m[1].lower()]
        return rows[rows.period == n], f" in the {PERIOD_NAMES[n]}"
    if has(r"(?:end of |before )?(?:the )?half(?:time)?(?![- ]?court)|first half", low) and not has(r"second half", low):
        return rows[rows.period == 2], " at the end of the first half"
    if has(r"overtimes?|\bot\b", low) and not has(r"(?:in)?to overtime|force\w* overtime", low):
        return rows[rows.period >= 5], " in overtime"
    if has(r"end of (?:the )?(?:game|regulation)|game[- ]ending|to end (?:the|a) game|to win (?:the|a) game|walk[- ]?off", low):
        return rows[rows.period == rows.last_period], " to end the game"
    return rows, ""


def _frames(db) -> tuple[pd.DataFrame, pd.DataFrame]:
    seasons, kind = _span.get() or ((scope().season,), scope().kind)
    rows = pd.concat([plays.plays(x) for x in seasons], ignore_index=True) if len(seasons) > 1 else plays.plays(seasons[0])
    flow = pd.concat([plays.games(x) for x in seasons], ignore_index=True) if len(seasons) > 1 else plays.games(seasons[0])
    rows = rows[rows["kind"] == kind].assign(game_date=lambda f: f["date"])
    flow = flow[flow["kind"] == kind].assign(game_date=lambda f: f["date"])
    return rows, flow


def _team_filter(q: Query, frame: pd.DataFrame) -> pd.DataFrame:
    """The teams named: one team, its own plays; two teams, the games between them."""
    named = ids_of(q.teams + q.roster)
    if len(named) >= 2:
        return frame[frame.team.isin(named) & frame.opp.isin(named)]
    if named:
        return frame[frame.team.isin(named)]
    return frame


def _left(seconds: float) -> str:
    if seconds <= 0:
        return "as time expired"
    if seconds < 60:
        return f"with {seconds:.1f} seconds left"
    return f"with {int(seconds // 60)}:{int(seconds % 60):02d} left"


class Lines:
    """Words for plays and games: names, the clock, the score."""

    def __init__(self, db, flow: pd.DataFrame, rows: pd.DataFrame):
        self.teams = data.team_list(db)
        self.final = {(g, t): (p, o) for g, t, p, o in flow[["game_id", "team", "points", "opp_points"]].itertuples(index=False)}
        self.names = dict(zip(rows["player_id"], rows["name"]))

    def team(self, tid) -> str:
        return self.teams.at[int(tid), "full_name"] if int(tid) in self.teams.index else "?"

    def short(self, tid) -> str:
        return self.teams.at[int(tid), "abbreviation"] if int(tid) in self.teams.index else "?"

    def shot(self, r) -> str:
        kind = str(r.subtype).lower().replace(" shot", "").replace("jump", "jump shot") if r.event == "fg" else "free throw"
        size = f"{int(r.distance)}-foot " if r.event == "fg" and pd.notna(r.distance) and r.distance > 0 else ""
        three = " for three" if r.event == "fg" and r.value == 3 else ""
        made = "made" if r.made else "missed"
        helper = f", assisted by {self.names.get(r.assist_id, 'a teammate')}" if r.made and pd.notna(r.assist_id) else ""
        return f"{made} a {size}{kind}{three}{helper}"

    def play(self, r, with_result: bool = True) -> str:
        final = self.final.get((r.game_id, r.team))
        where = f"{'at home against' if r.home else 'at'} the {self.team(r.opp)}"
        out = f"{r.name} ({self.short(r.team)}) {self.shot(r)} {_left(r.seconds)} in the {PERIOD_NAMES.get(int(r.period), 'overtime')} {where} on {r.date.day} {r.date:%B %Y}"
        if pd.notna(r.own_before):
            out += f", {int(r.own_before)}-{int(r.opp_before)} before" + (f" and {int(r.own_after)}-{int(r.opp_after)} after" if r.made else "")
        if with_result and final:
            out += f"; the {self.teams.at[int(r.team), 'nickname']} {'won' if final[0] > final[1] else 'lost'} {final[0]}-{final[1]}"
        return out

    def game(self, g, value: str = "") -> str:
        return (f"the {self.team(g.team)} {'beat' if g.won else 'lost to'} the {self.team(g.opp)} {int(g.points)}-{int(g.opp_points)}"
                f" {'at home' if g.home else 'on the road'} on {g.date.day} {g.date:%B %Y}" + (f" ({value})" if value else ""))


def answer(db, q: Query) -> Fact | None:
    low = q.low
    found = topics(low)
    if not found:
        return None
    if _span.get() is None and not plays.available(scope().season):
        return Fact("Plays", f"The play-by-play index for {scope().season} is not built yet (scripts/build_plays.py).", "", plan=describe_plan(q, "Single plays"))
    rows, flow = _frames(db)
    shot = [t for t in found if t in SHOT_TOPICS]
    if shot:
        return _shots(db, q, shot, rows, flow)
    foul = [t for t in found if t in FOUL_TOPICS]
    if foul:
        return _fouls(db, q, foul[0], rows, flow)
    return _games(db, q, found[0], rows, flow)


# ------------------------------------------------------------------ shots

def _shots(db, q: Query, found: list[str], rows: pd.DataFrame, flow: pd.DataFrame) -> Fact | None:
    low = q.low
    lines = Lines(db, flow, rows)
    frame = slice_games(rows, q, "player_id")
    frame = _team_filter(q, frame)
    if q.players:
        frame = frame[frame.player_id.isin(ids_of(q.players))]
    frame, period_words = _period_filter(low, frame)
    free_throws = bool(has(r"free throws?", low))
    shots = frame[frame.event.isin(["fg", "ft"] if free_throws else ["fg"])]
    notes, title = [], []
    keep = shots
    window_words = ""
    for topic in found:
        if topic == "buzzer":
            keep = keep[keep.buzzer]
            if has(r"win\w*|game[- ]?winn\w*|walk[- ]?off|to end (?:the|a) game|game[- ]ending", low):
                keep = keep[(keep.period == keep.last_period) & keep.for_good]
            elif has(r"(?:in)?to overtime|force\w* (?:an )?overtime|tie\w*", low):
                keep = keep[keep.forced_ot]
            title.append("buzzer-beaters")
        elif topic == "winner":
            seconds, window_words = _window(low, plays.WINNER_SECONDS)
            keep = keep[keep.for_good & (keep.period == keep.last_period) & (keep.period >= 4) & (keep.seconds <= seconds)]
            title.append("game-winners")
        elif topic == "go_ahead":
            seconds, window_words = _window(low, 60.0)
            keep = keep[keep.go_ahead & (keep.period >= 4) & (keep.seconds <= seconds)]
            title.append("go-ahead shots")
        elif topic == "tying":
            if has(r"(?:in)?to (?:overtime|ot)|force\w* (?:an )?(?:overtime|ot)", low):
                keep = keep[keep.forced_ot]
                topic = "forced_ot"
                title.append("shots that forced overtime")
            else:
                seconds, window_words = _window(low, plays.WINNER_SECONDS)
                keep = keep[keep.tying & (keep.period >= 4) & (keep.seconds <= seconds)]
                title.append("game-tying shots")
        elif topic == "last_shot":
            keep = keep[keep.game_last_shot] if len(ids_of(q.teams + q.roster)) != 1 or q.players else keep[keep.team_last_shot]
            title.append("last shots")
        elif topic == "longest":
            made = not has(r"attempt\w*|missed|tried|took", low)
            keep = keep[keep.made] if made else keep
            if has(r"half[- ]?court|heaves?|logo", low):
                keep = keep[keep.distance >= 40]
                notes.append("Half-court shots here are field goals from 40 feet or more.")
                title.append("half-court shots")
            else:
                title.append("longest shots")
            keep = keep.sort_values(["distance", "date"], ascending=[False, True])
        elif topic == "late":
            keep = keep[keep.made]
            if not period_words:  # "the final buzzer": the end of the game, the fourth quarter or the last overtime
                keep = keep[keep.period == keep.last_period]
                period_words = " to end the game"
            if m := re.search(r"\b(\d+|one|two|three|four|five|ten)\s*(seconds?|minutes?) of\b", low):  # "in the final 10 seconds of close games"
                n = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "ten": 10}.get(m[1]) or int(m[1])
                seconds, window_words = float(n * (60 if m[2].startswith("minute") else 1)), f"{n} {m[2].rstrip('s')}{'s' if n > 1 else ''}"
                keep = keep[keep.seconds <= seconds]
                period_words = f" in the last {window_words} of the game"
                title.append("made shots")
                notes.append(f"Made field goals with {window_words} or less left in the fourth quarter or the last overtime.")
            if has(r"clutch|close (?:games?|ones?)|tight games?", low):  # the NBA's clutch: within five points, here the score just before the shot
                keep = keep[(keep.own_before - keep.opp_before).abs() <= 5]
                notes.append("Clutch here: the score was within five points just before the shot.")
            decisive = keep.for_good | keep.forced_ot | keep.go_ahead | keep.tying
            keep = keep.assign(_minor=~decisive).sort_values(["seconds", "_minor", "date"]).drop(columns="_minor")
            if "made shots" not in title:
                title.append("shots closest to the buzzer")
        elif topic == "and_one":
            keep = keep[keep.and_one]
            if has(r"four[- ]point plays?|4[- ]point plays?", low):
                keep = keep[keep.value == 3]
                title.append("four-point plays")
            else:
                title.append("and-ones")
        elif topic == "first":
            keep = keep[keep.first_fg]
            title.append("first baskets")
        if not (topic == "late" and "made shots" in title):  # a window of seconds: its own definition, given above
            notes.insert(0, DEFINITIONS[topic].replace("{window}", window_words or "24 seconds"))
    if "longest" not in found and "last_shot" not in found:
        keep = keep[keep.made]
    keep = keep.sort_values(["date", "start", "game_id", "n"]) if "longest" not in found and "late" not in found else keep
    name = " and ".join(dict.fromkeys(title)) or "plays"
    where = where_words(q) + period_words
    plan = describe_plan(q, f"Plays: {name}{period_words}", "From the play-by-play of every game")
    detail = " ".join(dict.fromkeys(notes + [SOURCE]))
    if "first" in found and has(r"of the (?:[\w-]+ )*(?:season|finals|playoffs|play-?in|series|round|conference finals)|opening night|season opener", q.text) and len(keep):
        first_day = keep[keep.date == keep.date.min()]  # the first game of that stretch; on a day of several, the first to tip off
        keep = first_day.sort_values(["start", "game_id", "n"]).head(1) if first_day["start"].notna().any() else first_day.head(1)
        return _list(keep, lines, f"The first basket{where} of {_label()}", q, detail + " The first game is the one that tipped off first.", plan, single=True)
    if "late" in found and len(keep) and not has(r"how many|number of|\bmost\b|leaders?|\bleads?\b", low):  # "who made the most": counted below
        top = keep.head(_how_many(low, 5))
        at_zero = keep[keep.seconds <= 0]
        if len(at_zero) > len(top):  # more shots went in as time expired than are listed: they are all equally close
            won = at_zero.for_good | at_zero.forced_ot | at_zero.go_ahead | at_zero.tying
            answer = (f"{len(at_zero)} made shots went in as time expired{period_words} in {_label()}; {int(won.sum())} of them put the team ahead or level. "
                      f"Those that did come first, by date: ")
        else:
            answer = f"Closest to the buzzer{period_words}: "
        answer += "; ".join(f"{n}. {lines.play(r)}" for n, r in enumerate(top.itertuples(), 1)) + "."
        return _list(top, lines, f"Shots closest to the buzzer{where}", q, detail, plan, lead_text=answer)
    if "longest" in found and len(keep) and not has(r"how many|half[- ]?court|heaves?|logo", low):
        top = keep.head(5)
        answer = "The longest: " + lines.play(next(top.itertuples())) + "." + (" Next: " + "; ".join(
            f"{r.name} {int(r.distance)} feet on {r.date.day} {r.date:%B %Y}" for r in top.iloc[1:].itertuples()) + "." if len(top) > 1 else "")
        return _list(top, lines, f"Longest shots{where}", q, detail, plan, lead_text=answer)
    if found == ["buzzer"] and not (q.players or q.teams or q.roster or q.opponents or period_words) and not has(r"\bmost\b|how many|number of|leaders?|which teams?", low):
        decisive = keep[(keep.for_good & (keep.period == keep.last_period)) | keep.forced_ot]
        counts = keep.groupby("player_id").size().sort_values(ascending=False).head(6)
        answer = (f"There were {len(keep)} buzzer-beaters in {_label()}{where} (counting the end of every quarter); {len(decisive)} of them won a game or forced overtime: "
                  + "; ".join(lines.play(r) for r in decisive.head(8).itertuples()) + (f"; and {len(decisive) - 8} more" if len(decisive) > 8 else "")
                  + ". Most buzzer-beaters: " + ", ".join(f"{lines.names.get(i, '?')} {v}" for i, v in counts.items()) + ".")
        return _list(decisive if len(decisive) else keep, lines, f"Buzzer-beaters{where}", q, detail, plan, lead_text=answer)

    if not len(keep):
        who = " and ".join(p["full_name"] for p in q.players) or " and ".join(t["full_name"] for t in q.teams + q.roster) or "No player"
        return Fact(f"{name.capitalize()}{where}", f"{who} had no {name}{where} in {_label()}." if who != "No player" else f"There were no {name}{where} in {_label()}.", detail, plan=plan)
    by_team = bool(has(r"which teams?|what teams?|teams? (?:has|had|have|hit|made)|by teams?", low)) and not q.players
    counting = bool(has(r"\bmost\b|how many|number of|count|leaders?|leads?|\btop\b", low)) and "longest" not in found
    if counting and not q.players and len(keep) > 1 and not q.dates:
        key = "team" if by_team else "player_id"
        counts = keep.groupby(key).size().sort_values(ascending=bool(has(LEAST, low)))
        label = (lambda i: lines.team(i)) if by_team else (lambda i: lines.names.get(i, "?"))
        top = counts.head(8)
        lead_names = [label(i) for i, v in counts.items() if v == counts.iloc[0]]
        answer = f"{' and '.join(lead_names)}: {count_of(int(counts.iloc[0]), name)}{where}, the most in {_label()}. Next: " + ", ".join(f"{label(i)} {v}" for i, v in top.items() if label(i) not in lead_names) + "."
        answer += f" In all {count_of(len(keep), name)}{where}."
        best = keep[keep[key].isin(counts.index[:3])].sort_values(["date", "n"])
        detail = f"{detail} The leaders' {name}: " + "; ".join(lines.play(r) for r in best.head(6).itertuples()) + "."
        table = {"columns": ["#", "Team" if by_team else "Player", name.capitalize()], "rows": [[k, label(i), int(v)] for k, (i, v) in enumerate(top.items(), 1)]}
        return Fact(f"{name.capitalize()}{where}", answer, detail, "league", [] if by_team else [int(i) for i in top.index], [int(i) for i in top.index] if by_team else [], table, plan)
    title_words = f"{name.capitalize()}{where}"
    if q.players and has(r"how many|number of", low):
        counts = keep.groupby("player_id").size()
        lead = "; ".join(f"{p['full_name']} had {count_of(int(counts.get(p['player_id'], 0)), name)}{where} in {_label()}" for p in q.players) + "."
        return _list(keep, lines, title_words, q, detail, plan, lead=lead)
    return _list(keep, lines, title_words, q, detail, plan)


def _list(keep: pd.DataFrame, lines: Lines, title: str, q: Query, detail: str, plan: list[str], single: bool = False, lead: str = "", lead_text: str = "") -> Fact:
    """lead: a sentence before the list; lead_text: the whole answer, with the table of these plays below it."""
    shown = keep.head(10)
    said = [lines.play(r) for r in shown.itertuples()]
    if lead_text:
        answer = lead_text
    elif single:
        answer = said[0] + "."
    else:
        answer = (lead + " " if lead else "") + (f"{len(keep)} in {_label()}: " if len(keep) > 1 else "") + "; ".join(said) + (f"; and {len(keep) - len(shown)} more" if len(keep) > len(shown) else "") + "."
    table = {"columns": ["Date", "Player", "Team", "Opponent", "Period", "Clock", "Score after", "Play"],
             "rows": [[f"{r.date:%Y-%m-%d}", r.name, lines.short(r.team), lines.team(r.opp), PERIOD_NAMES.get(int(r.period), "OT"), f"{r.seconds:.1f}" if r.seconds < 60 else f"{int(r.seconds // 60)}:{int(r.seconds % 60):02d}",
                       f"{int(r.own_after)}-{int(r.opp_after)}" if pd.notna(r.own_after) else "", r.text or lines.shot(r)] for r in keep.head(15).itertuples()]}
    ids = list(dict.fromkeys(int(i) for i in shown.player_id))
    return Fact(title, answer[0].upper() + answer[1:], detail, f"player:{ids[0]}" if len(ids) == 1 else "league", ids, list(dict.fromkeys(int(t) for t in shown.team)), table, plan)


# ------------------------------------------------------------------ fouls

def _fouls(db, q: Query, topic: str, rows: pd.DataFrame, flow: pd.DataFrame) -> Fact | None:
    low = q.low
    lines = Lines(db, flow, rows)
    frame = _team_filter(q, slice_games(rows[rows.event == topic], q, "player_id"))
    word = {"technical": "technical fouls", "flagrant": "flagrant fouls", "ejection": "ejections"}[topic]
    where = where_words(q)
    plan = describe_plan(q, f"Counted {word}", "From the play-by-play of every game")
    detail = f"{DEFINITIONS[topic]} {SOURCE}"
    if q.players:
        own = frame[frame.player_id.isin(ids_of(q.players))]
        counts = own.groupby("player_id").size()
        answer = "; ".join(f"{p['full_name']} had {count_of(int(counts.get(p['player_id'], 0)), word)}{where} in {_label()}" for p in q.players) + "."
        if 0 < len(own) <= 8:
            answer += " " + "; ".join(f"{r.date.day} {r.date:%B %Y} against the {lines.team(r.opp)} ({PERIOD_NAMES.get(int(r.period), 'overtime')})" for r in own.sort_values(["date", "n"]).itertuples()) + "."
        return Fact(f"{word.capitalize()}{where}", answer, detail, f"player:{q.players[0]['player_id']}", ids_of(q.players), plan=plan)
    if not len(frame):
        return Fact(f"{word.capitalize()}{where}", f"No {word}{where} in {_label()}.", detail, plan=plan)
    if not has(r"\bmost\b|how many|number of|leaders?|leads?|\btop\b|fewest|least|which teams?|what teams?", low) and len(frame) <= 20:
        # "Who got ejected in the 2025 playoffs?": each one, with the game
        rows = frame.sort_values(["date", "n"])
        listed = "; ".join(f"{r.name} ({lines.short(r.team)}) against the {lines.team(r.opp)} on {r.date.day} {r.date:%B %Y}, {PERIOD_NAMES.get(int(r.period), 'overtime')}" for r in rows.itertuples())
        table = {"columns": ["Date", "Player", "Team", "Opponent", "Period"], "rows": [[f"{r.date:%Y-%m-%d}", r.name, lines.short(r.team), lines.team(r.opp), PERIOD_NAMES.get(int(r.period), "OT")] for r in rows.itertuples()]}
        return Fact(f"{word.capitalize()}{where}", f"{count_of(len(rows), word)}{where} in {_label()}: {listed}.", detail, "league", list(dict.fromkeys(int(i) for i in rows.player_id)), [], table, plan)
    by_team = bool(has(r"which teams?|what teams?|teams? (?:has|had|have|got|with)", low))
    key = "team" if by_team else "player_id"
    counts = frame.groupby(key).size().sort_values(ascending=bool(has(LEAST, low)))
    label = (lambda i: lines.team(i)) if by_team else (lambda i: lines.names.get(i, "?"))
    top = counts.head(10)
    leaders = [label(i) for i, v in counts.items() if v == counts.iloc[0]]
    answer = f"{' and '.join(leaders)}: {counts.iloc[0]} {word}{where}, the most in {_label()}. Next: " + ", ".join(f"{label(i)} {v}" for i, v in top.items() if label(i) not in leaders) + f". In all {len(frame)} {word}."
    table = {"columns": ["#", "Team" if by_team else "Player", word.capitalize()], "rows": [[k, label(i), int(v)] for k, (i, v) in enumerate(top.items(), 1)]}
    return Fact(f"{word.capitalize()}{where}", answer, detail, "league", [] if by_team else [int(i) for i in top.index], [int(i) for i in top.index] if by_team else [], table, plan)


# ------------------------------------------------------------------ games

def _games(db, q: Query, topic: str, rows: pd.DataFrame, flow: pd.DataFrame) -> Fact | None:
    low = q.low
    lines = Lines(db, flow, rows)
    frame = _team_filter(q, slice_games(flow, q, "team"))
    where = where_words(q)
    plan = describe_plan(q, f"Game flow: {topic.replace('_', ' ')}", "From the play-by-play of every game")
    detail = f"{DEFINITIONS[topic]} {SOURCE}"
    named = ids_of(q.teams + q.roster)
    threshold = re.search(r"\b(\d+)[- ]?(?:\+|or more)?[- ]?points?\b|\bby (\d+)\b|\b(\d+) or more\b", low)  # "from 20 points down" too
    threshold_value = next((int(g) for g in threshold.groups() if g), None) if threshold else None
    if topic in ("largest_lead", "lead_changes", "run") and frame.game_id.nunique() == 1:  # one game: both sides of it
        g = frame.iloc[0]
        a, b = lines.team(g.team), lines.team(g.opp)
        column = {"largest_lead": "largest_lead", "run": "longest_run"}.get(topic)
        if column:
            other = "largest_deficit" if column == "largest_lead" else "opp_longest_run"
            word = "largest lead" if column == "largest_lead" else "longest run of unanswered points"
            answer = f"In that game ({lines.game(g)}), the {possessive(a)} {word} was {int(getattr(g, column))} and the {possessive(b)} {int(getattr(g, other))}."
        else:
            answer = f"In that game ({lines.game(g)}), the lead changed {int(g.lead_changes)} times and the score was tied {int(g.times_tied)} times."
        return Fact(f"{a} and {b}, {g.date:%Y-%m-%d}", answer, detail, f"game:{g.game_id}", [], [int(g.team), int(g.opp)], None, plan)
    if topic == "comeback":
        pool, column, label = frame[frame.won], "largest_deficit", "deficit overcome"
    elif topic == "blown":
        pool, column, label = frame[~frame.won], "largest_lead", "lead blown"
    elif topic == "largest_lead":
        pool, column, label = frame, "largest_lead", "largest lead"
    elif topic == "lead_changes":
        column = "times_tied" if has(r"times? (?:the (?:score|game) was )?tied|ties\b", low) else "lead_changes"
        pool, label = (frame if named else frame[frame.home]), column.replace("_", " ")
    elif topic == "run":
        pool, column, label = frame, "longest_run", "run of unanswered points"
    else:  # overtimes
        least = 7 if has(r"triple|three overtimes|3ot", low) else 8 if has(r"quadruple|four overtimes|4ot", low) else 6
        pool = frame[(frame.periods >= least) & (frame.home if not named else True)]
        pool = pool.sort_values(["periods", "date"], ascending=[False, True])
        if not len(pool):
            return Fact(f"Games with {least - 4} or more overtimes{where}", f"No game{where} needed {least - 4} or more overtimes in {_label()}.", detail, plan=plan)
        answer = f"{len(pool)} {'game' if len(pool) == 1 else 'games'} needed {least - 4} or more overtimes in {_label()}{where}: " + "; ".join(lines.game(g, f"{int(g.periods) - 4} overtimes") for g in pool.head(10).itertuples()) + "."
        return Fact(f"Games with {least - 4} or more overtimes", answer[0].upper() + answer[1:], detail, "league", [], list(dict.fromkeys(int(t) for t in pool.team.head(10))), None, plan)
    if not len(pool):
        return Fact(label.capitalize(), f"No such game{where} in {_label()}.", detail, plan=plan)
    count_words = (bool(has(r"how many|number of|\bmost\b.*\b(?:comebacks?|wins?|games?|leads?)\b|which teams? (?:had|has|have|blew) the most", low)) or bool(threshold_value and has(r"\bany\b|\bever\b", low))) and topic in ("comeback", "blown")
    if count_words and not q.dates:
        least = threshold_value or 10
        hits = pool[pool[column] >= least]
        counts = hits.groupby("team").size().sort_values(ascending=False)
        if named:
            answer = "; ".join(f"The {lines.team(t)} {'won' if topic == 'comeback' else 'lost'} {count_of(int(counts.get(t, 0)), 'games')}{where} after {'trailing' if topic == 'comeback' else 'leading'} by {least} or more points" for t in named) + f" in {_label()}."
            own = hits.sort_values(column, ascending=False).head(5)
            if len(own):
                answer += " Biggest: " + "; ".join(lines.game(g, f"{label} {int(getattr(g, column))}") for g in own.itertuples()) + "."
            else:
                near = pool.sort_values(column, ascending=False).head(1)
                answer += "".join(f" The biggest was {int(getattr(g, column))}: {lines.game(g)}." for g in near.itertuples())
            return Fact(f"{label.capitalize()} of {least}+", answer, detail, f"team:{named[0]}", [], named, None, plan)
        top = counts.head(8)
        answer = f"The {lines.team(top.index[0])}: {top.iloc[0]} {'wins after trailing' if topic == 'comeback' else 'losses after leading'} by {least} or more points{where}, the most in {_label()}. Next: " + ", ".join(f"{lines.team(t)} {v}" for t, v in top.iloc[1:].items()) + "."
        table = {"columns": ["#", "Team", "Games"], "rows": [[k, lines.team(t), int(v)] for k, (t, v) in enumerate(top.items(), 1)]}
        return Fact(f"{label.capitalize()} of {least}+", answer, detail, "league", [], [int(t) for t in top.index], table, plan)
    low_first = bool(has(LEAST, low)) and topic in ("lead_changes",)
    ordered = pool.sort_values([column, "date"], ascending=[low_first, True])
    top = ordered.head(6)
    first = top.iloc[0]
    tied = ordered[ordered[column] == first[column]]
    lead = "; ".join(lines.game(g, f"{label} {int(getattr(g, column))}") for g in tied.head(4).itertuples())
    answer = f"{lead[0].upper() + lead[1:]}, the {'fewest' if low_first else 'most' if topic in ('lead_changes',) else 'biggest'}{where} in {_label()}."
    rest = [g for g in top.itertuples() if g.Index not in tied.index]
    if rest:
        answer += " Next: " + "; ".join(lines.game(g, f"{int(getattr(g, column))}") for g in rest) + "."
    table = {"columns": ["#", "Team", "Opponent", "Date", "Score", label.capitalize()],
             "rows": [[k, lines.team(g.team), lines.team(g.opp), f"{g.date:%Y-%m-%d}", f"{int(g.points)}-{int(g.opp_points)}", int(getattr(g, column))] for k, g in enumerate(top.itertuples(), 1)]}
    return Fact(f"Games by {label}{where}", answer, detail, f"team:{int(first.team)}" if named else "league", [], list(dict.fromkeys(int(t) for t in top.team)), table, plan)
