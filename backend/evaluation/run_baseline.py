"""The baseline: the language model alone, with no database, on the same questions as the platform.

    python -m evaluation.run_baseline --set external                     the third set
    python -m evaluation.run_baseline --set external --mode guess        it must give its best guess
    python -m evaluation.run_baseline --set external --limit 5           a first look
    python -m evaluation.run_baseline --season 2023-24                   a season the model saw in training

The model (GEMINI_MODEL or OPENROUTER_MODEL, whichever LLM_PROVIDER picks) gets each question with one
system prompt and nothing else: no rows, no retrieval, no web search. It answers from what it learned in
training, or declines by starting with "I can't answer". Two modes: cautious (it may decline when it is not
sure) and guess (it must give its best guess and may decline only a question statistics cannot answer). The answer is graded by run_external.grade, the
same grading as the platform's runs, so the numbers can be put side by side.

Each answer is kept in results/baseline_cache.jsonl (keyed by model, prompt version and question), so a
run can be repeated exactly without asking the model again.
"""

import argparse
import hashlib
import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import httpx  # noqa: E402

from app.core.config import (LLM_EXTRA, LLM_HEADERS, LLM_TIMEOUT_SECONDS, OPENROUTER_API_KEY,  # noqa: E402
                             OPENROUTER_BASE_URL, OPENROUTER_MODEL)
from evaluation.pinning import SEASON, key_connection, keys  # noqa: E402
from evaluation.run_external import SETS, grade  # noqa: E402

DECLINE = "I can't answer"
PROMPTS = {"cautious": ("baseline-1", f"""You answer questions about NBA statistics. Unless a question names another season, it is about the \
{{season}} NBA regular season (October {{start}} to April {{end}}).
Answer from your own knowledge in one to three sentences. Name the players or teams and give the numbers asked for.
If you do not know the answer reliably, or the question cannot be answered with NBA statistics (an opinion, the \
future, something that is not recorded), start your reply with "{DECLINE}:" and give the reason in one sentence."""),
           "guess": ("baseline-1-guess", f"""You answer questions about NBA statistics. Unless a question names another \
season, it is about the {{season}} NBA regular season (October {{start}} to April {{end}}), which has finished.
Answer from your own knowledge in one to three sentences. Name the players or teams and give the numbers asked for.
Always give your best answer, even when you are not sure of it. Only if the question cannot be answered with NBA \
statistics at all (an opinion, the future, something that is not recorded), start your reply with "{DECLINE}:" and \
give the reason in one sentence.""")}
PROMPT_VERSION, SYSTEM_PROMPT = PROMPTS["cautious"]

CACHE = Path(__file__).parent / "results" / "baseline_cache.jsonl"


def load_cache() -> dict[str, dict]:
    if not CACHE.exists():
        return {}
    return {item["key"]: item for item in map(json.loads, filter(str.strip, CACHE.read_text(encoding="utf-8").splitlines()))}


def ask(question: str, cache: dict[str, dict]) -> dict:
    key = json.dumps([OPENROUTER_MODEL, PROMPT_VERSION, question.strip()], ensure_ascii=False)
    if key in cache:
        return {**cache[key], "cached": True}
    started = time.perf_counter()
    for attempt in range(4):
        try:
            response = httpx.post(
                f"{OPENROUTER_BASE_URL}/chat/completions",
                headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}", **LLM_HEADERS},
                json={"model": OPENROUTER_MODEL, "temperature": 0, "max_tokens": 800, **LLM_EXTRA,
                      "messages": [{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": question}]},
                timeout=LLM_TIMEOUT_SECONDS,
            )
        except httpx.HTTPError as error:
            text, tokens = f"ERROR {error}", 0
        else:
            if response.status_code == 200:
                data = response.json()
                usage = data.get("usage") or {}
                text = (data["choices"][0]["message"].get("content") or "").strip()
                tokens = int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)
                break
            text, tokens = f"ERROR {response.status_code} {response.text[:200]}", 0
            if response.status_code not in (429, 500, 502, 503, 504):
                break
        time.sleep(5 * (attempt + 1))  # rate limit or a busy server: wait and try again
    item = {"key": key, "answer": text, "tokens": tokens, "ms": round((time.perf_counter() - started) * 1000)}
    if not text.startswith("ERROR"):  # errors are not kept, so a rerun asks again
        with CACHE.open("a", encoding="utf-8") as f:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")
        cache[key] = item
    return {**item, "cached": False}


def provider(answer: str) -> str:
    if answer.startswith("ERROR"):
        return "error"
    return "declined" if answer.lstrip("*\"' ").lower().startswith(DECLINE.lower()) else "llm"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", choices=list(SETS), default="external")
    parser.add_argument("--name")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--mode", choices=list(PROMPTS), default="cautious")
    parser.add_argument("--season", default=SEASON)
    args = parser.parse_args()
    global PROMPT_VERSION, SYSTEM_PROMPT
    PROMPT_VERSION, SYSTEM_PROMPT = PROMPTS[args.mode]
    start = int(args.season[:4])
    SYSTEM_PROMPT = SYSTEM_PROMPT.format(season=args.season, start=start, end=start + 1)
    if args.season != SEASON:  # a separate cache entry for every other season
        PROMPT_VERSION += f"@{args.season}"
    if not OPENROUTER_API_KEY:
        sys.exit("The baseline needs an API key (GEMINI_API_KEY or OPENROUTER_API_KEY).")
    filename, variable, sources = SETS[args.set]
    questions = getattr(__import__(f"evaluation.{filename[:-3]}", fromlist=[variable]), variable)[:args.limit]
    digest = hashlib.sha256((Path(__file__).parent / filename).read_bytes()).hexdigest()
    name = args.name or f"baseline_{args.set}_{args.mode}" + ("" if args.season == SEASON else f"_{args.season}")
    cache = load_cache()
    records = []
    with key_connection(args.season) as kc:  # keys on 2024-25 only (pinning.py)
        names = keys(kc, "select p.full_name from players p join player_season_stats s on s.player_id = p.id") + keys(kc, "select full_name from teams")
        for n, q in enumerate(questions, 1):
            expected = keys(kc, q["sql"]) if q["sql"] else []
            if args.season != SEASON and expected == ["None"]:  # an average over nobody (no triple-double in 2023-24): nobody qualifies
                expected = []
            got = ask(q["text"], cache)
            result = {"provider": provider(got["answer"]), "answer": got["answer"]}
            ok = grade(q, result, expected, names)
            records.append({**{k: q[k] for k in ("id", "source", "ref", "text", "check", "reason")}, "expected": expected, "ok": ok,
                            "outcome": {"declined": "declined", "error": "error"}.get(result["provider"], "answered"),
                            "answer": got["answer"], "tokens": got["tokens"], "ms": got["ms"], "cached": got["cached"]})
            print(f"{n}/{len(questions)} {q['id']} {'ok' if ok else '--' if ok is False else '..'} {got['answer'][:90]!r}", flush=True)

    def share(rows):
        return f"{sum(bool(r['ok']) for r in rows)} of {len(rows)} ({sum(bool(r['ok']) for r in rows) / len(rows):.0%})" if rows else "-"

    answerable = [r for r in records if r["check"] not in ("decline", "judge")]
    refusals = [r for r in records if r["check"] == "decline"]
    judged = [r for r in records if r["check"] == "judge"]
    tokens = sum(r["tokens"] for r in records)
    lines = [
        f"Question file {filename} sha256: {digest}",
        f"{len(records)} questions, season {args.season}, the language model alone ({OPENROUTER_MODEL}, prompt {PROMPT_VERSION}), no database, "
        f"median {statistics.median(r['ms'] for r in records):.0f} ms, {tokens} tokens",
        "",
        "| Source | Answerable: correct | Should decline: declined | Answerable: declined |",
        "|---|---|---|---|",
    ]
    for s in sources + ["all"]:
        pick = (lambda rows: [r for r in rows if s == "all" or r["source"] == s])
        lines.append(f"| {s} | {share(pick(answerable))} | {share(pick(refusals))} | {sum(r['outcome'] == 'declined' for r in pick(answerable))} |")
    lines += ["", "Should decline, by reason (declined of all):", "", "| Reason | Declined |", "|---|---|"]
    by_reason = defaultdict(list)
    for r in refusals:
        by_reason[r["reason"] or "-"].append(r)
    lines += [f"| {k} | {share(v)} |" for k, v in sorted(by_reason.items())]
    lines += ["", "Answerable questions by kind of check:", "", "| Check | Correct |", "|---|---|"]
    by_check = defaultdict(list)
    for r in answerable:
        by_check["nobody qualifies" if not r["expected"] else r["check"]].append(r)
    lines += [f"| {k} | {share(v)} |" for k, v in by_check.items()]
    lines += ["", f"Outcomes of all questions: {dict(Counter(r['outcome'] for r in records))}", "", "Wrong answers:", ""]
    lines += [f"- {r['id']} ({r['source']}) {r['text']} | expected {r['expected'][:5] or 'nobody'} | got [{r['outcome']}] {r['answer'][:160]!r}" for r in answerable if not r["ok"]]
    report = "\n".join(lines)
    print("\n" + report)

    out = Path(__file__).parent / "results"
    (out / f"{name}.md").write_text(report + "\n", encoding="utf-8")
    (out / f"{name}.json").write_text(json.dumps({"sha256": digest, "set": args.set, "season": args.season, "model": OPENROUTER_MODEL, "prompt": PROMPT_VERSION,
                                                  "system_prompt": SYSTEM_PROMPT, "questions": records}, indent=1, ensure_ascii=False), encoding="utf-8")
    if judged:
        reading = [f"# Questions to judge by hand ({name})", ""]
        for r in judged:
            reading += [f"## {r['id']}. {r['text']}", "", f"Outcome: {r['outcome']}", "", r["answer"], ""]
        (out / f"{name}_to_read.md").write_text("\n".join(reading), encoding="utf-8")


if __name__ == "__main__":
    main()
