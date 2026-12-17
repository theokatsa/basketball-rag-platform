# 4. System design and implementation

## 4.1 Requirements

1. Every number shown must come from the database, not from a language model.
2. An answer must show where its numbers come from (sources) and how they were counted.
3. The system must decline what the data cannot answer (other competitions, awards, the draft, non-statistical
   questions) instead of answering a nearby, easier question.
4. It must work without a language model, with lower quality, so that a missing key or credit never takes the site
   down.
5. It must run on a free database plan and a laptop (8 cores, 7.5 GB RAM, no GPU).

## 4.2 Architecture

```text
Browser (React, TypeScript, Vite)
   |  pages: home, players, teams, games, shot charts, play-by-play, Scout chat, projections
   v
FastAPI back end (Python)
   |-- data pages ------------------------------> response cache (10 min) -> PostgreSQL
   |-- Scout chat:
   |     question -> reader (language model -> StatQuery, or word-matching reader)
   |              -> checks -> calculation (fact engines over in-memory season tables)
   |              -> retrieval of documents (SQL, pgvector, full-text)
   |              -> numbered sources -> writer (language model) -> grounding checks -> confidence
   v
PostgreSQL (Supabase) with pgvector: statistics, documents with embeddings, player vectors, logs
```

| Layer | Technology |
|---|---|
| Front end | React 18, TypeScript, Vite |
| Back end | Python, FastAPI, SQLAlchemy / psycopg2, pandas |
| Database | PostgreSQL on Supabase (free plan) with the pgvector extension |
| Embeddings | `all-MiniLM-L6-v2` through Sentence Transformers (384 dimensions) |
| Language model | `gemini-3.5-flash-lite` through an OpenAI-compatible API (earlier GPT-4o-mini through OpenRouter); the provider is a setting |
| Machine learning | scikit-learn (linear discriminant analysis, ridge regression, k-means, logistic regression) |
| Scaling experiments | faiss, DuckDB, Parquet |

Diagram to add: the architecture above as a figure (Figure 4.1).

## 4.3 From question to answer

The Scout chat answers in the following steps.

1. **Context.** A follow-up ("and at home?", "what about Jokić?") is rewritten into a complete question from the
   conversation. Greek questions are handled by replacing basketball words, not by translation.
2. **Reading.** The language model reads the question into a `StatQuery`: a JSON object that must fit a schema
   (technical record, part 16). It says who is asked about (players or teams by name, or a group: positions, rookies,
   a conference, a roster), which games (home or away, wins or losses, months, last games, opponents, a season and
   kind of games), conditions ("at least 50 games", "40 points in a game"), what to measure (a statistic per game, in
   total, per 36 minutes, a sum, or a ratio of totals) and what to do (rank, value, compare, count, average, sum,
   list). The model may also decline, with a reason from a fixed list (another season or a career, playoffs, awards or
   the draft, not a statistic, not recorded). The model never writes a number.
3. **Checks.** Fixed code checks the query: names against the season's players and teams (by surname, so that
   "Michael Jordan" does not become Michael Porter Jr.), statistics against the metric table. A reply that does not
   fit the schema is sent back once with the error; after a second failure, or with no model, the word-matching
   reader answers.
4. **Calculation.** The executor calculates over the season's tables held in memory, applying the minimums of
   Chapter 3.4. Questions the schema cannot say (single plays, stretches of the season, streaks, shot zones, matchups,
   lineups, similar players) go to specialised fact engines; the model's reading of names, season and follow-up is
   handed to them.
5. **Sources.** The calculated result becomes source [1]; documents found by retrieval (4.4) follow as [2], [3] and
   so on.
6. **Writing.** The language model writes the answer from the numbered sources, citing them. Its instructions ask for
   the number behind every name, the season and team, the whole list a source gives, who came closest when nobody
   reached a mark, one sentence on how it was counted, and a plain verdict where the sources allow a comparison, with
   small differences called small.
7. **Checks of the written answer.** Every number of the answer must appear in a source (rounding allowed, added
   precision not); citations must exist; a number that the sources give to someone else is flagged (4.5).
8. **Confidence.** The answer carries a confidence from 0 to 1 (4.5).

The page shows the query as editable chips (kind, players or teams, which games, conditions, measure, operation,
order, how many): a person can correct a misreading and recalculate without asking the model again.

*Example (2024-25).* "Who averaged the most assists with at least 70 games?" is read as: kind season, players, measure
assists per game, condition games ≥ 70, operation rank, order descending. The executor ranks the qualified players,
and the writer reports the leader with his number, his team and the condition used.

## 4.4 Retrieval

Five retrieval methods were built and compared (Chapter 6.1):

- **keyword**: PostgreSQL full-text search (`ts_rank_cd`, which has no inverse document frequency, so it is weaker
  than BM25);
- **vector**: the nearest document embeddings by cosine distance in pgvector;
- **hybrid**: both, merged by Reciprocal Rank Fusion, score = Σ 1 / (60 + rank);
- **rules**: a planner turns names, teams, ages, thresholds and "best" into SQL filters and rankings, "like X" into a
  search over player vectors, a lookup into the right kind of document, and anything else into hybrid search;
- **planned**: rules plus a router that maps paraphrases to a statistic.

Vector search is exact (every vector compared); an HNSW index was measured (Chapter 6.6) and is not needed at the
current size.

## 4.5 Grounding and confidence

**Grounding.** `grounding.py` reads every number in the written answer and looks for it in the sources. This catches
invented statistics. It does not catch a real number attached to the wrong player, so a second check pairs every
number with the player or team named last before it, in the answer and in the sources, and flags a number the sources
give only to someone else. Small whole numbers (ranks, counts below 10) are not judged, to keep false alarms rare.

**Confidence.** Two readers are asked the same question: the language model's query and the word-matching reader.
When both name the same leader or the same number, they rarely share a mistake. The hand-set values are: model
calculated and readers agree 0.95; model calculated with nothing to compare 0.8; readers disagree 0.6; word-matching
reader calculated 0.5 (0.45 after a fallback); documents only 0.3; declined or asked back 0. The page warns when the
readers disagree, after a fallback, and for answers made from documents only.

## 4.6 Machine-learning components

**Learned player similarity.** Each player is described by 42 features. The training signal needs no labels: a
player's numbers from his odd games and from his even games, and from one season and the next, should be closer to
each other than to anyone else's. Linear discriminant analysis with shrinkage finds the directions in which
differences between players are large relative to the differences between one player's halves; 32 dimensions are
kept (24 for the style-only measure). Similarity is exp(-(d/s)²), scaled so that the median pair of players gets
10%. The model is trained on seasons from 2013-14 on. Archetypes are k-means groups (8) in the learned space.
"Find similar" checks a match on 12 aspects, 5 of them outside the learned model on purpose, and replacements keep to
the same position.

**Next-season projections.** A ridge regression predicts the change of minutes, points, rebounds, assists, true
shooting and Game Score from one season to the next, from this season's numbers, age, the player's level over his
last three seasons, his best season and age crossed with level and era. It was trained on 22 pairs of seasons
(2002-03 → 2003-04 to 2023-24 → 2024-25, about 8,000 player-seasons). Each projection carries an intended 80% range
from the cross-validated errors, separately for players aged 24 or under and the rest.

**Historical comparables.** The ten players of 2000-01 to 2022-23 most like a player at the same age, and the share
of them who later had a star season (All-NBA, All-Star, or the team's best player).

## 4.7 Serving

The data pages are cached for ten minutes, keyed by their whole address (season and kind of games included); when
many ask for the same page at once, one request computes it and the others wait for that answer. Nothing that depends
on who asks (account, chats, activity, chat questions) is cached. Large answers are sent compressed. This cache was
added after the load test (Chapter 6.6).

## 4.8 Evaluation pinning

The database holds three seasons, and on the live site a question that names no season is answered over every
season held. Evaluations, however, must be repeatable: `evaluation/pinning.py` pins every evaluation to the 2024-25
regular season, and the reader's single-season prompt (`reader-1`) is kept byte-identical, so that results of
different dates are comparable. Features that need several seasons are live-only.
