"""The second hand-scored sample: fresh questions answered as the live site answers them (2026-12-17).

    python evaluation/run_live_generation.py --name generation_live_20261217

Unlike run_generation.py, nothing is pinned: every season held, the playoffs, the live-only calculations
(docs 32.7) and the writer of rag_service.SYSTEM_PROMPT. There are no answer keys; the measures are the automatic
checks of every written answer (numbers in a source, the right owner, citations), latency and tokens, and the
sheet results/<name>_to_rate.md for scoring by hand (faithful, complete, clear, 0-2), with every source in full.
"""

import argparse
import hashlib
import json
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from app.db import SessionLocal  # noqa: E402
from app.services import rag_service  # noqa: E402
from app.services.query_embedding_service import warm_up  # noqa: E402
from evaluation.live_sample_questions import LIVE_SAMPLE  # noqa: E402

QUESTIONS = Path(__file__).parent / "live_sample_questions.py"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", default="generation_live")
    args = parser.parse_args()
    sha = hashlib.sha256(QUESTIONS.read_bytes()).hexdigest()
    warm_up()
    records = []
    with SessionLocal() as db:
        for k, q in enumerate(LIVE_SAMPLE, 1):
            started = time.perf_counter()
            try:
                result = rag_service.answer_question(db, q["text"], None, 6)
            except Exception as error:  # noqa: BLE001
                db.rollback()
                result = {"answer": f"ERROR {error}", "provider": "error", "sources": []}
            written = result.get("provider") not in ("calculated", "extractive", "declined", "clarify", "error")
            checks = result.get("checks") or {}
            records.append({
                "id": q["id"], "text": q["text"], "written": written, "provider": result.get("provider"), "model": result.get("model", ""),
                "answer": result.get("answer", ""), "season": (result.get("season") or {}).get("label"), "reader": result.get("reader"),
                "grounded": not checks.get("unsupported_numbers"), "right_owner": not checks.get("misattributed"),
                "cites": bool(checks.get("cited")) and not checks.get("invalid_citations"), "checks": checks,
                "generation_ms": result.get("generation_ms", 0), "tokens": result.get("generation_tokens", 0), "ms": round((time.perf_counter() - started) * 1000),
                "sources": [{"ref": s["ref"], "title": s["title"], "text": s["source_text"]} for s in result.get("sources", [])],
            })
            r = records[-1]
            print(f"[{k}/{len(LIVE_SAMPLE)}] {q['id']} {r['provider']} {r['ms'] / 1000:.1f}s {'written' if written else ''} {'' if r['grounded'] else 'UNGROUNDED'}", flush=True)
    out = [r for r in records if r["written"]]
    share = lambda key: f"{sum(r[key] for r in out)} of {len(out)} ({sum(r[key] for r in out) / len(out):.0%})" if out else "-"  # noqa: E731
    tokens = sum(r["tokens"] for r in out)
    lines = [
        f"Question file live_sample_questions.py sha256: {sha}",
        f"{len(records)} questions answered as the live site does; {len(out)} answers written by {out[0]['model'] if out else '-'}; "
        f"the others: " + ", ".join(f"{p} {sum(1 for r in records if r['provider'] == p)}" for p in sorted({r['provider'] for r in records if not r['written']})),
        "",
        "| Measure | Result |", "|---|---|",
        f"| Every number in a source | {share('grounded')} |",
        f"| No number given to the wrong player or team | {share('right_owner')} |",
        f"| Cites sources, none missing | {share('cites')} |",
        f"| Median writing time | {statistics.median(r['generation_ms'] for r in out) / 1000:.1f} s |" if out else "| Median writing time | - |",
        f"| Median time a question | {statistics.median(r['ms'] for r in records) / 1000:.1f} s |",
        f"| Tokens (prompt + answer) | {tokens} in total, {tokens / max(1, len(out)):.0f} per answer |",
    ]
    report = "\n".join(lines)
    print(report)
    folder = Path(__file__).parent / "results"
    (folder / f"{args.name}.md").write_text(report + "\n", encoding="utf-8")
    (folder / f"{args.name}.json").write_text(json.dumps({"sha256": sha, "records": records}, indent=1, ensure_ascii=False), encoding="utf-8")
    sheet = [f"# Written answers to score by hand ({args.name})", "",
             "Fresh questions, answered as the live site answers them (every season held, the writer of 2026-12-17).",
             "For each: faithful to the sources (0-2), complete for the question (0-2), clear (0-2). Sources are shown in full.", ""]
    for r in records:
        sheet += [f"## {r['id']}. {r['text']}", "", f"Seasons: {r['season']} · answered by: {r['provider']}", "", "Sources:",
                  *[f"- [{s['ref']}] {s['title']}: {s['text']}" for s in r["sources"]], "", f"Answer: {r['answer']}", "",
                  "Faithful: _ Complete: _ Clear: _" + ("" if r["written"] else "   (not written by the model: score it, or leave it out)"), ""]
    (folder / f"{args.name}_to_rate.md").write_text("\n".join(sheet), encoding="utf-8")


if __name__ == "__main__":
    main()
