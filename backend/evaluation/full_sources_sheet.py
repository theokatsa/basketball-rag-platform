"""Rebuilds a hand-rating sheet of run_generation.py with the sources in full (2026-12-17).

    python -m evaluation.full_sources_sheet generation_external_gemini

run_generation.py kept only the first 600 characters of each source, so a rater could not find a claim that came
from later in a source the writer saw whole. The sources come from the database, not from the language model, so they
are made again here for the same questions (writer off; the reader reads the question again, up to 4 times) and a source is used only
if its title and first 600 characters are exactly the ones kept; otherwise the kept text stays and the answer is
marked. The answers, their order and everything else on the sheet stay as they were.
"""

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from app.db import SessionLocal  # noqa: E402
from app.services import rag_service  # noqa: E402
from sqlalchemy import text  # noqa: E402

from evaluation.pinning import key_connection  # noqa: E402  (importing it pins the evaluation season)

rag_service.OPENROUTER_API_KEY = None  # sources only: the writer is not asked
TRIES = 4


def main():
    name = sys.argv[1]
    folder = Path(__file__).parent / "results"
    sheet_path = folder / f"{name}_to_rate.md"
    sheet = sheet_path.read_text(encoding="utf-8")
    if re.search(r"Faithful: [0-2]", sheet):
        sys.exit("The sheet already has scores; it is not rebuilt.")
    data = json.loads((folder / f"{name}.json").read_text(encoding="utf-8"))
    records = {r["id"]: r for r in data["records"]}
    order = [int(m) for m in re.findall(r"^## (\d+)\. ", sheet, re.M)]
    out = ["# Written answers to score by hand (" + name + ")", "",
           "For each: faithful to the sources (0-2), complete for the question (0-2), clear (0-2).",
           "Sources are shown in full, as the writer saw them (rebuilt by evaluation/full_sources_sheet.py).", ""]
    full = partial = 0
    with SessionLocal() as db, key_connection() as kc:
        for qid in order:
            r = records[qid]
            found = {}  # (title, first 600 characters) -> full text; the model may read a question differently, so up to 4 tries
            for _ in range(TRIES):
                again = rag_service.answer_question(db, r["text"], None, 6, reader=data.get("reader") or "llm")
                for f in again.get("sources", []):
                    found.setdefault((f["title"], f["source_text"][:600]), f["source_text"])
                if all((s["title"], s["text"]) in found for s in r["sources"]):
                    break
            for s in r["sources"]:  # a stored document (a player's season, a team's season) is found by its title too
                if (s["title"], s["text"]) not in found:
                    for content in kc.execute(text("select content from rag_documents where title = :t"), {"t": s["title"]}).scalars():
                        found.setdefault((s["title"], content[:600]), content)
            lines, all_full = [], True
            for s in r["sources"]:
                text_ = s["text"] if len(s["text"]) < 600 else found.get((s["title"], s["text"]))  # under 600 characters: never cut
                if text_ is not None:
                    lines.append(f"- [{s['ref']}] {s['title']}: {text_}")
                else:
                    all_full = False
                    lines.append(f"- [{s['ref']}] {s['title']}: {s['text']}" + (" [...cut short]" if len(s["text"]) >= 600 else ""))
            full += all_full
            partial += not all_full
            out += [f"## {qid}. {r['text']}", "", "Sources:", *lines, "", f"Answer: {r['answer']}", "",
                    "Faithful: _ Complete: _ Clear: _" + ("" if all_full else "   (a source could not be rebuilt: judge only what is shown)"), ""]
            print(qid, "full" if all_full else "PARTIAL", flush=True)
    sheet_path.write_text("\n".join(out), encoding="utf-8")
    print(f"{full} answers with every source in full, {partial} with a source cut short")


if __name__ == "__main__":
    main()
