"""Does the design hold when the data grows? Two measurements, written to results/scaling.md and .json.

    ..\\.venv\\Scripts\\python.exe -m evaluation.scaling            (the project's .venv: faiss, duckdb, pyarrow)

A. Vector search. Today every similar-player and document search is exact (pgvector without an index:
   every vector is compared). Here exact search (faiss IndexFlatL2, the same arithmetic) is set against an
   approximate index (faiss HNSW) as the number of vectors grows: time per query, the index's size, and
   recall@10 (the share of the exact ten nearest that the approximate search also returns).
   The first size is the real vectors from the database (player_style_vectors.overall, 32 numbers;
   rag_documents.embedding, 384 numbers). Larger sizes are those real vectors with a little noise added
   (5% of each number's spread), so they keep the shape of real data; they are not new players or documents.
   Queries are 200 more such noisy copies, so a query is never exactly one of the stored vectors.

B. Statistics queries. The kinds of question in the comparison set (a leader, a player's average, a top
   three, how many reached a mark) and two across seasons, run in DuckDB on the box scores of the last
   1, 3, 5, 10 and 23 seasons of data/history (2000-01 to 2022-23, kept on disk, not in Supabase). Each
   one-season question asks about the latest season, as the chat does, while the table holds all N.
   The same one-season questions on Supabase Postgres (three seasons, over the network) are the reference.

Times are medians of repeated runs on the thesis laptop (7.5 GB RAM, no GPU), with the site running.
"""

import json
import platform
import statistics
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

import duckdb  # noqa: E402
import faiss  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db import engine  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
HISTORY = ROOT / "data" / "history" / "games"
OUT = Path(__file__).parent / "results"
RNG = np.random.default_rng(20261217)
QUERIES = 200


def timed(fn, repeat: int) -> float:
    """Median milliseconds of repeat runs (one warm-up run first)."""
    fn()
    runs = []
    for _ in range(repeat):
        start = time.perf_counter()
        fn()
        runs.append((time.perf_counter() - start) * 1000)
    return statistics.median(runs)


def parse_vector(v) -> list[float]:
    return json.loads(v) if isinstance(v, str) else list(v)


# ------------------------------------------------------------------ A. vectors

def grow(base: np.ndarray, n: int) -> np.ndarray:
    """n vectors: the real ones first, then noisy copies of randomly chosen real ones."""
    if n <= len(base):
        return base[:n].copy()
    spread = base.std(axis=0, keepdims=True) * 0.05
    extra = base[RNG.integers(0, len(base), n - len(base))] + RNG.normal(size=(n - len(base), base.shape[1])).astype("float32") * spread
    return np.vstack([base, extra.astype("float32")])


def vector_rows(name: str, base: np.ndarray, sizes: list[int]) -> list[dict]:
    spread = base.std(axis=0, keepdims=True) * 0.05
    queries = (base[RNG.integers(0, len(base), QUERIES)] + RNG.normal(size=(QUERIES, base.shape[1])).astype("float32") * spread).astype("float32")
    rows = []
    for n in sizes:
        data = grow(base, n)
        flat = faiss.IndexFlatL2(data.shape[1])
        flat.add(data)
        _, truth = flat.search(queries, 10)
        exact_ms = timed(lambda: [flat.search(queries[i:i + 1], 10) for i in range(QUERIES)], 3) / QUERIES
        start = time.perf_counter()
        hnsw = faiss.IndexHNSWFlat(data.shape[1], 32)
        hnsw.hnsw.efConstruction = 80
        hnsw.add(data)
        build_s = time.perf_counter() - start
        for ef in (32, 128):
            hnsw.hnsw.efSearch = ef
            _, found = hnsw.search(queries, 10)
            recall = float(np.mean([len(set(found[i]) & set(truth[i])) / 10 for i in range(QUERIES)]))
            ms = timed(lambda: [hnsw.search(queries[i:i + 1], 10) for i in range(QUERIES)], 3) / QUERIES
            rows.append({"vectors": name, "n": n, "dims": data.shape[1], "exact_ms": round(exact_ms, 4), "hnsw_ef": ef, "hnsw_ms": round(ms, 4),
                         "recall_at_10": round(recall, 4), "hnsw_build_s": round(build_s, 2),
                         "exact_mb": round(data.nbytes / 2**20, 1), "hnsw_mb": round(faiss.serialize_index(hnsw).nbytes / 2**20, 1)})
            print(rows[-1], flush=True)
        del flat, hnsw, data
    return rows


def pgvector_reference(conn) -> dict:
    """The site's own exact search today: ten nearest players by style, in Postgres over the network."""
    target = conn.execute(text("select overall::text from player_style_vectors limit 1")).scalar()
    sql = text("select player_id from player_style_vectors order by overall <-> cast(:v as vector) limit 10")
    docs = conn.execute(text("select embedding::text from rag_documents where embedding is not null limit 1")).scalar()
    sql_docs = text("select id from rag_documents order by embedding <=> cast(:v as vector) limit 6")
    return {"style_ms": round(timed(lambda: conn.execute(sql, {"v": target}).all(), 15), 1),
            "documents_ms": round(timed(lambda: conn.execute(sql_docs, {"v": docs}).all(), 15), 1),
            "round_trip_ms": round(timed(lambda: conn.execute(text("select 1")).all(), 15), 1)}


# ------------------------------------------------------------------ B. statistics queries

PLAYERS = """select player_id, season, count(*) gp, avg(points) ppg, avg(reb) rpg, avg(ast) apg, sum(points) pts, sum(tpm) tpm
             from box where minutes > 0 {where} group by player_id, season"""
ONE_SEASON = {
    "leader (points per game, 58+ games)": "select player_id from ({p}) s where gp >= 58 order by ppg desc limit 1",
    "a player's average": "select ppg from ({p}) s where player_id = {pid}",
    "top three (total threes)": "select player_id from ({p}) s order by tpm desc limit 3",
    "how many reached a mark (25+ ppg)": "select count(*) from ({p}) s where gp >= 58 and ppg >= 25",
}
ACROSS = {
    "best single seasons (ppg, all seasons held)": "select player_id, season from ({p}) s where gp >= 58 order by ppg desc limit 10",
    "one player's points per game each season": "select season, ppg from ({p}) s where player_id = {pid} order by season",
}


def statistics_rows(conn) -> tuple[list[dict], dict]:
    files = sorted(HISTORY.glob("*_box.parquet"))
    latest = files[-1].name[:7]
    db = duckdb.connect()
    rows = []
    for n in (1, 3, 5, 10, len(files)):
        chosen = files[-n:]
        db.execute("drop table if exists box")
        db.execute("create table box as " + " union all ".join(f"select *, '{f.name[:7]}' as season from read_parquet('{f.as_posix()}')" for f in chosen))
        count = db.execute("select count(*) from box").fetchone()[0]
        pid = db.execute(f"select player_id from box where season = '{latest}' group by 1 order by sum(points) desc limit 1").fetchone()[0]
        for label, sql in ONE_SEASON.items():
            q = sql.format(p=PLAYERS.format(where=f"and season = '{latest}'"), pid=pid)
            rows.append({"engine": "DuckDB (in memory)", "seasons": n, "rows": count, "question": label, "ms": round(timed(lambda: db.execute(q).fetchall(), 20), 2)})
        for label, sql in ACROSS.items():
            q = sql.format(p=PLAYERS.format(where=""), pid=pid)
            rows.append({"engine": "DuckDB (in memory)", "seasons": n, "rows": count, "question": label, "ms": round(timed(lambda: db.execute(q).fetchall(), 20), 2)})
        print(n, "seasons", count, "rows", flush=True)
    # The reference: Postgres (Supabase), three seasons, the same one-season questions on 2024-25.
    pg_box = """select player_id, season, count(*) gp, avg(points) ppg, avg(reb) rpg, avg(ast) apg, sum(points) pts, sum(tpm) tpm
                from player_box_scores where minutes > 0 {where} group by player_id, season"""
    count = conn.execute(text("select count(*) from player_box_scores")).scalar()
    seasons = conn.execute(text("select count(distinct season) from player_box_scores")).scalar()
    pid = conn.execute(text("select player_id from player_box_scores where season = '2024-25' group by 1 order by sum(points) desc limit 1")).scalar()
    for label, sql in ONE_SEASON.items():
        q = text(sql.format(p=pg_box.format(where="and season = '2024-25'"), pid=pid))
        rows.append({"engine": "Postgres (Supabase, network)", "seasons": seasons, "rows": count, "question": label, "ms": round(timed(lambda: conn.execute(q).all(), 10), 2)})
    for label, sql in ACROSS.items():
        q = text(sql.format(p=pg_box.format(where=""), pid=pid))
        rows.append({"engine": "Postgres (Supabase, network)", "seasons": seasons, "rows": count, "question": label, "ms": round(timed(lambda: conn.execute(q).all(), 10), 2)})
    sizes = {f.name[:7]: f.stat().st_size for f in files}
    return rows, {"latest": latest, "seasons_on_disk": len(files), "box_mb_on_disk": round(sum(sizes.values()) / 2**20, 1),
                  "box_rows_all": db.execute("select count(*) from box").fetchone()[0]}


def main():
    faiss.omp_set_num_threads(1)  # one query at a time, as a web request makes it
    with engine.connect() as conn:
        style = np.array([parse_vector(v) for v in conn.execute(text("select overall::text from player_style_vectors")).scalars()], dtype="float32")
        docs = np.array([parse_vector(v) for v in conn.execute(text("select embedding::text from rag_documents where embedding is not null")).scalars()], dtype="float32")
        reference = pgvector_reference(conn)
        print("pgvector today:", reference, flush=True)
        stats, about = statistics_rows(conn)
    per_season_style, per_season_docs = len(style) / 3, len(docs) / 3
    vectors = vector_rows("player styles", style, [len(style), int(per_season_style * 25), 100_000, 1_000_000])
    vectors += vector_rows("documents", docs, [len(docs), int(per_season_docs * 25), 100_000])

    lines = [f"# Scaling (evaluation/scaling.py, {time.strftime('%Y-%m-%d')})", "",
             f"Machine: {platform.processor() or platform.machine()}, {platform.system()} {platform.release()}; faiss {faiss.__version__}, duckdb {duckdb.__version__}; one thread.", "",
             "## A. Vector search: exact against approximate (HNSW, M=32)", "",
             f"Today on the site (pgvector, exact, over the network): ten similar players {reference['style_ms']} ms, six documents {reference['documents_ms']} ms; "
             f"a bare round trip to the database takes {reference['round_trip_ms']} ms.", "",
             "| Vectors | Count | Exact: ms/query | HNSW ef | HNSW: ms/query | Recall@10 | HNSW build (s) | Exact MB | HNSW MB |", "|---|---|---|---|---|---|---|---|---|"]
    lines += [f"| {r['vectors']} ({r['dims']}) | {r['n']:,} | {r['exact_ms']:.3f} | {r['hnsw_ef']} | {r['hnsw_ms']:.3f} | {r['recall_at_10']:.3f} | {r['hnsw_build_s']} | {r['exact_mb']} | {r['hnsw_mb']} |" for r in vectors]
    lines += ["", f"Counts: today's vectors; about 25 seasons (today's count / 3 x 25); then larger, by noisy copies.", "",
              "## B. Statistics queries as the data grows", "",
              f"Box scores on disk: {about['seasons_on_disk']} seasons, {about['box_mb_on_disk']} MB of Parquet, {about['box_rows_all']:,} player-game rows. One-season questions ask about {about['latest']}.", "",
              "| Engine | Seasons held | Rows | Question | ms (median) |", "|---|---|---|---|---|"]
    lines += [f"| {r['engine']} | {r['seasons']} | {r['rows']:,} | {r['question']} | {r['ms']} |" for r in stats]
    report = "\n".join(lines) + "\n"
    print("\n" + report)
    (OUT / "scaling.md").write_text(report, encoding="utf-8")
    (OUT / "scaling.json").write_text(json.dumps({"pgvector": reference, "vectors": vectors, "statistics": stats, "about": about}, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
