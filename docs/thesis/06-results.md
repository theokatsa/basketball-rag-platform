# 6. Results

Numbers are from the result files in `backend/evaluation/results/`; the technical record (`docs/vector-and-rag.md`)
gives the part where each is described in full.

## 6.1 Retrieval (RQ1)

Test split of the retrieval set, top 6 results (part 4):

| Method | P@6 | R@6 | MRR | nDCG@6 | 95% interval of nDCG |
|---|---|---|---|---|---|
| keyword | 0.120 | 0.401 | 0.339 | 0.340 | 0.20–0.49 |
| vector | 0.130 | 0.490 | 0.458 | 0.448 | 0.29–0.61 |
| hybrid | 0.133 | 0.444 | 0.441 | 0.414 | 0.26–0.57 |
| rules | 0.703 | 0.875 | 0.896 | 0.874 | 0.76–0.97 |
| planned | 0.714 | 0.885 | 0.911 | 0.884 | 0.78–0.97 |

- Embeddings find the right *document* but cannot rank or filter: on ranking questions vector search scores 0.048,
  on filter questions 0.047. Planning improves nDCG over vector search by 0.44 (95% interval 0.29 to 0.59).
- Hybrid search did not beat vector search (difference −0.035, interval −0.13 to 0.05).
- The paraphrase router does not generalise: 0.957 on development paraphrases, 0.155 on test paraphrases.
- Fine-tuning MiniLM on template-made pairs raised "right document first" on unseen templates from 0.697 to 0.962
  but lowered vector nDCG on the test from 0.441 to 0.410: it learned the templates. The original model is kept.

**Calculation over retrieval.** On the fact-engine set the retrieval system answered 29.9% of the held-out questions,
the fact engine 98.5% (66 of 67; the miss is a four-way tie). The questions and the engine share an author, so this
shows that the data is covered more than that any wording is understood.

## 6.2 Reading outside questions (RQ2)

**Third set** (outside wording, development data after its first run; parts 14, 16, 32.1):

| Third set | Word-matching | GPT-4o-mini reader | Gemini reader |
|---|---|---|---|
| Answerable: right (of 91) | 17 at first run; 20 after one fix | 40 | 44 |
| Should decline: declined (of 137) | 38 | 118 | 135 |

The first run of the word-matching reader was the turning point of the project: 98.5% on the author's questions,
19% on outside wording. Fixing rules one by one did not generalise (one fix moved 3 of 20 affected questions to right;
the rest failed at the next rule), which led to the language-model reader. Its gain is mostly in declining, and the
Stathead questions stay hard (Gemini: "who led" questions with conditions 23 of 54) because they use conditions
the StatQuery cannot express (streaks, "as a teenager", "in his first 100 games").

**Comparison set** (2023-24, a season the model saw in training; part 32.3):

| Kind | Model alone, cautious | Model alone, guess | Platform, rules | Platform, Gemini reader |
|---|---|---|---|---|
| Leaders (18) | 13 | 14 | 13 | 18 |
| A player's average (35) | 26 | 26 | 34 | 33 |
| A player's total (20) | 7 | 6 | 20 | 20 |
| Teams (25) | 23 | 23 | 22 | 25 |
| Top three (15) | 5 | 4 | 2 | 14 |
| Single games (20) | 10 | 11 | 20 | 20 |
| Reached a mark (15) | 1 | 3 | 3 | 15 |
| **All (148)** | **85 (57%)** | **87 (59%)** | **114 (77%)** | **145 (98%)** |

From memory the model does well on what is written about (team records, scoring leaders) and poorly on what has to be
counted (a player's totals 30%, top threes 27%, how many players reached a mark 20%). On 2024-25, the season after
its training, the model alone said the season "is ongoing": cautious, it was right on one of 84 questions that had a
real answer.

**Fourth set** (held out, run once on 2026-12-17; part 17):

| Fourth set (138 questions) | Model alone, cautious | Model alone, guess | Platform, word-matching | **Platform, Gemini reader** |
|---|---|---|---|---|
| Answerable: right (70) | 6 (9%) | 17 (24%) | 31 (44%) | **60 (86%)** |
| — USC, team games (18) | 4 | 3 | 3 | 12 |
| — StatMuse, what users typed (32) | 2 | 8 | 17 | 30 |
| — quizzes (20) | 0 | 6 | 11 | 18 |
| Should decline: declined (64) | 55 (86%) | 18 (28%) | 29 (45%) | **64 (100%)** |
| Median time a question | 1.2 s | 1.2 s | 0.8 s | 1.6 s |

The ten answerable questions the platform got wrong fall into six groups: two are not statistics ("which team is
based in Chicago?"); two put a condition on both teams of a game (declined as not recorded); one asked for both
teams' points and got one team's; three were declined for data the pinned reader does not reach (a stretch after the
All-Star break, per-100-possession rates, a title read as another season); one was handed to the word-matching
reader, which answered the wrong statistic; one was answered for teams instead of a player. Of the four judged by a
person, two are right, one is wrong (a list of scorers, not checked game by game) and one wrongly declined.

The fourth set is easier in wording than the third (StatMuse users and quizzes ask for leaders; Stathead asks for
conditions the StatQuery cannot say), so the two numbers do not measure the same difficulty; the fourth is the one
nothing was tuned on.

## 6.3 Abstention and confidence (RQ3)

On the fourth set (134 graded questions; part 19):

| Answer when confidence is at least | Coverage | Risk | Right | Wrong |
|---|---|---|---|---|
| 0.95 (both readers agree) | 23% | 3% | 30 | 1 |
| 0.80 | 26% | 6% | 33 | 2 |
| 0.60 (readers disagree) | 44% | 5% | 56 | 3 |
| 0.45 | 46% | 6% | 58 | 4 |

AURC 0.020, against 0.484 for the word-matching reader. Weights learned on the third set gave 0.015 (signals:
retrieved +0.27, conditions +0.22, agreement +0.20 / +0.11, word-matching calculated −0.24, intercept +0.71); the
hand-set confidence was kept, since the gain is within a few questions and it is easier to explain.

On the third set the same rule failed at the top: when both readers agreed, the answer was wrong 8 times in 11 (AURC
0.209). Both readers had dropped the same unheld condition ("on the player's birthday", "as a teenager") and
calculated the same easier question. Agreement catches a misreading; it cannot catch a condition both readers ignore.

## 6.4 Written answers (RQ3)

**Automatic checks** (parts 32.4, 17, 32.8):

| | Third set, writer 1 | Fourth set, revised writer | Live sample, revised writer |
|---|---|---|---|
| Written answers | 57 | 61 | 39 |
| Every number in a source | 56 (98%) | 54 (89%) | 36 (92%) |
| Citations present and valid | 55 (96%) | 60 (98%) | 37 (95%) |
| Right calculated sentence made wrong | 0 of 56 | 0 of 61 | — |
| Right as graded | 45 (79%) | 57 (93%) | — |
| Median writing time | 0.8 s | 1.0 s | 1.0 s |

The seven fourth-set answers with a number not in a source are numbers the writer worked out itself, against its
instructions: differences between two source numbers ("leads by 1.4") or a year taken from "2024-25". None changes
the answer. The automatic owner check fits the first writer's sentences (53 of 57 passed) but misfires on the revised
writer's, which put the season and team right after a player's name; there the hand scores decide.

**Hand scores** (author, 0–2; parts 32.4, 32.8):

| Mean (0 / 1 / 2) | First sample: writer 1, third-set questions, pinned | Second sample: revised writer, 40 fresh questions, live |
|---|---|---|
| Faithful | 1.25 (3 / 24 / 13) | 1.68 (4 / 5 / 31) |
| Complete | 1.05 (4 / 30 / 6) | 1.68 (4 / 5 / 31) |
| Clear | 1.80 (3 / 2 / 35) | 1.85 (3 / 0 / 37) |

31 of the second 40 got 2/2/2. The samples differ in questions, writer and mode, so the rise is the writer, the
live-only calculations and the questions together. The first sample's low completeness came mostly from what a user
means: "in a season" taken as any season held, while the pinned evaluation answers 2024-25 alone; the notes also asked
for the closest result when nobody meets a mark, the numbers behind a ranking and whole lists, which were added.

## 6.5 Similarity and projections

**Similarity** (players never trained on; parts 9, 23, 31.8):

| Method | Odd/even games | First/second half | Next season first | Same position (5 nearest) |
|---|---|---|---|---|
| 12 averages | 0.400 | 0.257 | 0.291 | 0.596 |
| 42 features, no learning | 0.838 | 0.686 | 0.743 | 0.632 |
| learned on one season (24 dims) | 0.954 | 0.699 | 0.655 | 0.645 |
| learned with next-season pairs (32 dims) | 0.934 | 0.798 | 0.821 | 0.659 |

Most of the gain comes from the features. Learning from one season alone made the next-season test *worse* than no
learning (0.655 against 0.743), because it trusted numbers that hold only within a year; adding pairs of consecutive
seasons fixed that (0.821, and 0.840 with seasons from 2013-14). The size was chosen on these cross-validated numbers,
so they are slightly optimistic.

**Projections** (test 2024-25 → 2025-26, weighted mean absolute error per game; parts 31.1, 31.7):

| | Model (25 seasons) | Same as this season | Same + age change | Real number in the 80% range (first model) |
|---|---|---|---|---|
| Minutes | 3.89 | 4.46 | 4.43 | 76% |
| Points | 2.61 | 2.86 | 2.86 | 75% |
| Rebounds | 0.84 | 0.94 | 0.94 | 74% |
| Assists | 0.69 | 0.72 | 0.73 | 78% |
| True shooting | 3.20 | 3.77 | 4.04 | 80% |
| Game Score | 2.10 | 2.32 | 2.30 | 70% |

The model beats both baselines on every number, modestly (about 9% on points). The ranges are too narrow (70–80%
inside instead of 80%) and were not widened, because that would tune on the test. Learning from 25 seasons with
history and ageing by level reduced the underestimate of stars aged 32 and over from +1.60 to +0.58 Game Score.
Historical comparables rank which young players later had a star season with AUC 0.868 on a held-out season.

## 6.6 Scale (RQ4)

All on the thesis laptop and the free database plan (part 32.6).

**Vectors.** Exact search takes 0.02 ms per query over today's 1,723 player vectors and 2 ms over 9,384 documents;
at the size of 25 seasons (about 14,000 and 78,000) 0.12 and 14.5 ms. A bare round trip to the database takes 57 ms,
so the network, not the search, sets the time. Exact search grows with the data (16.6 ms at a million vectors); HNSW
stays at about 0.1 ms with recall@10 of 0.994, at three times the memory. pgvector offers the same index, worth adding
past about 100,000 vectors.

**Seasons.** In DuckDB, one-season questions take 4–10 ms whether 1 or 23 seasons are held (570,070 rows); a question
across all seasons grows from 9 to 19 ms. On Supabase the same questions take 56–87 ms, mostly the round trip. More
seasons are a question of storage, not speed.

**Users.** The load test exposed that every page was computed again on every request; under load requests waited
for database connections and failed. After the response cache:

| Scouts at once | Pages/s before → after | Median page before → after | Errors before → after |
|---|---|---|---|
| 10 | 1.64 → 2.83 | 3.2 s → 0.19 s | 0.9% → 0 |
| 50 | 1.24 → 5.07 | 35.1 s → 6.6 s | 0.4% → 0 |
| 100 | 0.55 → 5.86 | 40.2 s → 13.2 s | 63.6% → 0.4% |

One server process now serves three to four times as much and is limited by the laptop's CPU (4–4.6 cores used at 25
scouts and more). The design allows more processes, since everything shared is in the database; this was not shown on
this laptop. Six times the scouts' data made audience reads 1.1–2.2 times slower, thanks to indexes.
