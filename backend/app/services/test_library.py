"""The Scout page's question library: example questions, and the questions of the used test sets, one by one,
each graded against its answer key the way the evaluation scripts grade it.

Sets offered (all already run once, so they are development data now; see docs/vector-and-rag.md):
  retrieval  evaluation/questions.py           49  key: the right players or teams; graded by the first one named
  facts      evaluation/fact_questions.py      107 key: a number, a leader or a text (run_facts.correct)
  external   evaluation/external_questions.py  246 key as above, or "decline", or "judge" (read it yourself)
The fourth set (evaluation/web_questions.py) is frozen until the final run and is NOT offered: answering its
questions one by one, and fixing what fails, would make it development data too.

Keys are computed on 2024-25 only, as in evaluation/pinning.py. That module pins the whole process when it is
imported, so the views are made here instead, on a connection of their own.
"""

from __future__ import annotations

import re
from contextlib import contextmanager
from functools import lru_cache

from sqlalchemy import create_engine, event, text
from sqlalchemy.pool import NullPool

from app.db import engine
from app.services.text_utils import normalize_name

SEASON = "2024-25"  # the season every test set is about
TABLES = ["player_box_scores", "team_box_scores", "team_period_scores", "player_advanced_stats", "player_season_stats",
          "shot_charts", "player_matchups", "player_pairs", "player_game_logs", "player_stat_vectors", "player_style_vectors", "rag_documents"]
SETS = {
    "retrieval": "Retrieval test (questions.py)",
    "facts": "Factual questions (fact_questions.py)",
    "external": "Questions written by others (external_questions.py)",
}
EXAMPLES = [
    ("Players", ["How many 30-point games did LeBron have?", "Who made the most dunks?", "Who scored the most points in the fourth quarter this season?"]),
    ("Leaders", ["Best corner three shooters", "Who had the most double-doubles?", "Who is the best clutch scorer?"]),
    ("Teams", ["Which team had the best defense?", "What is the Knicks' record on the road?", "Which team scores the most in the fourth quarter?", "Most points by a team in one quarter"]),
    ("Matchups", ["Who guards Stephen Curry best?", "Net rating of Tatum and Brown together"]),
    ("Seasons", ["How has Devin Booker's scoring changed over the years?", "Who scored the most in the 2025 playoffs?", "Did Paul George and Kawhi Leonard ever play together?"]),
    ("Opinions", ["Who is better, Jokic or Embiid?", "Who deserves MVP?", "Who should the Lakers sign?", "Are the Knicks a real contender?"]),
]


@lru_cache(maxsize=1)
def _sets() -> dict[str, list[dict]]:
    from evaluation.external_questions import E
    from evaluation.fact_questions import F
    from evaluation.questions import Q
    return {
        "retrieval": [{"id": q["id"], "text": q["text"], "split": q["split"], "group": q["group"], "check": "lead", "sql": q["sql"]} for q in Q],
        "facts": [{"id": q["id"], "text": q["text"], "split": q["split"], "group": q["page"], "check": q["check"], "sql": q["sql"]} for q in F],
        "external": [{"id": q["id"], "text": q["text"], "split": "test", "group": q["source"], "check": q["check"], "sql": q.get("sql"), "reason": q.get("reason")} for q in E],
    }


def library() -> dict:
    """Everything the page lists; the answer keys stay on the server."""
    return {
        "season": SEASON,
        "examples": [{"group": g, "questions": qs} for g, qs in EXAMPLES],
        "sets": [{"key": key, "title": SETS[key], "questions": [{k: q[k] for k in ("id", "text", "split", "group", "check")} for q in items]} for key, items in _sets().items()],
    }


@lru_cache(maxsize=1)
def _key_engine():
    """Connections that are closed after each use: temporary views live as long as the connection, and one returned
    to the app's pool would make every later query on it read 2024-25 only."""
    from app.db import _connect_by_known_address  # the same fallback for a failed name lookup
    keyed = create_engine(engine.url, poolclass=NullPool)
    event.listen(keyed, "do_connect", _connect_by_known_address)
    return keyed


@contextmanager
def _key_connection():
    """Every season table shows 2024-25 only (temporary views with the tables' names), like evaluation/pinning.py."""
    with _key_engine().connect() as conn:
        for table in TABLES:
            conn.execute(text(f"create temporary view {table} as select * from public.{table} where season = '{SEASON}'"))
        try:
            yield conn
        finally:
            conn.rollback()


def _first_named(answer: str, names: list[str]) -> str | None:
    found = [(m.start(), -len(n), n) for n in names if (m := re.search(rf"(?<!\w){re.escape(normalize_name(n))}(?!\w)", normalize_name(answer)))]
    return min(found)[2] if found else None


def _correct(check: str, answer: str, expected: list[str], names: list[str]) -> bool:
    """evaluation/run_facts.correct, and for a list of keys "lead" means the first one named is any of them."""
    if check == "num":
        want = float(expected[0])
        whole = want == int(want) and "." not in str(expected[0])
        for n in re.findall(r"-?\d+(?:,\d{3})*(?:\.\d+)?", re.sub(r"\b\d{4}[-–]\d{2}\b", " ", answer)):
            if abs(abs(float(n.replace(",", ""))) - abs(want)) <= (0 if whole else 0.06):
                return True
        return False
    if check == "lead":
        return _first_named(answer, names) in expected
    plain = normalize_name(answer).replace("–", "-")
    return all(normalize_name(str(e)) in plain for e in expected)


def grade(set_key: str, question_id: int, answer: str, provider: str) -> dict:
    """The expected answer and whether this answer has it. ok is None for "judge" questions (a person decides)."""
    item = next((q for q in _sets().get(set_key, []) if q["id"] == question_id), None)
    if item is None:
        raise KeyError(f"{set_key} {question_id}")
    declined = provider in ("declined", "clarify")
    if item["check"] == "judge":
        return {"check": "judge", "expected": [], "ok": None, "note": "No key: read the answer and judge it yourself."}
    if item["check"] == "decline":
        return {"check": "decline", "expected": [], "ok": declined, "note": f"Should be declined ({(item.get('reason') or 'outside the data').replace('_', ' ')})."}
    with _key_connection() as conn:
        raw = [str(v) for v in conn.execute(text(item["sql"])).scalars()]
        names = [str(v) for v in conn.execute(text("select p.full_name from players p join player_season_stats s on s.player_id = p.id")).scalars()]
        names += [str(v) for v in conn.execute(text("select full_name from teams")).scalars()]
        expected = raw
        if raw and all(re.fullmatch(r"(?:player|team):\d+", r) for r in raw):  # retrieval keys name entities by id
            players = [int(r.split(":")[1]) for r in raw if r.startswith("player:")]
            teams = [int(r.split(":")[1]) for r in raw if r.startswith("team:")]
            found = {f"player:{i}": n for i, n in conn.execute(text("select id, full_name from players where id = any(:ids)"), {"ids": players})}
            found |= {f"team:{i}": n for i, n in conn.execute(text("select nba_team_id, full_name from teams where nba_team_id = any(:ids)"), {"ids": teams})}
            expected = [found.get(r, r) for r in raw]
    if not expected:
        return {"check": item["check"], "expected": [], "ok": declined or bool(re.search(r"\bno (?:player|team|one)\b|nobody|none", answer, re.I)),
                "note": "The key is empty: the right answer says that nobody qualifies."}
    ok = not declined and _correct(item["check"], answer, expected, names)
    words = {"num": "the number", "lead": "first named: any of", "names": "every one of", "text": "the text"}[item["check"]]
    return {"check": item["check"], "expected": expected[:10], "ok": ok, "note": f"Expected {words} {', '.join(expected[:10])}{' …' if len(expected) > 10 else ''}."}
