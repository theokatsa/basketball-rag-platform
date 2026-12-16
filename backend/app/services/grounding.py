"""Checks an answer against the evidence it was given, without another language model."""

import re
from functools import lru_cache

from app.services.text_utils import normalize_name

_NUMBER = re.compile(r"(?<![\w.])\d+(?:,\d{3})*(?:\.\d+)?")
_CITATION = re.compile(r"\[(\d+(?:\s*,\s*\d+)*)\]")
_SEASON = re.compile(r"\b\d{4}[-–]\d{2}\b")
# "assists per 36", "per 100 possessions": a unit, not a statistic of anyone's (found 2026-12-16: "36 (Jamal Murray)").
_UNIT = re.compile(r"\bper[- ](?:36|48|100)\b", re.I)
# "The two players have a similarity of 0.74": a number of a pair belongs to no one of them alone.
_PAIR = re.compile(r"\b(?:the two(?: players)?|both(?: players| of them)?|the pair|together)\b")
# "Jaylen Brown and Anthony Edwards ... 95 and 98, respectively": names and numbers in the same order.
_RESPECTIVELY = re.compile(r"(?:[^.!?;]|\.(?=\d))*\brespectively\b(?:[^.!?;]|\.(?=\d))*")


def _plain(value: str) -> str:
    return _UNIT.sub(" per unit ", _SEASON.sub(" ", value))


def _numbers(value: str) -> list[str]:
    return [n.replace(",", "") for n in _NUMBER.findall(_plain(value))]


def citations(answer: str) -> list[int]:
    return sorted({int(n) for group in _CITATION.findall(answer) for n in group.split(",")})


def _supported(number: str, evidence: list[str]) -> bool:
    """Equal, or the evidence rounded to the precision the answer used ("27" for 26.8)."""
    places = len(number.partition(".")[2])
    return any(abs(float(number) - float(e)) <= 0.5 * 10 ** -places + 1e-9 if places < len(e.partition(".")[2]) else float(number) == float(e) for e in evidence)


_NUMBERING = re.compile(r"(?m)^\s*\d+[.)]\s|(?<![\d.])\b\d{1,2}\.\s(?=[A-Z])")  # "1. Jokić", also inside a line


@lru_cache(maxsize=4)
def _patterns(names: tuple[str, ...]) -> list[tuple[str, re.Pattern]]:
    """Full names, and surnames that belong to one name only ("Jokić" for Nikola Jokić)."""
    plain = [(n, normalize_name(n)) for n in names if n]
    last = {}
    for n, p in plain:
        last.setdefault(p.split()[-1], []).append(n)
    out = [(n, re.compile(rf"(?<!\w){re.escape(p)}(?!\w)")) for n, p in plain]
    out += [(owners[0], re.compile(rf"(?<!\w){re.escape(word)}(?!\w)")) for word, owners in last.items() if len(owners) == 1 and len(word) >= 4]
    return out


# "played 65 games for the Denver Nuggets": the team says where he played and does not take over the
# numbers that follow, which are still his (found 2026-12-13: a net rating flagged as the Nuggets').
_AFFILIATION = re.compile(r"(?:\bfor|\bwith|\bof|\bon) the $")


def attributed(text: str, names: tuple[str, ...]) -> list[tuple[str | None, str]]:
    """Each number with the player or team named last before it ("Giannis Antetokounmpo 30.4, Nikola Jokić 29.6").
    A name that only says whom someone plays for ("for the Denver Nuggets") does not become the owner."""
    plain = normalize_name(_plain(text))
    found = [(m, name) for name, rx in _patterns(names) for m in rx.finditer(plain)]
    # A surname inside someone else's full name is not that player: "Anthony" of "Anthony Edwards" is not Cole Anthony.
    found = [(m, name) for m, name in found
             if not any(o.start() <= m.start() and m.end() <= o.end() and o.end() - o.start() > m.end() - m.start() for o, _ in found)]
    spans = [(m.start(), m.end()) for m, _ in found]
    context = [(m.start(), m.end()) for m, _ in found if _AFFILIATION.search(plain[max(0, m.start() - 9):m.start()])]
    inside = lambda at, among: any(a <= at < b for a, b in among)  # noqa: E731
    marks = [(m.start(), 0, name) for m, name in found if not inside(m.start(), context)]
    marks += [(m.start(), 0, None) for m in _PAIR.finditer(plain)]
    marks += [(m.start(), 1, m.group().replace(",", "")) for m in _NUMBER.finditer(plain) if not inside(m.start(), spans)]  # not the 76 of "76ers"
    marks.sort(key=lambda mark: (mark[0], mark[1]))
    paired = {}  # the position of a number -> its owner, in a sentence with "respectively"
    for s in _RESPECTIVELY.finditer(plain):
        who = list(dict.fromkeys(v for at, kind, v in marks if s.start() <= at < s.end() and kind == 0 and v))
        numbers = [at for at, kind, _ in marks if s.start() <= at < s.end() and kind == 1]
        if len(who) >= 2 and len(who) == len(numbers):
            paired.update(zip(numbers, who))
    out, current = [], None
    for at, kind, value in marks:
        if kind == 0:
            current = value
        else:
            out.append((paired.get(at, current), value))
    return out


def lead(text: str, names: tuple[str, ...]) -> tuple[str | None, str | None]:
    """The first player or team named, and the first number given, to compare two answers."""
    pairs = attributed(_NUMBERING.sub(" ", _CITATION.sub(" ", text)), names)
    plain = normalize_name(text)
    found = [(m.start(), name) for name, rx in _patterns(names) for m in [rx.search(plain)] if m]
    return (min(found)[1] if found else None), next((n for _, n in pairs), None)


def misattributed(answer: str, contents: list[str], names: tuple[str, ...]) -> list[str]:
    """A number the sources give to someone else, and never to the one the answer gives it to.

    Only these count: a number found nowhere is "unsupported" instead, and one that a source also
    states without a name, or for the same player or team, is not flagged. Small whole numbers
    (ranks, counts below 10) are left out, since they belong to many people at once.
    """
    if not names:
        return []
    evidence = [pair for content in contents for pair in attributed(content, names)]
    body = _NUMBERING.sub(" ", _CITATION.sub(" ", answer))
    flagged = []
    for owner, number in attributed(body, names):
        if owner is None or ("." not in number and float(number) < 10):
            continue
        holders = {who for who, n in evidence if _supported(number, [n])}
        if holders and owner not in holders and None not in holders:
            flagged.append(f"{number} ({owner})")
    return list(dict.fromkeys(flagged))


def check(answer: str, question: str, contents: list[str], names: tuple[str, ...] = ()) -> dict:
    """Numbers that appear in no source, numbers given to the wrong player or team, and citations that point at no source."""
    body = _CITATION.sub(" ", answer)
    body = re.sub(r"(?m)^\s*\d+[.)]\s", " ", body)  # list numbering
    evidence = _numbers(" ".join(contents))
    asked = _numbers(question)
    used = list(dict.fromkeys(_numbers(body)))
    unsupported = [n for n in used if n not in asked and not _supported(n, evidence)]
    wrong_owner = misattributed(answer, contents, names)
    cited = citations(answer)
    return {
        "numbers": len(used),
        "unsupported_numbers": unsupported,
        "misattributed": wrong_owner,
        "cited": [c for c in cited if 1 <= c <= len(contents)],
        "invalid_citations": [c for c in cited if not 1 <= c <= len(contents)],
        "grounded": not unsupported and not wrong_owner and not [c for c in cited if not 1 <= c <= len(contents)],
    }
