# 5. Evaluation method

## 5.1 Principles

1. **Answer keys come from the raw tables.** Every key is computed by SQL on the raw box scores, not by the code under
   test.
2. **Freeze before running.** Each question set is saved to a file and its sha256 checksum recorded before any system
   answers it. A test run uses the code as it is; a change made after seeing a set's results is reported as "after
   seeing the set".
3. **Used sets become development data.** Once a set has been run and its failures read, it may guide changes, and
   results on it are no longer reported as test results. The last set was kept unseen until the end and run once.
4. **One season for every evaluation.** All evaluations are pinned to the 2024-25 regular season (Chapter 4.8), with
   the reader prompt unchanged, so results from different dates can be compared.
5. **Exact repetition.** The language model's readings and the baseline's answers are cached by model, prompt
   version and question, so a run can be repeated without the model.

## 5.2 Question sets

| Set | Size | Written by | Purpose | Status |
|---|---|---|---|---|
| Retrieval set | 49 (17 development, 32 test) | the author, before the planner | compare retrieval methods | used |
| Fact-engine set | 107 (40 development, 67 test) | the author, before the fact engine | coverage of the data | used |
| Third set (outside questions) | 246 (91 answerable, 137 to decline, 18 judged by a person) | Hugging Face text-to-SQL NBA set (50), Stathead sample searches (145), scouting guides (51) | outside wording | development data since its first run |
| Comparison set | 148, about 2023-24 | generated from fixed templates, random players and statistics (seed 20231024) | platform against the model alone on a season the model saw | used |
| Fourth set (held out) | 138 (70 answerable, 64 to decline, 4 judged by a person) | USC text-to-SQL test file (50), StatMuse queries (54), sports quizzes (34) | final test | run once, 2026-12-17 |
| Live samples for hand scoring | 40 + 40 | a random sample of the third set; 40 fresh questions in web styles | quality of the written answers | used |

The fourth set was collected and frozen on 2026-11-26 (sha256 `260c7dc7…0de661`), after the structured-query
contract was fixed and before any system was run on it. Its rules were fixed before any key was computed: no season
named means 2024-25, other seasons, playoffs and awards are to be declined, and an "average percentage" may be either
the mean of games or the season ratio. Its keys are checked by the first name of the answer (51), by a number (13),
by one of several accepted numbers (4) or by every name (2). The checksum was verified again just before the run.

The comparison set was made because the fourth set is about 2024-25, a season the language model had not fully
seen in training: to compare like with like, every question in it is about 2023-24 and states its qualifier, so each
has exactly one right answer. Its keys were read by hand before it was frozen.

## 5.3 Systems compared

- **Platform, language-model reader**: the full design of Chapter 4.
- **Platform, word-matching reader**: the same calculation with the rule-based reader that preceded the language
  model.
- **Model alone, cautious**: the same language model, given only the question, told to decline when not sure.
- **Model alone, guess**: told always to give its best guess, declining only what statistics cannot answer.

The model alone is graded by the same function as the platform. It has no database, no retrieval and no web search;
it is told the season in its instructions.

## 5.4 Measures

**Retrieval.** Precision, recall, mean reciprocal rank and nDCG over the top 6 results, with 95% intervals
bootstrapped over questions.

**Answers.** For answerable questions, the share answered right; for questions that should be declined, the share
declined. Answering a question that should be declined counts as wrong.

**Abstention.** Coverage and risk at each confidence threshold, and the area under the risk-coverage curve (AURC),
lower being better. Learned weights of the confidence signals (logistic regression) are fitted on the third set and
reported on the fourth.

**Written answers.** Automatic: every number in a source; no number given to the wrong player or team; citations
present and valid; whether the writer turned a right calculated sentence into a wrong answer ("broke"); time and
tokens. By hand: the author scored samples of 40 answers on three measures, 0 to 2 each: *faithful* to the sources,
*complete* for the question as a user means it, *clear*.

**Similarity and projections.** Similarity has no answer key, so it is tested by recognition: the closest match of a
player's one half of games (odd/even, first/second half, this season against next season) should be his own other
half, among players the model never trained on (5 folds, split by player). Projections are trained on earlier pairs
of seasons and tested on 2024-25 → 2025-26, never used to fit or choose anything; the measure is the mean absolute
error per game, weighted by games, against two baselines ("same as this season" and "same plus the average change for
the age"), and the share of real numbers inside the intended 80% range.

**Scale.** Query time against the number of vectors (faiss, exact and HNSW) and of seasons (DuckDB, Postgres); pages
per second, latency and errors against the number of simultaneous simulated scouts; read times against the number of
scouts' records.
