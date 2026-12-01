"""Days and stretches of a season named in a question, for the word-matching reader (live site, 2026-12-01).

    "on March 14, 2025", "14/3/2025", "2025-03-14", "Christmas Day 2024", "in December 2024"
    "between January 1 and February 15", "from November to January", "since March 1", "before the All-Star break"
    "the first half of the season" (before the All-Star break), "after the trade deadline", "opening night",
    "the last week of the season", "on the second night of back-to-backs", "with two days of rest"
    "in the first round", "in the conference finals", "in the Finals" (playoff rounds, from the game id)

A day without a year belongs to the season asked about: August to December in its first year, January to July in
its second. A day with a year names its season itself (rag_service._season_in_words reads it first).
The All-Star break is not stored: it is the longest gap between game days in February, read from the schedule.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

import pandas as pd

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8, "september": 9,
    "october": 10, "november": 11, "december": 12, "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7,
    "aug": 8, "sep": 9, "sept": 9, "oct": 10, "nov": 11, "dec": 12,
}
MONTH_NAMES = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
_FULL = r"january|february|march|april|may|june|july|august|september|october|november|december"
_SHORT = r"jan|feb|mar|apr|jun|jul|aug|sept|sep|oct|nov|dec"
_ANY_MONTH = rf"(?:{_FULL}|(?:{_SHORT})\.?)"
_YEAR = r"(?:,?\s+(?:of\s+|in\s+)?(?P<year>20\d\d))?"
_DAY = r"(?P<day>[0-3]?\d)(?:st|nd|rd|th)?"
# Trade deadlines, from the league's announcements (not in the database).
TRADE_DEADLINES = {"2023-24": date(2024, 2, 8), "2024-25": date(2025, 2, 6), "2025-26": date(2026, 2, 5)}
ROUNDS = [  # playoff rounds, the 8th digit of a playoff game id (0042400401: 2024-25, round 4, series 0, game 1); checked in this order
    (r"conference finals?|(?:east|west)(?:ern)? (?:conference )?finals?|third round", 3),
    (r"(?:nba )?finals?\b(?! mvp)", 4),
    (r"(?:conference )?semi[- ]?finals?|second round", 2),
    (r"first round|opening round|round one|round 1\b", 1),
]


@dataclass
class Mention:
    start: int
    end: int
    month: int
    day: int | None  # None: the whole month
    year: int | None


@dataclass
class When:
    """What a question says about time. days: exact days; start/end: a stretch (inclusive); words: for the answer."""
    days: list[pd.Timestamp] = field(default_factory=list)
    months: set[int] = field(default_factory=set)
    start: pd.Timestamp | None = None
    end: pd.Timestamp | None = None
    rest: int | None = None
    round: int | None = None
    words: list[str] = field(default_factory=list)
    spans: list[tuple[int, int]] = field(default_factory=list)  # the stretches of text read, to blank before numbers are read

    def __bool__(self) -> bool:
        return bool(self.days or self.months or self.start is not None or self.end is not None or self.rest is not None or self.round)


HOLIDAYS = [(r"christmas(?: day)?(?! eve)", (12, 25)), (r"new year'?s eve", (12, 31)), (r"new year'?s(?: day)?", (1, 1)), (r"valentine'?s day", (2, 14))]


def mentions(text: str) -> list[Mention]:
    """Every day or month named, in order, without overlaps."""
    found: list[Mention] = []
    taken: list[tuple[int, int]] = []

    def add(m, month, day, year):
        if any(a < m.end() and m.start() < b for a, b in taken):
            return
        if day is not None:
            try:
                date(year or 2024, month, day)  # 2024: a leap year, so 29 February counts
            except ValueError:
                return
        found.append(Mention(m.start(), m.end(), month, day, year))
        taken.append((m.start(), m.end()))

    for m in re.finditer(r"\b(?P<year>20\d\d)-(?P<month>\d{1,2})-(?P<day>\d{1,2})\b", text):
        add(m, int(m["month"]), int(m["day"]), int(m["year"]))
    for m in re.finditer(r"\b(?P<a>\d{1,2})/(?P<b>\d{1,2})/(?P<year>20\d\d|\d\d)\b", text):
        a, b, year = int(m["a"]), int(m["b"]), int(m["year"]) % 100 + 2000
        month, day = (b, a) if a > 12 else (a, b)  # 14/3/2025 is day first; 3/14/2025 and 3/4/2025 month first
        if 1 <= month <= 12:
            add(m, month, day, year)
    for words, (month, day) in HOLIDAYS:
        for m in re.finditer(rf"\b(?:{words}){_YEAR}\b", text, re.I):
            add(m, month, day, int(m["year"]) if m["year"] else None)
    for m in re.finditer(rf"\b(?P<month>{_ANY_MONTH})\s+{_DAY}(?![\d:%]|-?\s?(?:point|pts|rebound|assist|game|minute))\b{_YEAR}", text, re.I):
        name = m["month"].rstrip(".").lower()
        if name == "may" and not m["month"][0].isupper():
            continue
        add(m, MONTHS[name], int(m["day"]), int(m["year"]) if m["year"] else None)
    for m in re.finditer(rf"\b{_DAY}(?:\s+of)?\s+(?P<month>{_ANY_MONTH})\b{_YEAR}", text, re.I):
        name = m["month"].rstrip(".").lower()
        if name == "may" and not m["month"][0].isupper():
            continue
        if re.match(r"\s*(?:points?|rebounds?|assists?|games?)\b", text[m.end():], re.I):
            continue
        add(m, MONTHS[name], int(m["day"]), int(m["year"]) if m["year"] else None)
    for m in re.finditer(rf"\b(?P<month>{_FULL})\b{_YEAR}", text, re.I):
        name = m["month"].lower()
        if name == "may" and not (m["month"][0].isupper() and (m["year"] or re.search(r"\b(?:in|during|since|from|through|until|before|after)\s+$", text[:m.start()], re.I))):
            continue
        add(m, MONTHS[name], None, int(m["year"]) if m["year"] else None)
    for m in re.finditer(rf"\b(?P<month>{_SHORT})\.?\s+(?P<year>20\d\d)\b", text, re.I):
        add(m, MONTHS[m["month"].lower()], None, int(m["year"]))
    return sorted(found, key=lambda x: x.start)


def year_of(month: int, season: str) -> int:
    """The calendar year of a month in a season ("2024-25": October 2024, March 2025)."""
    first = int(season[:4])
    return first if month >= 8 else first + 1


def season_of(day: date) -> str:
    first = day.year if day.month >= 8 else day.year - 1
    return f"{first}-{(first + 1) % 100:02d}"


def _first_day(m: Mention, season: str) -> pd.Timestamp:
    return pd.Timestamp(m.year or year_of(m.month, season), m.month, m.day or 1)


def _last_day(m: Mention, season: str) -> pd.Timestamp:
    start = _first_day(m, season)
    return start if m.day is not None else start + pd.offsets.MonthEnd(0)


def named_days(text: str) -> list[tuple[date, date]]:
    """Days and months named with a year, as (first day, last day): "March 14, 2025", "December 2024". They name their season."""
    out = []
    for m in mentions(text):
        if m.year:
            first = date(m.year, m.month, m.day or 1)
            out.append((first, first if m.day else (pd.Timestamp(first) + pd.offsets.MonthEnd(0)).date()))
    return out


def _show(day: pd.Timestamp) -> str:
    return f"{day.day} {MONTH_NAMES[day.month - 1]} {day.year}"


def all_star_break(dates: pd.Series) -> tuple[pd.Timestamp, pd.Timestamp] | None:
    """(the last game day before the break, the first one after it): the longest gap between game days in February."""
    days = pd.Series(sorted(pd.to_datetime(dates).dt.normalize().unique()))
    if len(days) < 2:
        return None
    gaps = days.diff()
    february = (days.dt.month == 2) | (days.shift().dt.month == 2)
    gaps = gaps[february & (gaps >= pd.Timedelta(days=3))]
    if gaps.empty:
        return None
    after = gaps.idxmax()
    return days[after - 1], days[after]


def read(text: str, season: str, schedule: pd.Series | None = None) -> When:
    """What the question says about time, inside one season. schedule: the game days of the season's regular season
    (for the All-Star break, opening night and the last week)."""
    low = text.lower()
    out = When()
    found = mentions(text)
    used = out.spans
    used += [(m.start, m.end) for m in found]

    def take(m: re.Match | None) -> bool:
        if m is None:
            return False
        used.append(m.span())
        return True

    # stretches between two days or months
    for a, b in zip(found, found[1:]):
        between = text[a.end:b.start]
        before = text[:a.start]
        if re.fullmatch(r"\s*(?:to|through|thru|until|till|and|-|–)\s*", between, re.I) and (
                re.search(r"\b(?:between|from)\s+(?:the\s+)?$", before, re.I) or re.fullmatch(r"\s*(?:to|through|thru|until|till|-|–)\s*", between, re.I)):
            out.start, out.end = _first_day(a, season), _last_day(b, season)
            if out.end < out.start:  # "from November to January": into the next year
                out.end = _last_day(Mention(0, 0, b.month, b.day, (b.year or out.start.year) + 1), season)
            out.words.append(f"from {_show(out.start)} to {_show(out.end)}")
            used.append((a.start, b.end))
            found = [x for x in found if x is not a and x is not b]
            break
    for m in list(found):
        before = text[max(0, m.start - 20):m.start].lower()
        if re.search(r"\b(?:since|from|starting(?: on| in| from)?|beginning(?: on| in)?)\s+(?:the\s+)?$", before):
            out.start = _first_day(m, season)
            out.words.append(f"since {_show(out.start)}")
        elif re.search(r"\bafter\s+(?:the\s+)?$", before):
            out.start = _last_day(m, season) + pd.Timedelta(days=1)
            out.words.append(f"after {_show(out.start - pd.Timedelta(days=1))}")
        elif re.search(r"\b(?:before|prior to|until|till|up to)\s+(?:the\s+)?$", before):
            out.end = _first_day(m, season) - pd.Timedelta(days=1)
            out.words.append(f"before {_show(out.end + pd.Timedelta(days=1))}")
        elif re.search(r"\b(?:through|thru|by)\s+(?:the\s+)?(?:end of\s+)?$", before):
            out.end = _last_day(m, season)
            out.words.append(f"through {_show(out.end)}")
        elif m.day is None:
            out.months.add(m.month)
            continue
        else:
            out.days.append(_first_day(m, season))
            continue
        found.remove(m)
    if out.days:
        out.words.append("on " + " and ".join(_show(d) for d in out.days))
    if out.months:
        named = [x for x in found if x.day is None]
        years = {x.year for x in named if x.year}
        out.words.append("in " + " and ".join(MONTH_NAMES[m - 1] for m in sorted(out.months, key=lambda m: (m < 8, m))) + (f" {years.pop()}" if len(years) == 1 else ""))

    # named stretches of the season
    games = schedule if schedule is not None and len(schedule) else None
    brk = all_star_break(games) if games is not None else None
    if brk and take(re.search(r"\b(?:after|since|following|post)[- ](?:the\s+)?all[- ]star(?: game| weekend| break)?|\bpost[- ]?all[- ]star\b|\bsecond half of the (?:[\w-]+ )?(?:regular )?season\b|\bafter the break\b", low)):
        out.start = brk[1]
        out.words.append(f"after the All-Star break (from {_show(brk[1])})")
    elif brk and take(re.search(r"\b(?:before|until|prior to|pre)[- ](?:the\s+)?all[- ]star(?: game| weekend| break)?|\bpre[- ]?all[- ]star\b|\bfirst half of the (?:[\w-]+ )?(?:regular )?season\b|\bbefore the break\b", low)):
        out.end = brk[0]
        out.words.append(f"before the All-Star break (until {_show(brk[0])})")
    deadline = TRADE_DEADLINES.get(season)
    if deadline and take(re.search(r"\b(?:after|since|following|post)[- ](?:the\s+)?trade deadline\b", low)):
        out.start = pd.Timestamp(deadline) + pd.Timedelta(days=1)
        out.words.append(f"after the trade deadline ({_show(pd.Timestamp(deadline))})")
    elif deadline and take(re.search(r"\b(?:before|until|prior to|pre)[- ](?:the\s+)?trade deadline\b", low)):
        out.end = pd.Timestamp(deadline)
        out.words.append(f"before the trade deadline ({_show(pd.Timestamp(deadline))})")
    if games is not None:
        first, last = pd.Timestamp(min(games)).normalize(), pd.Timestamp(max(games)).normalize()
        if take(re.search(r"\bopening night\b|\bseason opener\b|\bfirst (?:night|day) of the (?:regular )?season\b", low)):
            out.days = [first]
            out.words.append(f"on opening night ({_show(first)})")
        elif take(re.search(r"\b(?:opening|first) week(?: of the (?:regular )?season)?\b", low)):
            out.start, out.end = first, first + pd.Timedelta(days=6)
            out.words.append(f"in the first week of the season ({_show(first)} to {_show(out.end)})")
        elif take(re.search(r"\b(?:opening|first) month(?: of the (?:regular )?season)?\b", low)):
            out.start, out.end = first, first + pd.Timedelta(days=29)
            out.words.append(f"in the first month of the season (to {_show(out.end)})")
        if take(re.search(r"\b(?:last|final|closing) (?:day|night) of the (?:regular )?season\b", low)):
            out.days = [last]
            out.words.append(f"on the last day of the regular season ({_show(last)})")
        elif take(re.search(r"\b(?:last|final|closing) week(?: of the (?:regular )?season)?\b", low)):
            out.start, out.end = last - pd.Timedelta(days=6), last
            out.words.append(f"in the last week of the regular season ({_show(out.start)} to {_show(last)})")
        elif take(re.search(r"\b(?:last|final|closing) (?:two|2) weeks(?: of the (?:regular )?season)?\b", low)):
            out.start, out.end = last - pd.Timedelta(days=13), last
            out.words.append(f"in the last two weeks of the regular season (from {_show(out.start)})")
        elif take(re.search(r"\b(?:last|final|closing) month(?: of the (?:regular )?season)?\b", low)):
            out.start, out.end = last - pd.Timedelta(days=29), last
            out.words.append(f"in the last month of the regular season (from {_show(out.start)})")

    # rest
    if take(re.search(r"\bback[- ]to[- ]backs?\b|\bb2bs?\b|\b(?:no|zero|0) days? (?:of )?rest\b|\bon no rest\b|\bsecond (?:night|game) of (?:a |the )?back", low)):
        out.rest = 0
        out.words.append("on the second night of back-to-backs")
    elif m := re.search(r"\b(one|two|three|1|2|3)\s+days?\s+(?:of\s+)?rest\b", low):
        out.rest = {"one": 1, "two": 2, "three": 3}.get(m[1], None) or int(m[1])
        out.words.append(f"with {out.rest} day{'s' if out.rest > 1 else ''} of rest")

    # playoff rounds
    for words, number in ROUNDS:
        if take(re.search(rf"\b(?:{words})", low)):
            out.round = number
            out.words.append(ROUND_WORDS[number])
            break
    return out


ROUND_WORDS = {4: "in the Finals", 3: "in the conference finals", 2: "in the second round", 1: "in the first round"}


def round_of(game_id: str) -> int | None:
    """The playoff round of a playoff game id (0042400401: the Finals), else None."""
    game_id = str(game_id)
    return int(game_id[7]) if len(game_id) == 10 and game_id[2] == "4" and game_id[7].isdigit() else None
