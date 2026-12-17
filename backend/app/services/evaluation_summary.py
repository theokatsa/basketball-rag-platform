"""The headline results of the evaluation, read from backend/evaluation/results, for the How it works page.

Nothing is computed here that the evaluation scripts did not already store; numbers on the page and in
docs/vector-and-rag.md come from the same files.
"""

import json
from pathlib import Path
from statistics import mean

RESULTS = Path(__file__).resolve().parents[2] / "evaluation" / "results"
# (files, label, group, headline): the first file found of each row is used. Groups, in the order shown: the held-out
# fourth set (run once, 2026-12-17), the comparison set (2023-24, a season the model saw), the third set (development).
HELD_OUT, COMPARED, DEVELOPMENT = "Fourth set: 138 questions from the web, held out and run once", \
    "Comparison set: 148 questions on 2023-24, a season the model saw in training", "Third set: 246 outside questions, used to develop the readers"
OUTSIDE = [
    (["baseline_web_cautious"], "Language model alone, cautious", HELD_OUT, False),
    (["baseline_web_guess"], "Language model alone, told to guess", HELD_OUT, False),
    (["web_rules"], "Platform, word-matching reader", HELD_OUT, False),
    (["web_llm_gemini", "web_llm"], "Platform, language-model reader", HELD_OUT, True),
    (["baseline_compare_guess_2023-24"], "Language model alone, told to guess", COMPARED, False),
    (["compare_rules"], "Platform, word-matching reader", COMPARED, False),
    (["compare_llm_gemini"], "Platform, language-model reader", COMPARED, True),
    (["external_rules"], "Platform, word-matching reader", DEVELOPMENT, False),
    (["external_llm"], "Platform, GPT-4o-mini reader", DEVELOPMENT, False),
    (["external_llm_gemini"], "Platform, Gemini reader", DEVELOPMENT, False),
]
SIMILARITY = [("12 statistics, Euclidean (before)", "12 averages"), ("42 features, Euclidean", "42 features"), ("learned, 24 dimensions", "learned (used)"), ("learned, style only, 24 dimensions", "learned, style only (used)")]


def _read(name: str):
    path = RESULTS / f"{name}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _outside(data: dict) -> dict:
    rows = data["questions"] if isinstance(data, dict) else data
    answerable = [r for r in rows if r["check"] not in ("decline", "judge")]
    refusals = [r for r in rows if r["check"] == "decline"]
    return {
        "answerable": len(answerable), "correct": sum(bool(r["ok"]) for r in answerable),
        "should_decline": len(refusals), "declined": sum(bool(r["ok"]) for r in refusals),
        "model": data.get("model", "") if isinstance(data, dict) else "",
    }


def summary() -> dict:
    out: dict = {"retrieval": [], "facts": None, "outside": [], "similarity": []}
    if test := _read("test"):
        modes: dict[str, list[float]] = {}
        for r in test["questions"]:
            modes.setdefault(r["mode"], []).append(r["ndcg"])
        out["retrieval"] = [{"method": m, "ndcg": round(mean(v), 3), "questions": len(v)} for m, v in modes.items()]
    if facts := _read("facts_test_final"):
        out["facts"] = {"correct": sum(bool(r["ok"]) for r in facts), "total": len(facts)}
    for names, label, group, headline in OUTSIDE:
        for name in names:
            if data := _read(name):
                out["outside"].append({"label": label, "file": name, "group": group, "headline": headline, **_outside(data)})
                break
    if seasons := _read("similarity_seasons"):  # learned on every season, with the next-season test (part 23)
        methods = seasons["methods"]
        for key, label in (("12 statistics, Euclidean (part 9, before)", "Twelve averages"), ("42 features, Euclidean", "42 features, not learned"),
                           ("learned on 2024-25 only, 24 dimensions (part 9)", "Learned on 2024-25 (before)"), (seasons["chosen"], "Learned on all seasons (used)")):
            if key in methods:
                m = methods[key]
                out["similarity"].append({"method": label, "own_half_first": round(m["odd/even"]["top1"], 3), "later_half_first": round(m["first/second"]["top1"], 3),
                                          "next_season_first": round(m["next season"]["top1"], 3)})
    elif similar := _read("similarity"):
        for key, label in SIMILARITY:
            if key in similar.get("odd/even", {}):
                out["similarity"].append({"method": label, "own_half_first": round(similar["odd/even"][key]["top1"], 3),
                                          "later_half_first": round(similar.get("first/second", {}).get(key, {}).get("top1", 0), 3)})
    return out
