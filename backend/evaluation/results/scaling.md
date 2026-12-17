# Scaling (evaluation/scaling.py, 2026-12-17)

Machine: AMD64 Family 23 Model 104 Stepping 1, AuthenticAMD, Windows 11; faiss 1.16.1, duckdb 2.0.1; one thread.

## A. Vector search: exact against approximate (HNSW, M=32)

Today on the site (pgvector, exact, over the network): ten similar players 56.3 ms, six documents 60.8 ms; a bare round trip to the database takes 57.3 ms.

| Vectors | Count | Exact: ms/query | HNSW ef | HNSW: ms/query | Recall@10 | HNSW build (s) | Exact MB | HNSW MB |
|---|---|---|---|---|---|---|---|---|
| player styles (32) | 1,723 | 0.017 | 32 | 0.024 | 1.000 | 0.07 | 0.2 | 0.7 |
| player styles (32) | 1,723 | 0.017 | 128 | 0.077 | 1.000 | 0.07 | 0.2 | 0.7 |
| player styles (32) | 14,358 | 0.120 | 32 | 0.040 | 0.999 | 0.93 | 1.8 | 5.5 |
| player styles (32) | 14,358 | 0.120 | 128 | 0.213 | 0.999 | 0.93 | 1.8 | 5.5 |
| player styles (32) | 100,000 | 1.940 | 32 | 0.048 | 0.996 | 8.66 | 12.2 | 38.2 |
| player styles (32) | 100,000 | 1.940 | 128 | 0.233 | 1.000 | 8.66 | 12.2 | 38.2 |
| player styles (32) | 1,000,000 | 16.563 | 32 | 0.088 | 0.994 | 132.67 | 122.1 | 381.6 |
| player styles (32) | 1,000,000 | 16.563 | 128 | 0.347 | 0.999 | 132.67 | 122.1 | 381.6 |
| documents (384) | 9,384 | 2.041 | 32 | 0.149 | 0.963 | 1.9 | 13.7 | 16.2 |
| documents (384) | 9,384 | 2.041 | 128 | 0.578 | 0.965 | 1.9 | 13.7 | 16.2 |
| documents (384) | 78,200 | 14.532 | 32 | 0.096 | 0.988 | 19.2 | 114.6 | 134.9 |
| documents (384) | 78,200 | 14.532 | 128 | 0.347 | 0.988 | 19.2 | 114.6 | 134.9 |
| documents (384) | 100,000 | 14.586 | 32 | 0.109 | 0.995 | 22.73 | 146.5 | 172.4 |
| documents (384) | 100,000 | 14.586 | 128 | 0.331 | 1.000 | 22.73 | 146.5 | 172.4 |

Counts: today's vectors; about 25 seasons (today's count / 3 x 25); then larger, by noisy copies.

## B. Statistics queries as the data grows

Box scores on disk: 23 seasons, 6.8 MB of Parquet, 570,070 player-game rows. One-season questions ask about 2022-23.

| Engine | Seasons held | Rows | Question | ms (median) |
|---|---|---|---|---|
| DuckDB (in memory) | 1 | 25,894 | leader (points per game, 58+ games) | 8.89 |
| DuckDB (in memory) | 1 | 25,894 | a player's average | 3.93 |
| DuckDB (in memory) | 1 | 25,894 | top three (total threes) | 7.24 |
| DuckDB (in memory) | 1 | 25,894 | how many reached a mark (25+ ppg) | 6.06 |
| DuckDB (in memory) | 1 | 25,894 | best single seasons (ppg, all seasons held) | 8.89 |
| DuckDB (in memory) | 1 | 25,894 | one player's points per game each season | 4.9 |
| DuckDB (in memory) | 3 | 74,987 | leader (points per game, 58+ games) | 7.59 |
| DuckDB (in memory) | 3 | 74,987 | a player's average | 5.87 |
| DuckDB (in memory) | 3 | 74,987 | top three (total threes) | 6.92 |
| DuckDB (in memory) | 3 | 74,987 | how many reached a mark (25+ ppg) | 6.03 |
| DuckDB (in memory) | 3 | 74,987 | best single seasons (ppg, all seasons held) | 9.73 |
| DuckDB (in memory) | 3 | 74,987 | one player's points per game each season | 5.23 |
| DuckDB (in memory) | 5 | 123,481 | leader (points per game, 58+ games) | 8.69 |
| DuckDB (in memory) | 5 | 123,481 | a player's average | 5.13 |
| DuckDB (in memory) | 5 | 123,481 | top three (total threes) | 7.64 |
| DuckDB (in memory) | 5 | 123,481 | how many reached a mark (25+ ppg) | 9.61 |
| DuckDB (in memory) | 5 | 123,481 | best single seasons (ppg, all seasons held) | 15.04 |
| DuckDB (in memory) | 5 | 123,481 | one player's points per game each season | 6.21 |
| DuckDB (in memory) | 10 | 253,403 | leader (points per game, 58+ games) | 6.7 |
| DuckDB (in memory) | 10 | 253,403 | a player's average | 6.84 |
| DuckDB (in memory) | 10 | 253,403 | top three (total threes) | 7.95 |
| DuckDB (in memory) | 10 | 253,403 | how many reached a mark (25+ ppg) | 6.4 |
| DuckDB (in memory) | 10 | 253,403 | best single seasons (ppg, all seasons held) | 14.78 |
| DuckDB (in memory) | 10 | 253,403 | one player's points per game each season | 5.89 |
| DuckDB (in memory) | 23 | 570,070 | leader (points per game, 58+ games) | 9.65 |
| DuckDB (in memory) | 23 | 570,070 | a player's average | 6.92 |
| DuckDB (in memory) | 23 | 570,070 | top three (total threes) | 7.23 |
| DuckDB (in memory) | 23 | 570,070 | how many reached a mark (25+ ppg) | 9.2 |
| DuckDB (in memory) | 23 | 570,070 | best single seasons (ppg, all seasons held) | 19.06 |
| DuckDB (in memory) | 23 | 570,070 | one player's points per game each season | 6.07 |
| Postgres (Supabase, network) | 3 | 79,358 | leader (points per game, 58+ games) | 73.2 |
| Postgres (Supabase, network) | 3 | 79,358 | a player's average | 56.22 |
| Postgres (Supabase, network) | 3 | 79,358 | top three (total threes) | 73.7 |
| Postgres (Supabase, network) | 3 | 79,358 | how many reached a mark (25+ ppg) | 71.75 |
| Postgres (Supabase, network) | 3 | 79,358 | best single seasons (ppg, all seasons held) | 86.65 |
| Postgres (Supabase, network) | 3 | 79,358 | one player's points per game each season | 56.7 |
