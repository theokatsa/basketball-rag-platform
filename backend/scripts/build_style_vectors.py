"""Store the style vectors of every season again, after the similarity model was retrained.

    python scripts/build_style_vectors.py                 every season (SEASONS)
    python scripts/build_style_vectors.py --season 2025-26

The same rows as scripts/build_rag_index.py writes to player_style_vectors, without rebuilding
documents or embeddings: features, the learned vectors and the archetype, one row per player-season.
"""

import argparse
import gc
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from psycopg2.extras import execute_values  # noqa: E402

from app.core.scope import SEASONS, use_scope  # noqa: E402
from app.db import SessionLocal, engine  # noqa: E402
from app.services import cache  # noqa: E402
from app.services.similarity_service import rows_for_index  # noqa: E402
from app.services.style_model import load_model  # noqa: E402


def compute(season: str) -> list[tuple]:
    started = time.perf_counter()
    with use_scope(season), SessionLocal() as db:
        styles = rows_for_index(db)
    print(f"{season}: {len(styles)} players, {sum(1 for r in styles if r[1])} qualified, {time.perf_counter() - started:.0f}s")
    cache._store.clear()
    gc.collect()
    return styles


def dimensions(cursor, column: str) -> int:
    cursor.execute("select atttypmod from pg_attribute where attrelid = 'player_style_vectors'::regclass and attname = %s", (column,))
    return int(cursor.fetchone()[0])


def store(found: dict[str, list[tuple]]) -> None:
    """One transaction: readers see the old vectors or the new ones. A model with another number of
    dimensions changes the columns (and their HNSW indexes) in the same transaction."""
    model = load_model()
    size = {"overall": model["overall"].shape[1], "style": model["style"].shape[1]}
    with engine.begin() as conn, conn.connection.cursor() as cursor:
        cursor.execute("set local statement_timeout = 0")
        resize = [c for c in size if dimensions(cursor, c) != size[c]]
        cursor.execute("delete from player_style_vectors where season = any(%s)", (list(found),))
        if resize:
            cursor.execute("select count(*) from player_style_vectors")
            if cursor.fetchone()[0]:
                raise SystemExit("Other seasons still hold vectors of the old size: build every season at once.")
            for column in resize:
                cursor.execute(f"drop index if exists player_style_vectors_{column}")
                cursor.execute(f"alter table player_style_vectors alter column {column} type vector({size[column]})")
                print(f"{column}: now {size[column]} dimensions")
        for season, styles in found.items():
            execute_values(
                cursor, "insert into player_style_vectors (player_id, season, qualified, features, overall, style, archetype) values %s",
                [(p, season, q, json.dumps(f), o, s, a) for p, q, f, o, s, a in styles], template="(%s,%s,%s,%s::jsonb,%s::vector,%s::vector,%s)", page_size=200,
            )
        for column in resize:
            cursor.execute(f"create index player_style_vectors_{column} on player_style_vectors using hnsw ({column} vector_l2_ops)")
    print(f"stored {sum(len(v) for v in found.values())} player-seasons")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Store the style vectors again")
    parser.add_argument("--season", choices=SEASONS)
    chosen = parser.parse_args().season
    store({season: compute(season) for season in ([chosen] if chosen else sorted(SEASONS))})
