"""The live site's development questions (evaluation/live_questions.py), asked as the chat page asks them.

    python evaluation/run_live.py            results/live_dev.md and .json

Several seasons (nothing is pinned), the word-matching reader, no writer: no language model is called, so the run is
free and the same every time. Conversations carry the memos of their earlier turns (conversation.py).
"""

import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from app.db import SessionLocal  # noqa: E402
from app.services import rag_service  # noqa: E402
from evaluation.live_questions import CHATS, LIVE  # noqa: E402


def ask(db, question: str, memory: list[dict], previous: str | None) -> dict:
    try:
        return rag_service.answer_question(db, question, None, 6, previous=previous, reader="rules", history=[m["understood"] for m in memory][-4:], memory=list(memory))
    except Exception as error:  # a crash is a wrong answer
        db.rollback()
        return {"answer": f"ERROR {type(error).__name__}: {error}", "provider": "error"}


def main():
    records = []
    with SessionLocal() as db, rag_service.without_writing():
        for number, text, expected, key in LIVE:
            started = time.perf_counter()
            result = ask(db, text, [], None)
            records.append({"id": number, "text": text, "expected": expected, "key": key, "ok": all(e in result["answer"] for e in expected),
                            "answer": result["answer"], "understood": result.get("understood", ""), "ms": round((time.perf_counter() - started) * 1000)})
        for name, turns, key in CHATS:
            memory, previous = [], None
            for k, (text, expected) in enumerate(turns, 1):
                started = time.perf_counter()
                result = ask(db, text, memory, previous)
                if result.get("memo"):
                    memory.append(result["memo"])
                previous = result.get("understood") or text
                records.append({"id": f"{name}.{k}", "text": text, "expected": expected, "key": key, "ok": all(e in result["answer"] for e in expected),
                                "answer": result["answer"], "understood": result.get("understood", ""), "ms": round((time.perf_counter() - started) * 1000)})
    passed = sum(r["ok"] for r in records)
    lines = [f"Live development questions: {passed} of {len(records)} pass ({len(LIVE)} questions, {sum(len(t) for _, t, _ in CHATS)} turns in {len(CHATS)} conversations).",
             "A development set: the system was changed until these passed (evaluation/live_questions.py).", ""]
    lines += [f"- {'ok  ' if r['ok'] else 'FAIL'} {r['id']}. {r['text']}" + ("" if r["ok"] else f"\n      expected {r['expected']}\n      understood {r['understood']!r}\n      got {r['answer'][:300]!r}") for r in records]
    report = "\n".join(lines)
    print(report)
    out = Path(__file__).parent / "results"
    (out / "live_dev.md").write_text(report + "\n", encoding="utf-8")
    (out / "live_dev.json").write_text(json.dumps(records, indent=1, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
