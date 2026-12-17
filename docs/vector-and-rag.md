# Vector store and RAG pipeline

How the system turns statistics into searchable evidence, answers questions from it, and how
well that works. Every result is for the 2024-25 regular season: the evaluations pin it, although the
site now holds three seasons with their playoffs (part 22).

## 1. The idea

A language model does not know this database and invents numbers when asked. Retrieval-Augmented
Generation (RAG) finds the relevant facts first and lets the model write only from them.

```text
question (English, or Greek put into English words; follow-ups made complete)
  -> fact engine         a number nobody wrote down is calculated (part 8)
  -> query planner       exact parts: names, teams, ages, thresholds, "best"
  -> retrieval           SQL filters and rankings / pgvector / full-text search
  -> numbered sources
  -> language model      writes an answer with [1] [2] citations (or sources are quoted)
  -> grounding check     every number must exist in a source
```

## 2. What is stored

Separate vector spaces, because "what is this text about" and "who plays like this" are
different questions.

| Table | Vector | Rows | Distance | Answers |
|---|---|---|---|---|
| `rag_documents` | 384 (MiniLM text embedding) | 3,127 | cosine | meaning of a question |
| `player_stat_vectors` | 12 (z-scores) | 569 | Euclidean | similar averages ("production") |
| `player_style_vectors` | 24 + 24 (learned) | 569 | Euclidean | similar overall, similar playing style (part 9) |

**Documents.** One document answers one kind of question about one entity.

| Kind | Count | Content |
|---|---|---|
| player_season | 569 | averages, shooting, advanced statistics, strengths |
| shot_profile | 447 | makes and attempts per court zone, against the league |
| matchups | 429 | who guarded the player best, who was guarded well |
| form | 392 | last 10 games against the earlier ones |
| team_season | 30 | record, ratings and ranks |
| pairs | 30 | best and weakest duos by net rating |
| game | 1,230 | result and best performers |

Each row holds the text, its embedding, a full-text index (`tsv`) and the same facts as numbers
(`meta`). MiniLM ignores everything after 256 tokens, so documents are kept below that; all are.

**Statistical vectors.** A z-score says how many standard deviations a player is from the league
mean, which makes 10 rebounds and 40% shooting comparable. With d the Euclidean distance,
similarity = exp(-d^2 / 24). Moving this search from memory into pgvector changed no result: 120
comparisons with and without filters gave the same players in the same order.

**Index.** HNSW is an approximate index: a layered graph that is walked towards the query.

| Search | Recall@10 | Median ms |
|---|---|---|
| exact scan | 1.000 | 13.62 |
| HNSW ef_search=10 | 0.751 | 0.32 |
| HNSW ef_search=40 | 0.904 | 0.56 |
| HNSW ef_search=100 (used) | 0.943 | 0.87 |
| HNSW ef_search=200 | 0.980 | 1.27 |

49 queries over 3,127 vectors, time inside the server without the network. At this size an exact
scan is fast enough; the index matters as seasons are added. Filters can leave an HNSW search
short of results, so pgvector's iterative scan is on.

## 3. Retrieval

- **keyword**: PostgreSQL full-text search. `ts_rank_cd` has no inverse document frequency, so it
  is a weaker baseline than BM25.
- **vector**: nearest text embeddings.
- **hybrid**: both, merged by Reciprocal Rank Fusion, score = sum of 1 / (60 + rank). It uses ranks
  because the two scores are on different scales.
- **rules**: the planner decides. Filters and rankings are SQL, "like X" is a statistical vector
  search, a lookup fetches the right kind of document, anything else is hybrid search.
- **planned**: rules plus the semantic skill router. `/ask` uses the fact engine first and this for the rest, without the skill router: it asks back instead (part 10).

## 4. Retrieval evaluation

44 questions were written before the planner, with answers computed by SQL on the raw tables.
Five paraphrases were later added to the development set. Development: 17, test: 32. The test set
was run once, with the code frozen. Top 6 results are scored.

| Method | P@6 | R@6 | MRR | nDCG@6 | 95% interval of nDCG | Median ms |
|---|---|---|---|---|---|---|
| keyword | 0.120 | 0.401 | 0.339 | 0.340 | 0.20-0.49 | 214 |
| vector | 0.130 | 0.490 | 0.458 | 0.448 | 0.29-0.61 | 502 |
| hybrid | 0.133 | 0.444 | 0.441 | 0.414 | 0.26-0.57 | 476 |
| rules | 0.703 | 0.875 | 0.896 | 0.874 | 0.76-0.97 | 349 |
| planned | 0.714 | 0.885 | 0.911 | 0.884 | 0.78-0.97 | 348 |

Intervals are bootstrapped over questions. Times include the network to Supabase.

| Type (nDCG@6) | n | keyword | vector | hybrid | planned |
|---|---|---|---|---|---|
| ranking | 4 | 0.048 | 0.048 | 0.076 | 0.920 |
| filter | 5 | 0.000 | 0.047 | 0.079 | 1.000 |
| team | 5 | 0.134 | 0.200 | 0.059 | 1.000 |
| shooting | 3 | 0.710 | 0.877 | 1.000 | 1.000 |
| matchup | 2 | 1.000 | 1.000 | 1.000 | 1.000 |
| pairs | 2 | 0.500 | 0.815 | 0.500 | 1.000 |
| form | 2 | 0.815 | 1.000 | 0.815 | 1.000 |
| game | 2 | 1.000 | 1.000 | 1.000 | 1.000 |
| lookup | 3 | 0.421 | 0.836 | 0.834 | 1.000 |
| paraphrase | 4 | 0.000 | 0.038 | 0.027 | 0.155 |

**Findings**

1. Embeddings find the right *document* but cannot rank or filter. No document says "I am the
   league's best", and "under 25" sits next to "over 25". Planning improves nDCG over vector
   search by 0.44 (95% interval 0.29 to 0.59).
2. Hybrid search did not beat vector search (difference -0.035, interval -0.13 to 0.05).
3. The router does not generalise: paraphrases scored 0.957 in development and 0.155 on the test
   set. It handles plain descriptions, but MiniLM does not know basketball slang. Its overall gain
   over rules is 0.010 (interval 0.00 to 0.03).

**Limits of this evaluation**

- One person's tool wrote the questions, the rules and the answer key, and several test types have
  only 2 to 4 questions. Independent questions from real users are needed.
- Rankings are judged by the same statistic the planner sorts by, which favours it.
- The test set was used; a further change needs new questions to be reported fairly.
- Precision counts extra context as wrong: a lookup also returns the season line on purpose.
- All 6 unanswerable questions were declined, but the refusal word list was written after those
  questions, so this is not an independent result. One answerable question was also declined
  ("Guys who clean the glass").
- Generation has not been evaluated, because no language model key was configured.
- These are the numbers of the first run. Documents later switched to the age during the season,
  like the pages; a rerun gives vector 0.441, hybrid 0.413, planned 0.880 (the key still uses the
  current age for three questions).

## 5. Grounding

`grounding.py` reads every number in an answer and looks for it in the sources (rounding allowed,
added precision not), and checks that citations exist. It catches invented statistics. It does not
catch a real number attached to the wrong player, or a false claim without numbers.

## 6. Run it

```text
cd backend
python scripts/build_rag_index.py                    build or refresh (only changes are embedded)
python -m unittest discover -s tests -t .            planner and grounding tests
python evaluation/run_eval.py --split dev            retrieval comparison
python evaluation/bench_index.py                     exact scan against HNSW
```

Run the first command again after any ingestion script.

| File (backend/) | Role |
|---|---|
| scripts/schema_rag.sql | tables and indexes |
| app/services/corpus.py | statistics -> documents |
| app/services/query_planner.py | question -> plan |
| app/services/skill_router.py | paraphrase -> statistic |
| app/services/retrieval.py | the five retrieval methods |
| app/services/rag_service.py | prompt, answer, fallback |
| app/services/grounding.py | number and citation check |

## 8. Fact engine

Most questions about statistics ask for a number that no document contains ("points at home in
January", "most 40-point games"). The engine reads a question into subject, statistic, slice of
games and operation, and calculates over the season held in memory (28 MB, loaded at startup). The
result goes to the model as source [1], or is shown as it is when there is no model.

It covers the data of every page: averages, totals and ranks; splits by place, result, month,
opponent and last games; season highs; counts of games; double- and triple-doubles; size, age and
experience; comparisons; records, standings, streaks, quarters, overtime; shot types and areas;
pairs; one-on-one matchups; lineups; ideal teammates; players who would help a team; changes in
form; league averages. Follow-ups ("what about Jokic?", "and at home?") are rewritten into complete
questions. Greek questions are handled by replacing basketball words, not by translation.

**Evaluation.** 107 questions with answers computed by SQL on the raw tables were written before the
engine. The baseline is the retrieval system of part 3 on the same questions.

| Split | Questions | Baseline | Fact engine |
|---|---|---|---|
| development | 40 | 20.0% | 100.0% |
| test (held out) | 67 | 29.9% | 98.5% |

The one wrong test answer is a four-way tie in which the key names one player and the answer lists
all four. The test was rerun after later changes and gave the same result.

Limits: the questions and the engine have the same author, so this shows that the data is covered
more than that any wording is understood. A number counts as correct if it appears in the answer,
which is lenient, for the baseline too. Words are matched, so some sentences are read wrongly:
"jump into passing lanes" is taken as passing, and "the weather in Miami" returns the Miami Heat.
Bench scoring and clutch player statistics are not in the data.

## 9. Learned similarity and suggestions

**Features.** 42 per player: role, scoring, touch, shot selection (9 areas, 12 shot types), passing,
rebounding, defense. Percentages are pulled toward the league average when attempts are few.

**Learning.** Each player is described twice, from odd and from even games. Differences between a
player's two halves are noise, differences between players are signal. The projection whitens the
noise and keeps the directions with most signal, weighted by reliability (linear discriminant
analysis with shrinkage). Similarity is exp(-(d / s)^2), where the median pair of players gets 10%.

**How it is tested.** There is no answer key for "similar". A measure is good when the closest match
of a player's one half is his own other half among 384 players (5 folds; never tested on players it
was trained on). Position agreement of the five nearest is not trained on.

| Method | Odd/even: own half first | First/second half of season | Same position |
|---|---|---|---|
| 12 averages, Euclidean (before) | 0.388 | 0.247 | 0.588 |
| 42 features, Euclidean | 0.826 | 0.681 | 0.613 |
| learned, 24 dimensions (used) | 0.948 | 0.743 | 0.639 |
| learned, style only, 24 dimensions (used) | 0.876 | 0.764 | 0.654 |

Most of the gain comes from the features; learning adds less on the harder test, where roles change.
The last column comes from the odd/even table. The size 24 was chosen from this table, so its numbers
are slightly optimistic. Minutes are the most important overall feature, which is why "playing style"
leaves them out. Recognising a player is not the same as a scout's idea of similarity.

**Archetypes** are k-means groups in the learned space (8, chosen by silhouette). The silhouette is
0.17: roles overlap, and the labels are loose. Each group is labelled by its three most distinctive
features ("Shoots mostly threes, shoots from far, wing threes"); pages show a short role name instead
("Floor spacer", ROLE_NAMES in similarity_service.py). These describe the group, not the player.

**Suggestions** compare candidates with each player someone shortlisted, compared or viewed (not with
their average, since a person can have several interests), add what was viewed together, and spread
the list out. **Team targets** look for players strong where a squad is weak. Neither has been tested
with users; the platform has too few for that.

## 10. Two training experiments, one negative

**Fine-tuning the embeddings.** MiniLM was trained with a contrastive loss on question and document
pairs made from templates, and on phrase pairs (3 epochs, 390 steps, about an hour on a CPU).

| Measure | Original | Trained |
|---|---|---|
| Right document first, unseen templates | 0.697 | 0.962 |
| Right statistic, unseen phrases (33 classes) | 0.419 | 0.409 |
| Retrieval test, vector nDCG@6 | 0.441 | 0.410 |

The trained model looks much better on questions made the way its training questions were made, and
no better on independent ones (difference -0.03, interval -0.12 to 0.05). It learned the templates.
The original model is used. The loss fell from 3.8 to 0.02 and said nothing about this.

**Paraphrase router.** A classifier on the embeddings, 33 classes, about 300 phrases. On held-out
phrases the first guess is right 35% of the time and one of the first three 65%. Acting on the first
guess would answer most paraphrases wrongly, so it is used to ask back: "did you mean ...?" with
three questions to choose from. An unrelated question is recognised as such only 55% of the time.
A first version chose its confidence threshold by cross-validation on phrases that the embedding
model had been tuned on; it looked precise (85%) and was not (39% on held-out phrases).

## 11. Audience: simulated users, most viewed and "also viewed"

The platform had one real user, so 600 users were **simulated** (scripts/simulate_users.py): 14,394
views over 60 days. They are flagged (`app_users.is_simulated`), cannot sign in, are named on every
page that uses them, and are removed with `--remove`. Their behaviour mixes reasons to open a page:
a favourite team (35%), one of 25 **random** groups of players such as a draft class or a podcast
(20%), popularity that is partly chance (20%), a position and age (13%), the site's own similar-players
list (12%), and a few players suddenly in the news. Random groups and chance popularity cannot be
found from statistics, only from behaviour, so the simulation can show whether a method learns
from people rather than repeating the statistics.

**Task A, next to a player:** for each visit after a date, which other players were opened in it.
Views are split by time (70% to learn, 15% to choose settings, 15% to test). The method was then
fixed and confirmed on two new simulations with other users, groups and popularity (seeds 101 and 202),
never seen while developing. nDCG@6:

| Method | Development | Fresh 1 | Fresh 2 |
|---|---|---|---|
| popularity | 0.065 | 0.069 | 0.088 |
| similar players (no audience) | 0.072 | 0.070 | 0.059 |
| same team | 0.133 | 0.135 | 0.162 |
| the platform so far | 0.121 | 0.116 | 0.119 |
| cosine | 0.131 | 0.127 | 0.124 |
| Jaccard | 0.141 | 0.141 | 0.139 |
| item2vec (PPMI + SVD) | 0.124 | 0.115 | 0.118 |
| graph walk | 0.160 | 0.155 | 0.161 |
| cosine, shrunk | 0.169 | 0.166 | 0.176 |
| EASE | 0.169 | 0.167 | 0.176 |
| learned blend | 0.173 | 0.172 | 0.187 |
| equal blend | 0.176 | 0.171 | 0.187 |
| EASE with prior (used) | 0.173 | 0.171 | 0.182 |

"The platform so far" is the formula the site used before. EASE (Steck 2019) predicts every player
from all the others with a ridge regression, so two players who only share a popular third one are
not linked. "With prior" leans on statistical similarity and team when a player has few visits:
trust = visits / (visits + k), k chosen on the validation period. It ties with the best blends
(within 0.005, a rule fixed before the confirmation) and is used because it relies on what people did.
A weight-learning blend was tried first as a classifier of opened against random pairs: it learned
popularity and ranked worse than equal weights (0.135 against 0.173); fitting the ranking directly
fixed it but did not beat equal weights.

Share of the random groups found in the top 6 (only behaviour can reveal them):

| | Development | Fresh 1 | Fresh 2 |
|---|---|---|---|
| similar players (no audience) | 0.01 | 0.02 | 0.02 |
| the platform so far | 0.49 | 0.42 | 0.41 |
| EASE | 0.57 | 0.51 | 0.50 |
| EASE with prior (used) | 0.56 | 0.49 | 0.45 |
| learned blend | 0.40 | 0.41 | 0.32 |
| equal blend | 0.48 | 0.42 | 0.40 |

Blends add team and popularity and find fewer of the groups. Lists only show pairs opened together
by at least two people, so that no list reveals what one person looked at.

**Task B, for a person:** which players someone opens for the first time later. nDCG@6:

| Method | Development | Fresh 1 | Fresh 2 |
|---|---|---|---|
| popularity | 0.081 | 0.080 | 0.100 |
| similar players | 0.037 | 0.027 | 0.033 |
| also viewed lists | 0.137 | 0.130 | 0.150 |
| people like you | 0.140 | 0.140 | 0.146 |
| EASE over people | 0.146 | 0.147 | 0.158 |
| EASE + similar players (used) | 0.137 | 0.147 | 0.157 |

Suggestions mix behaviour (45%) and similarity (45%) with quality (10%). The share is a judgement,
not a measurement: in the simulation behaviour wins easily, but only 12% of simulated clicks follow
similarity, a number that was chosen, not observed. Real users decide this.

Fixed on 2026-11-26: the two parts were not on the same scale. Behaviour was rescaled so the best ten
score about 1, but similarity was left raw, and for a rare player like Jokić the closest match is only
0.36. The intended 45/45 was in effect about 25/75 for behaviour, so popular players crowded out
similar ones. Similarity is now rescaled the same way. Two more changes came from reading the Home
page: with nothing known about a person, the list took the best player of each of the eight groups,
which brought in bench players with good per-minute numbers (Ty Jerome, Moritz Wagner after 30 games).
It now takes regular starters (40 games, 24 minutes) by quality and 30-day views, at most two per
group. And each suggestion is described by the player's own strengths, not his group's label.

**Most viewed** counts different users per period, with the place in the period before. **Trending**
compares the views of the last 5 days with the player's usual share of traffic, in standard
deviations of a count; with hundreds of players it needs 3 to avoid chance. It found all 4 players
planted in the news as its top 4. **Hidden gems** are players whose place by overall score is far
above their place by viewers.

**Limits.** Everything here is measured on simulated behaviour; the numbers show that the methods
recover planted structure, not how real scouts behave. The lists are retrained with
`python training/train_also_viewed.py --store`, not live; erased views leave the lists until then.
The simulated views age: run the simulation again before a demonstration.

## 12. More similarity

**Younger and better versions.** Similar players can be limited to three or more years younger, or to
a higher overall score ("a younger Lillard": Maxey, Mitchell, White).

**Teams that play alike.** 21 features: pace, three-point and free-throw rates, assists, rebounding,
turnovers, steals, blocks, what opponents are allowed, and 9 shot areas. Tested like players: is a
team's closest match among 30 its own other half of games (chance: 3%)?

| Features | Odd and even games | First and second half of season |
|---|---|---|
| 8 team averages | 0.78 | 0.47 |
| style features (used) | 0.98 | 0.73 |

## 13. Training and evaluation commands (backend/)

```text
python training/train_similarity.py                  similarity table, models/similarity.npz
python training/train_router.py                      models/router.npz
python training/train_embeddings.py                  the experiment of part 10 (resumes after a crash)
python evaluation/run_facts.py --split dev --show    fact questions
python scripts/simulate_users.py                     600 simulated users (--remove to delete them)
python training/train_also_viewed.py                 compare methods, store also viewed lists
python training/train_also_viewed.py --confirm 303   compare on a fresh simulation
python scripts/build_plays.py                        the play-by-play index of part 29 (data/plays/)
python evaluation/run_live.py                        the live site's development questions (part 29), no model called
```

After train_similarity.py run scripts/build_rag_index.py. To use another embedding model set
EMBEDDING_MODEL and rebuild; a mismatch is refused.

## 14. Questions written by other people

The two earlier test sets were written alongside the system, so a third set was taken from outside:
246 questions from three public sources, kept in their original wording
(backend/evaluation/external_questions.py).

| Source | Questions | What it is |
|---|---|---|
| Hugging Face text-to-SQL NBA set | 50 | stats questions written by an unknown author |
| Stathead sample searches | 145 | example searches from Basketball-Reference's search tool (college ones left out) |
| Scouting guides (3 sites) | 51 | questions scouts ask about a player |

The rules were fixed before any answer was computed: "a season" means 2024-25, the only season stored;
questions about careers, other seasons, playoffs, awards, the draft, WNBA/ABA or data that is not stored
should be declined; per-game leaders without a stated minimum use the NBA.com minimums (58 games). The
scouting questions name no player, so each was given one, taken in a fixed order from regular players.
The file was frozen (its sha256 is in the report) and run once, with no change to the system.

| Source | Answerable: correct | Should decline: declined |
|---|---|---|
| Hugging Face | 3 of 35 (9%) | 2 of 15 (13%) |
| Stathead | 14 of 56 (25%) | 34 of 87 (39%) |
| Scouting | - | 2 of 35 (6%) |
| All | 17 of 91 (19%) | 38 of 137 (28%) |

The earlier sets gave 98.5% correct and 6 of 6 declined. Against outside wording the system is far weaker.
That is the most important result of the evaluation. The failures fall into a few patterns:

1. **One wrong fallback.** 34 of the wrong answers are the same "best duo by net rating" list: questions
   of the form "who has the highest X among players who ..." are taken as a question about pairs.
2. **Conditions dropped.** Teenager, 7-footer, rookie, last-place team, "fewer than 20 minutes" and
   overtime are ignored, and the plain leader is returned instead.
3. **Wrong statistic or direction.** Totals are answered with per-game numbers, some "highest" questions
   get the lowest, and every player streak becomes the team winning streak.
4. **Declining only on known words.** A question with a player's name almost always gets that player's
   profile, even "Was he coachable?" or "Would you let your daughter marry him?". The system declines only
   when it sees a word it knows is missing ("draft", "coachable").

The 16 scouting questions that can partly be answered from statistics ("Can he guard multiple positions?")
are not scored automatically; their answers are in results/external_to_read.md for a person to judge.

Limits: the answer keys were still written here, by SQL on the raw tables; the "lead" check passes any
tied leader, so a few team questions with many ties are easy; one number was failed only by rounding
(true value 23.25, key 23.3, answer 23.2). This set has now been used too: a fix found by reading these
failures must be reported as "after seeing the set".

```text
python evaluation/run_external.py --name external    results/external.md, .json, _to_read.md
python evaluation/run_external.py --set web --reader llm   the fourth set (part 17) with the reader of part 16
python evaluation/selective.py results/external_rules.json  risk against coverage (part 19)
```

**Correction (2026-11-26).** Failure pattern 1 is not caused by "among players who": all 34 "best duo"
answers come from one alternative of a regular expression in `fact_engine._shared`, `play\w* with`,
meant for "played with" but also matching "player**s with** the highest…". None of the 34 questions is
about duos. The pattern now only takes the verb (`play(?:s|ed|ing)? with`). After seeing the set:

| Run | Answerable: correct | Should decline: declined |
|---|---|---|
| frozen run | 17 of 91 (19%) | 38 of 137 (28%) |
| after the duo fix (after seeing the set) | 20 of 91 (22%) | 38 of 137 (28%) |

The duo answers disappeared, but of the 20 answerable questions that got one, only three became right;
the other 17 now fail at the next rule (a dropped condition, the wrong statistic or direction), and the
14 that should be declined now get another answer instead. Fixing rules one by one does not generalise;
part 16 changes the reader instead.

## 15. Questions and feedback from people

The Scout page keeps every question (`ask_log`) with what the system did, unless the person switches it
off; the page says so under the question box. Under each answer: "Was this answer right?" and, for no, a
reason (wrong statistic, wrong player or team, a wrong number, should have declined) and what it should
have said (`answer_feedback`). Beside each similar player: "Is X a good match?" (`similar_feedback`).
No row names a person: no account, no address. A random number kept by the browser (`visitor`) groups
one person's answers; `ASK_LOG_SOURCE` (an environment setting, default `local`) separates a study
from development. Tables: `scripts/schema_feedback.sql`, created at startup.

```text
ASK_LOG_SOURCE=study                                   while other people use the site
python evaluation/export_asked.py --source study       their questions, for a test set with answer keys
python evaluation/judge_similarity.py --source study   the blind test of part 20
```

The questions people type are the test set that part 14 asked for, and the only one that can measure
real wording; they still need answer keys written by SQL, like the other sets, before being run.

## 16. A language model reads the question

Parts 8 and 14 show that the calculation is right when the question is understood, and that the
word-matching reader is what fails on outside wording. A language model now reads the question into a
small structured query (`stat_query.py`, a StatQuery): who is asked about (players or teams, by name, or
a group: positions, rookies, conference, a team's roster), which games (home or away, wins or losses,
months, last games, opponents), conditions ("at least 50 games", "averaging 20 points", "40 points in a
game"), what to measure (a statistic per game, in total or per 36 minutes, a sum of statistics, or a
ratio of totals such as blocks per foul) and what to do with it (rank, value, compare, count, average,
sum, list). Three kinds: season numbers, single games, and counts of games. A fourth, "other", hands
shot zones, matchups, duos, lineups, streaks, standings and similar players to the old reader, and the
model can say that a question cannot be answered, with a reason (another season or a career, playoffs,
awards or the draft, not a statistic, not recorded).

```text
question -> language model -> StatQuery (JSON that must fit a schema) -> checks -> calculation -> answer
                      \-> not answerable: declined with the reason
                      \-> "other", invalid twice, or no model: the word-matching reader (part 8)
```

The model never writes a number. `query_executor.py` checks everything in the query (names against the
season's players and teams, by surname so that "Michael Jordan" does not become Michael Porter Jr.,
statistics against the metric tables) and calculates over the same in-memory season as the fact engine.
Rates and averages use the NBA.com leaderboard minimums (58 games; FG% 300 made, 3P% 82 made, FT% 125
made), scaled to a slice of games, unless the question states a minimum of games, minutes or attempts.

The prompt (`llm_reader.py`) holds the contract, the list of statistics and ten examples written for it,
none taken from a test set. The answer must be JSON fitting the schema (structured output); a reply that
does not validate is sent back once with the error, then the old reader answers. Answers can be cached
by model, prompt version and question (`READER_CACHE`), so an evaluation can be repeated exactly.

**The chips.** On the Scout page the query is shown as chips that can be changed: kind, players or
teams, who counts, which games, conditions, measure, calculation, order and how many. "Recalculate"
sends the changed query to the executor without reading the question again. When the model declined, a
person can ask to calculate anyway. An edited answer is logged as `edited`, which also records where
readings were wrong.

**Protocol.** The StatQuery contract was written before the fourth test set was collected (part 17).
The prompt was written from the contract and tried on new questions of my own. The third set (part 14)
has been seen, so it is now development data for this reader: its numbers will be reported as such.

**Results on the third set (development data, 2026-11-30).** `run_external.py --set external --reader llm`,
openai/gpt-4o-mini, prompt reader-1, the season pinned to 2024-25 as for every evaluation. The model's readings are
kept in `evaluation/results/reader_cache.json`, so the run can be repeated exactly without the model.

| | Word-matching reader (part 14) | Language-model reader |
|---|---|---|
| Answerable questions answered right | 20 of 91 (22%) | **40 of 91 (44%)** |
| from the Hugging Face set | 5 of 35 (14%) | 25 of 35 (71%) |
| from Stathead | 15 of 56 (27%) | 15 of 56 (27%) |
| Questions that should be declined, declined | 38 of 137 (28%) | **118 of 137 (86%)** |
| Median time per question | 1.0 s | 2.9 s |
| Questions the model handed to the old reader (topic other) | - | 21 of 246 |

The model reads ordinary wording well (the Hugging Face questions, written like a person asks), and it declines what
the database does not hold: most of the gain is there. Stathead's questions do not improve: they are built from
conditions the StatQuery cannot say (streaks, spans of games, "as a teenager", "in his first 100 games", a team's
games in which one of its players did something). The model then fills in what it can and leaves the condition out,
which gives a confident answer to an easier question; the remedy is in the contract (more fields), not in the
prompt. Two of the 246 readings first failed for lack of credit; the run was repeated with the cache so that every
question has a reading.

**The same set read by Gemini (2026-12-17, part 32.1).** With gemini-3.5-flash-lite as the reader (same prompt
reader-1, same pinning), the third set gives 44 of 91 answerable questions right and 135 of 137 declined, against
40 of 91 and 118 of 137 for GPT-4o-mini: the gain in declining holds with another model, and the Stathead questions
stay hard for the same reason (conditions the StatQuery cannot say).

| Third set (development data) | Word-matching | GPT-4o-mini reader | Gemini reader |
|---|---|---|---|
| Answerable questions answered right | 20 of 91 | 40 of 91 | **44 of 91** |
| Questions that should be declined, declined | 38 of 137 | 118 of 137 | **135 of 137** |

## 17. A fourth test set, from the web

Collected on 2026-11-26 after the contract of part 16 was fixed, frozen at 21:05 UTC
(`evaluation/web_questions.py`, sha256 `260c7dc74469f27d431268c37389c5e4fb11915d7d1f6498bc6a90579c0de661`).
No system was run on it while it was collected or keyed.

| Source | Questions | What it is |
|---|---|---|
| USC text-to-SQL test file (Hugging Face) | 50 | every third of 150 questions about team games, written for another NBA database |
| StatMuse | 54 | what users typed into StatMuse, as its pages show it; every result of 12 recorded searches with one answer |
| Quizzes (Sporcle, Yardbarker) | 34 | all clues of a 2024-25 almanac and an advanced-stats quiz, and three list questions |

70 are answerable (51 checked by the first name, 13 by a number, 4 by one of several accepted numbers,
2 by every name), 64 should be declined (other seasons, playoffs, awards, data that is not kept) and 4
are left to a person. StatMuse results that ask for a whole table ("NBA player stats 2024-25"), garbled
text and near-duplicates were left out and are listed in the file. Rules were fixed before any key was
computed (in the file): no season means 2024-25, "2025" alone means 2024-25, other seasons are declined,
and an "average percentage" may be the mean of games or the season ratio.

The keys are SQL on the raw tables, as before, but several can be checked against numbers printed on
the quiz pages, which this project did not write: rebounds leader 13.9, blocks leader 2.4, FG% 70.6%,
FT% 93.3%, 3P% 45.6%, steals 3.0, most wins 68, most losses 65. All agree with the keys, including the
blocks leader, which only holds with the 58-game minimum (Wembanyama averaged more in 46 games).

**Results (run once, 2026-12-17).** The reader and the chat were final; the file's sha256 was checked against the
one above before the run (unchanged since 2026-11-26). Everything pinned to 2024-25 regular season, single-season
reader prompt reader-1, the language model gemini-3.5-flash-lite. A first start was stopped during the word-matching
step only to add a progress line per question; it had written no results. Log: `results/web_final_run.log`.

| Fourth set (138 questions, never seen) | Gemini alone, cautious | Gemini alone, guess | Platform, word-matching | **Platform, Gemini reader** |
|---|---|---|---|---|
| Answerable questions answered right (70) | 6 (9%) | 17 (24%) | 31 (44%) | **60 (86%)** |
| from USC (team games, 18) | 4 | 3 | 3 | 12 |
| from StatMuse (what users typed, 32) | 2 | 8 | 17 | 30 |
| from the quizzes (20) | 0 | 6 | 11 | 18 |
| Questions that should be declined, declined (64) | 55 (86%) | 18 (28%) | 29 (45%) | **64 (100%)** |
| Median time a question | 1.2 s | 1.2 s | 0.8 s | 1.6 s |

Results files: `web_rules`, `web_llm_gemini`, `baseline_web_cautious`, `baseline_web_guess` (.md and .json).

What this shows:
- **The platform with the model reader answers 6 of 7 answerable questions right and declines every question it
  should** (other seasons, playoffs, awards, data not kept). On the third set, which was used to develop it, the same
  reader got 44 of 91 and 135 of 137: the fourth set is easier in its wording (StatMuse users and quizzes ask for
  leaders, the third set's Stathead questions for conditions the StatQuery cannot say), so the two are not the same
  measure of difficulty, but the fourth is the one nothing was tuned on.
- **The model alone cannot do it.** Cautious, it declines most questions (104 of 138) and gets 6 of 70 right; told to
  guess, it gets 17 of 70 and answers 46 of the 64 it should decline. The same model inside the platform gets 60.
- **The word-matching reader** gets 31 of 70: right when the wording is close to its patterns, confidently wrong on
  StatMuse's terse queries ("Most Points This Season" became Tari Eason's line) and on the USC questions about team
  games.

The 10 answerable questions the platform got wrong with the model reader:

| Question | What happened |
|---|---|
| 3 Which team has the nickname 'Celtics'? / 46 Which team is based in the city of Chicago? | not statistics: declined, or all 30 teams listed |
| 19 Lowest plus-minus of the Knicks away | the model handed it to the word-matching reader (topic other), which gave points |
| 35 Highest combined FT% in a game of the Lakers / 40 Most games where both teams scored over 110 | conditions on both teams of a game: declined as not recorded |
| 50 Highest total points in a Lakers home game | the Lakers' own 140, not both teams' 261 |
| 92 Rookies' scoring since the All-Star break | a stretch of the season: declined (the live site has it, part 30; the pinned reader does not) |
| 95 "2024 2025 NBA Team Standing" | read as another season and declined |
| 131 Personal fouls per 100 possessions | declined (per-100 numbers are not kept) |
| 134 Free throw attempt rate (a player) | answered for teams |

The 4 questions left to a person (`check: judge`): 62 "highest scoring games this season" (Jokić 61, Fox 60, Giannis
59: right), 77 "highest scoring NBA games 2024-25" (Suns-Grizzlies 299: right, though each game is listed twice, once
for each team), 126 "players who scored in every game they appeared in" (a list of leading scorers, not checked game by
game: not right as asked), 97 "Celtics record vs every team" (declined: wrong, the database holds it).

**Written answers on the fourth set** (`run_generation.py --set web`, the writer of 32.7): 61 of the 70 answerable
questions were written by the model. Right as graded 57 of 61 (93%); the writer never broke a right calculated
sentence (0 of 61); citations present and valid 60 of 61; every number in a source 54 of 61. The 7 flagged are
numbers the writer worked out itself, against its rules, all of them gaps between two numbers in a source ("leads by
1.4", "0.1 ahead") or a year split from "2024-25"; none changes the answer, but they show the verdict rule of 32.7
tempts the writer to subtract. The owner check (26 of 61) misfires on the new answer form, as in 32.8. Median writing
time 1.0 s, about 1,400 tokens an answer.

## 18. Checking who a number belongs to

Part 5's check passes a real number given to the wrong player. `grounding.misattributed` pairs every
number with the player or team named last before it, in the answer and in the sources, and flags a
number that the sources give to someone else and never to the one the answer names ("Jokić averaged
30.4" when the sources say "Giannis Antetokounmpo 30.4, Nikola Jokić 29.6"). Numbers a source states
without a name, and small whole numbers (ranks, counts below 10), are not judged, to keep false alarms
rare. The owner check still runs and is counted in the evaluation, but the page no longer shows it:
on long lists and tables it pairs numbers with the wrong name and filled the space under an answer
with false alarms. Under an answer the page shows one short line only when a number is not in the
sources at all (at most three numbers), or when a citation points to a missing source.

`evaluation/run_generation.py` measures the writer (the language model that turns sources into prose):
every number in a source, no number given to the wrong owner, citations present and valid, whether the
written answer is still right when the calculated sentence it was written from was right ("broke"),
time, tokens and cost, and a sample sheet for a person to score (faithful, complete, clear, 0-2 each).
The first run wrote no answers, because `run_generation.py` imported a helper from `run_external.py`, which
switches the writer off on import (fixed). The second stopped for lack of credit: the writer asked for no maximum
length, so OpenRouter reserved the model's whole output (16,384 tokens) for each answer and refused it on a low
balance. Answers are capped (`llm_service.MAX_ANSWER_TOKENS`, 800, later 1,200 for whole lists).

**Results (2026-12-17, Gemini as the writer; details in 32.4 and 32.8).** On the third set, 57 answers were written:
every number in a source in 56 (98%), no number given to the wrong owner in 53 (93%), citations present and valid in
55 (96%); the writer never turned a right calculated sentence into a wrong answer (0 of 56). Two samples of 40 were
scored by hand (0-2): with the first writer 1.25 faithful, 1.05 complete, 1.80 clear; with the writer revised after
those scores (32.7), on 40 fresh questions answered as the live site answers them, 1.68, 1.68, 1.85. The owner check
of this part fits the first writer's sentences; it misfires on the revised answers, which name the season and team
right after a player (the number is paired with the team): there the hand scores decide (32.8). The fourth set's
written answers are in part 17.

## 19. When to answer

Every answer now carries a confidence from 0 to 1 and the signals it was made from. The strongest is
agreement: the model's query and the old reader are asked the same question; when both name the same
leader or give the same number, they rarely share the mistake. Hand-set values (`rag_service.confidence`):
model calculated and readers agree 0.95, model calculated with nothing to compare 0.8, readers disagree
0.6, old reader calculated 0.5 (0.45 after a fallback), documents only 0.3, declined or asked back 0.
The page warns when the readers disagree, after a fallback, and for answers assembled from documents.

`evaluation/selective.py` draws risk against coverage: answering only above a confidence, how many
questions are answered (coverage) and how many of those answers are wrong (risk); AURC is the area under
that curve, lower is better. Answering a question that should be declined is wrong. It can also learn
the weight of each signal (logistic regression) on a seen set and report it on a held-out one.

The old reader on the third set (after seeing it):

| Answer when confidence is at least | Coverage | Risk |
|---|---|---|
| 0.50 (calculated answers only) | 60% | 86% |
| 0.30 (everything it answered) | 81% | 89% |

AURC 0.705. Its confidence hardly separates right from wrong: the old reader is confidently wrong on
outside wording, which is what the language-model reader has to improve.

The language-model reader on the same set (development data):

| Answer when confidence is at least | Coverage | Risk | Right | Wrong |
|---|---|---|---|---|
| 0.95 (both readers agree) | 5% | 73% | 3 | 8 |
| 0.80 | 6% | 71% | 4 | 10 |
| 0.60 (the readers disagree) | 31% | 49% | 36 | 35 |
| 0.45 | 39% | 56% | 39 | 49 |

AURC 0.209, against 0.705: most of the gain is that it declines far more of what it should. But the hand-set order is
wrong at the top: **when both readers agree, the answer is wrong 8 times in 11.** The 11 show why. Both readers drop
the same condition that the database does not hold ("on the player's birthday", "that didn't start the game", "as a
teenager", "in a player's first 100 career games") and then calculate the same easier question, so they agree.
Agreement catches a misreading; it cannot catch a condition both readers ignore. A signal is missing for that: the
words of the question that no field of the query accounts for.

**On the fourth set (held out, Gemini reader, 2026-12-17).** 134 graded questions (the 4 left to a person are out).

| Answer when confidence is at least | Coverage | Risk | Right | Wrong |
|---|---|---|---|---|
| 0.95 (both readers agree) | 23% | 3% | 30 | 1 |
| 0.80 | 26% | 6% | 33 | 2 |
| 0.60 (the readers disagree) | 44% | 5% | 56 | 3 |
| 0.45 | 46% | 6% | 58 | 4 |

AURC 0.020 with the hand-set confidence (word-matching reader on the same set: 0.484). Here agreement does what it
was meant to: 30 of 31 agreeing answers are right. On the third set it failed because both readers dropped the same
unheld condition; the fourth set has fewer such conditions, and the model declines most of them. The weights learned
on the third set (`selective.py --fit external_llm_gemini.json --test web_llm_gemini.json`) give AURC 0.015, a small
gain that does not change the order much (learned weights: retrieved +0.27, conditions +0.22, agreement +0.20 or
+0.11, word-matching calculated -0.24, intercept +0.71). The hand-set confidence stays: its gain is within a few
questions, and it is easier to explain. Little is left to gain: of the 62 questions it answered, 58 are right.


## 20. Two pages for the defence

**How it works** shows the pipeline, runs one question through both readers and the four retrieval
methods side by side (part 4's finding, live: embeddings find the right document but cannot rank or
filter), and shows the headline results read from `evaluation/results`.

**Judge similar players** is a blind test of part 9. A regular player (40 games, 20 minutes) is shown
with two lists of five similar players: the learned measure and the twelve averages used before, in
random order; the page never learns which is which. People choose the list that is more alike, or "about
the same". `evaluation/judge_similarity.py` reports how often each method wins and a sign test; since
one person's answers are not independent, also per person. 10 to 15 people judging 10 players each is
enough to detect a clear preference.

## 21. Next

1. Run the language-model reader on the third set (development), then once on the fourth set, with the
   old reader alongside; fit the confidence weights on the third set and report them on the fourth.
2. Measure the writer with `run_generation.py`, and have a person score the sample.
3. Run a short study (`ASK_LOG_SOURCE=study`): questions, verdicts and blind judgments from other people.
4. Compare a larger or multilingual embedding model for paraphrases.
5. ~~Compare seasons in one answer ("did he improve?")~~: done, part 23. Next: predict next season from them.

## 22. Seasons and playoffs

Since 2026-11-27 the database holds 2023-24, 2024-25 and 2025-26, each with its regular season, play-in
and playoffs. Play-in and playoff games are in `postseason_<table>` with a `season_type`, never mixed with
the regular season; play-in games do not count toward the playoffs, as on NBA.com. Documents and vectors
(parts 2 and 9) exist for each regular season; the projection of part 9 was learned on 2024-25 and is
applied to the other seasons unchanged.

**Scope.** Every request names a season and a kind of games (`?season=2024-25&type=playoffs`;
the site opens on the 2025-26 regular season). `app/core/scope.py` turns it into the tables and the
condition every query uses, and the in-memory tables and the cache keep one copy per scope. Scores,
fit and lineups always use the regular season of the chosen year (playoff samples are too small);
matchups follow the playoffs too. The All-Star break is read from each schedule (the longest gap in
February), not written into the code.

**The chat.** The reader also names the season and the kind of games (`season`, `season_type` in the
StatQuery): "last season", "the 2024 playoffs", "in the play-in". Since 2026-11-28 a question that names none
is about the current season, and questions across seasons are answered (part 23). Careers before 2023-24 and
other seasons are still declined.

**The evaluations are unchanged.** The frozen test sets were labelled when the database held one season,
so "playoffs" and "last season" are labelled *decline* there. Every evaluation script pins the 2024-25
regular season (`pin_season`), and then the reader gets the schema, the prompt, the ten examples and the
cache key of before, byte for byte ("reader-1"); the extra fields and prompt ("reader-2") exist only on the
live site. Checked: the schema is identical to the committed one, and the fact evaluation on the dev split
gives the same 40 answers, word for word, before and after the change.

## 23. Training on three seasons

Since 2026-11-28 the learned parts use all three seasons, and the chat answers questions across them.

### Similarity, learned again

Part 9 learned the measure from 2024-25 alone. `training/train_similarity_seasons.py` learns it from every
season: 536 players, 1,137 player-seasons (at least 30 games), 577 pairs of a season and the next. Each
season is measured against its own league (its own mean and spread), so a league that shoots more threes
every year does not make players of one season look alike.

Three seasons allow a test one season cannot give: **next season**. A player's whole season is compared
with everyone's next season; the right answer is his own. Tests are on players the method never saw (5
folds, split by player, so no season of a test player is trained on).

| Method | Odd/even games | First/second half | Next season first | Next season in top 5 | Same position |
|---|---|---|---|---|---|
| 12 averages (before part 9) | 0.400 | 0.257 | 0.291 | 0.539 | 0.596 |
| 42 features, no learning | 0.838 | 0.686 | 0.743 | 0.894 | 0.632 |
| learned on 2024-25 only, 24 dimensions (part 9) | 0.954 | 0.699 | 0.655 | 0.844 | 0.645 |
| learned on all seasons, 24 dimensions | 0.954 | 0.711 | 0.659 | 0.850 | 0.647 |
| learned on all seasons and next-season pairs, 24 dimensions | 0.935 | 0.791 | 0.805 | 0.934 | 0.655 |
| learned on all seasons and next-season pairs, 32 dimensions (used) | 0.934 | 0.798 | 0.821 | 0.935 | 0.659 |
| the same, style only, 24 dimensions (used) | 0.884 | 0.760 | 0.800 | 0.939 | 0.657 |

What this says:

1. **More seasons of the same kind of training add little** (0.655 to 0.659 on next season). Three times
   the data does not help when the lesson is the same: odd and even games of one season.
2. **Teaching it what stays the same from one year to the next helps a lot** (0.655 to 0.805). The two
   halves of a pair are now also a player's season and his next one, so the measure learns which numbers are
   a player's own and which change with role, team and age. The first/second-half test, which it was not
   trained on, rises too (0.699 to 0.791).
3. It is slightly worse at telling a player's odd games from his even games (0.954 to 0.935): numbers that
   are stable inside one season but not across seasons now count less. That is the right trade for a
   measure that compares players over several seasons.
4. The plain 42 features already find the next season 74% of the time; part 9's learning was *worse* than
   no learning on this test (0.655), because it had learned to trust numbers that only hold within one year.

The size (32) and the method were chosen on these cross-validated numbers, so they are slightly optimistic.
The part-9 model is kept as `models/similarity_2024-25.npz`, and `training/train_similarity.py` still
reproduces part 9. The archetypes were learned again over all player-seasons (8 groups, silhouette 0.127,
lower than 0.17 before: more seasons, more players between roles); their short names are in ROLE_NAMES.

**How much should an earlier season count?** A player is now described by all his seasons up to the one
shown, the latest counting most. The weight is measured, not chosen: 2024-25 with 2023-24 mixed in at
weight d, which mix finds the player's own 2025-26 season? (224 players with all three seasons.)

| Weight d of the season before | Own 2025-26 first | MRR |
|---|---|---|
| 0 (latest season only) | 0.833 | 0.887 |
| 0.25 (used, with minutes) | 0.842 | 0.893 |
| 0.5 | 0.826 | 0.881 |
| 1 (all seasons equal) | 0.790 | 0.855 |
| 2023-24 alone | 0.600 | 0.705 |

An older season helps a little at a quarter of the weight and hurts at equal weight; a season two years
old alone is a poor description. Weights are d to the power of how many seasons back, times
minutes / (minutes + 1000), so a short season counts less: a player with full seasons is about 76% 2025-26,
19% 2024-25 and 5% 2023-24. The page says which seasons were mixed and how much each counts. The gain over
the latest season alone is small (0.887 to 0.893); the larger effect of the mix is that a player who missed
most of the season is still described by his earlier seasons.

The site uses the mix for similar players, "younger" and "better" versions and suggestions ("All
seasons", the default; "This season" gives the old one-season search). The blind test of part 20 stays
within one season, so both of its lists are compared on the same footing.

### Head to head and history

`app/services/history_service.py` reads the box scores and matchups of every season, regular season,
play-in and playoffs apart: the teams of each player in date order (a trade splits a season), teammates
(played in the same game for the same team), every game two players played against each other, and the
matchup tracking between them. The compare page's head to head has "All seasons": wins and averages in
every meeting, season by season, the seasons they were teammates, and the guarding numbers added up (each
scorer's usual rate is his own in each season, weighted by possessions).

### The chat across seasons

A question that names no season is about the **current season** (2025-26), whichever season the page shows,
and the answer adds one line on the earlier ones: "Nikola Jokić 12.9 rebounds per game ... Earlier
seasons: 2024-25 Domantas Sabonis 13.9; 2023-24 Domantas Sabonis 13.7."

The StatQuery has three more fields on the live site (`span`, `seasons`, `roster`), read by the language
model with six more examples ("reader-3"):

| Question | Read as |
|---|---|
| "How has Anthony Edwards' scoring changed over the last three seasons?" | span each: the same calculation in every season, side by side |
| "Who has the most triple-doubles over the last three seasons?" | span all: the seasons added up; averages need 58 games a season |
| "Most improved three-point shooter from last season" | span change: only players who qualify in both seasons |
| "Have Kevin Durant and Devin Booker played together?" | topic roster: teammates, when, where, and their net rating together |
| "Which of LeBron James' former teammates play for the Mavericks now?" | roster former_teammates, now on the Mavericks |
| "Which players were traded during the 2025-26 season?" | roster changed_teams |

`app/services/season_span.py` runs every season with the one-season executor inside that season's scope,
so the numbers are the ones the season pages show. Season-only statistics (ratings, usage, scores) are not
added up across seasons, because they are published one season at a time; the answer says to ask for each
season. Without the language model, the word reader understands "last season", "2023-24", "the 2024
playoffs" and roster questions, and declines other questions across seasons with that reason.

**The evaluations are still unchanged.** A pinned evaluation (one season) sees none of this: the schema,
the prompt and the ten examples are byte for byte those of reader-1 (checked against the committed
version: the hash of the messages is the same, b63b95ac2d263a8f). Unit tests in `tests/test_seasons.py`.

**Checked by hand, not evaluated.** 16 questions of my own covering every new kind were run through the
language-model reader. The first run showed one real error: the model had to name a season, so "Have Kevin
Durant and Devin Booker played together?" was read for 2025-26 only and answered "no" (they were
teammates in 2023-24 and 2024-25). The season can now be left empty, meaning "none named"; after that all
16 were read and answered correctly. These questions shaped the prompt, so they are development data; an
independent test of questions across seasons is still to be collected.

### Limits

- Totals "while on a team" across seasons count the seasons a player ended on that team.
- Roster answers know only these three seasons: "former teammates" means since 2023-24.
- The similarity weights were fitted on one triple of seasons (2023-24, 2024-25, 2025-26).

### Commands (backend/)

```text
python training/train_similarity_seasons.py   learn the measure on every season; writes models/similarity.npz
python scripts/build_style_vectors.py         store every season's vectors again (resizes the columns if needed)
python -m unittest discover -s tests -t .
```

## 24. Parts of the game, judgements and team advice (reader-4)

On 2026-11-29 two kinds of questions were still failing on the live site. "Who scored the most points in 4th
quarters this season?" was declined as "not recorded", or answered by the word reader with field goals only (or,
for "clutch", with whole-game points per game: an answer to another question). "Who should the Lakers sign?" was
declined as "not a statistic". Neither was a missing skill of the model. Its instructions told it to decline
both. The data for players by quarter was also missing.

**Nothing was fine-tuned.** "Training" here means teaching the reader new kinds of questions: a field in the
contract, the rules in its prompt, and examples. The model still only fills in a query and never writes a number.

### What changed

| Piece | Change |
| --- | --- |
| Contract (`stat_query.py`) | `part`: game, q1-q4, first_half, second_half, overtime, clutch, last_2_minutes, any_quarter. Topic `opinion`. Both only in the multi-season schema. |
| Data (`scripts/ingest_season.py parts`, `schema_parts.sql`) | `player_part_stats`: NBA.com's quarter, half, overtime and clutch splits, season totals (free throws included). `team_part_stats`: team clutch time. About 11 calls a season. |
| Teams by quarter | Already in `team_period_scores`, game by game. Quarters, halves and overtime work with every game filter, and single quarters can be ranked ("most points in a quarter"). |
| Calculation (`game_parts.py`, `query_executor.py`) | The part frames have the columns of the whole-game frames, so every statistic is calculated the same way. Made-shot minimums for percentages are scaled to the part's share of a season's field goals. Ratings and scores are refused for a part. |
| Judgements (`opinion_service.py`, `OPINION_PROMPT`) | The numbers behind a view: season lines, the site's percentile scores, team record and ratings, the squad's strongest and weakest skills. The writer gives a view, cites every number and says what numbers cannot show. Confidence 0.5. |
| Team advice | Topic `other`, answered by the existing team-needs model (`recommend_service.team_targets`). The word reader now also finds lower-case team names that are not ordinary words ("lakers", not "heat"). |
| Honest failure | Clutch time, last 2 minutes and a player's overtime are declined with "not loaded yet" instead of being answered by the word reader, which would ignore the part. |

Definitions follow NBA.com. Clutch time is the last 5 minutes of the fourth quarter or overtime with the score
within 5 points; last_2_minutes is the same with 2 minutes. Per game means over the games played in that part.

Still declined: award winners, the draft, contracts and salaries, injuries, character, news and rumours, and a
player's numbers in one quarter of a single game (NBA.com's splits are season totals).

### The evaluations are still unchanged

The pinned single-season reader (reader-1) sees none of this. Its messages and schema were compared with the
committed version and are identical. The word reader's exact quarter numbers are also used only on the live site,
because the fourth test set was labelled when "a player's points by quarter" counted as not recorded. Run that set
with the final reader, as planned.

### Checked by hand, not evaluated

About 15 questions of my own (none from a test set; the prompt's examples use other wording than the questions
tested) were run through the live site. Two real errors were fixed. A clutch question fell back to whole-game
points per game. "Are the Knicks a real contender?" was read as a judgement and declined anyway. These questions
are development data. Player quarter and clutch questions can only be checked after the `parts` step has run.

### Commands (backend/)

```text
python scripts/ingest_season.py --season 2025-26 parts              each season: 2023-24, 2024-25, 2025-26
python scripts/ingest_season.py --season 2025-26 parts --postseason the play-in and the playoffs
python -m unittest discover -s tests -t .                           tests/test_game_parts.py
```

## 25. The Scout page: the answer as it is made, and a question library

**Streaming.** `POST /ask/stream` gives the same answer as `POST /ask`, as server-sent events while it is made.
The page shows each step as "thinking": reading the question, the query the model filled (kind, measure, part of
the game, season), the calculation, the sources found, the writing and the number check. Then it types out the
answer as the model writes it. The steps are what the system really does (`rag_service._step`), not reasoning
written after the fact, and they are kept with the conversation. Without a listener (the evaluations, `/ask`)
nothing changes.

**The season comes from the question.** The Scout chat has no season picker. A question that names no season is
about the current one, as before (part 22). Every visit opens a new conversation, and the earlier ones stay in the
list.

**Question library and test mode.** Any premade question can be asked at any point of a chat: examples, and
the 402 questions of the three used test sets (`app/services/test_library.py`). In test mode a question is answered
exactly as the evaluation answers it: `scope.pin_request` gives that one request the 2024-25 regular season and
reader-1, with no earlier questions. Then the answer is graded against its key with the rules of `run_facts.py`.
Keys run on temporary views over a connection of their own (no pool), so the live site never sees them. Test
questions are never written to the question log, which holds the questions of real people (part 15).
The fourth set (`web_questions.py`) is **not** listed. Asking its questions one by one and fixing what fails would
turn it into development data, and it is kept for the final run. A unit test checks that none of its questions
is listed.

**Clutch time on every page.** `/players/totals` carries clutch time and fourth quarters (`clutch_points`,
`clutch_fgm`, ...; null until the `parts` step has run), so the shared statistics list (`frontend/src/stats.ts`, group
"Clutch") offers clutch points, clutch FG%, clutch true shooting, clutch plus-minus, clutch minutes and
fourth-quarter points in the player table, Top players, Stat Explorer, Compare and the team roster. Player pages
get a "By quarter and in the clutch" panel; until the splits are loaded it shows field-goal points per quarter from
the shot chart and says so. Team pages get points scored and allowed per quarter, half and overtime, ranked, from
the line scores already held, and clutch time once loaded.

## 26. Clutch time from the play-by-play, and whether it helps the similarity model

**Why.** NBA.com publishes clutch numbers (the last 5 minutes of the fourth quarter or overtime, score within 5) as
season totals only. The similarity model (parts 9 and 23) learns from two views of the same player, his odd and his
even games, so a feature can only be tried if it can be counted game by game. The shot charts alone cannot do it:
without the timing of free throws, 43% of the shots in the last 5 minutes have an unknown clutch status (part 24).

**Counting it.** `app/services/clutch_pbp.py` reads each game's play-by-play (3,690 regular-season games of three
seasons, downloaded once to `data/pbp/`). An event counts when the clock shows 5:00 or less in the fourth quarter or
overtime and the score before it is within 5. Who is on the court is followed from the substitutions. NBA.com does
not list who starts a period, so a player is taken to start it when his first row of the period is not his coming
in. `scripts/build_clutch_games.py` writes one row per player and game to `data/clutch/<season>.csv.gz`.

**Checked against NBA.com.** Each player's season totals, against NBA.com's clutch splits (`player_part_stats`):

| Season | Players | Points, shots, free throws, rebounds, turnovers | Assists | Minutes |
|---|---|---|---|---|
| 2023-24 | 469 | exact for 99.8-100% of players | exact for 100% | 2.5% short in total, correlation 0.9998 |
| 2024-25 | 498 | exact for 100% | exact for 99.8% | 2.7% short, correlation 0.9998 |
| 2025-26 | 492 | exact for 99.8-100% | exact for 100% | 2.2% short, correlation 0.9999 |

The minutes are a little short because a player who starts a period and is never named in it is missed. The
counting statistics are exactly NBA.com's.

**The features.** Four, each pulled toward the league's value the less clutch time a player had
(`style_model.clutch_features`):

| Feature | What it is | Prior |
|---|---|---|
| clutch_trust | his share of his team's clutch minutes, in the games he played | 10 minutes |
| clutch_usage | the share of his team's plays (shots, 0.44 free throws, turnovers) he finishes while on the court | 10 plays |
| clutch_ts | clutch true shooting | 15 attempts |
| clutch_ast | clutch assists against his own plays | as ast_share |

**The test.** The protocol of part 23, unchanged: 5 folds by player, the same learned methods with and without the
four columns, and the rule set before the run: the clutch features join the model only if the next-season test
improves (`python training/train_similarity_seasons.py --clutch`, results in
`evaluation/results/similarity_clutch.json`; it does not touch the model).

| Method | Odd/even | First/second half | Next season first | Next season top 5 |
|---|---|---|---|---|
| all seasons + next-season pairs, 32 dims (the site's model) | 0.934 | 0.798 | **0.821** | 0.935 |
| the same, with clutch | 0.936 | 0.799 | 0.818 | 0.935 |
| all seasons + next-season pairs, 24 dims | 0.935 | 0.791 | 0.805 | 0.934 |
| the same, with clutch | 0.937 | 0.790 | 0.803 | 0.934 |
| all seasons + next-season pairs, 16 dims | 0.931 | 0.752 | 0.745 | 0.920 |
| the same, with clutch | 0.930 | 0.755 | 0.743 | 0.923 |
| all seasons, 32 dims | 0.954 | 0.722 | 0.672 | 0.853 |
| the same, with clutch | 0.956 | 0.720 | 0.672 | 0.847 |

**Result: not adopted.** Every difference is under one percentage point (a few players of 577 next-season pairs), in both directions. The learned
projection shows why: it gives clutch true shooting and clutch assists almost no weight (0.1-0.3, against a median
of about 2 for the other features), because over a season's 30 to 150 clutch minutes they are mostly noise. It gives
clutch trust some weight, but trust repeats what minutes and usage already say: the players a coach keeps on the
floor at the end are his starters and his main scorers. So, measured: how a player plays in the clutch is not a
stable trait beyond how he plays in general, at least with three seasons of data. The model stays as in part 23.
The per-game clutch rows remain useful for the pages (exact clutch numbers per game), and for a later study with
more seasons.

## 27. Questions a single number does not settle: both sides, and replacing a player

**Players or teams?** "Who scored the most points in the fourth quarter this season?" says neither. The reader had
learned "who" means a player, which is the usual reading for whole games but a guess for a quarter, a half or the
clutch, where team numbers are just as natural. On the live site such a question (a ranking for a part of the game,
nobody named, no filter only one side has, a statistic both keep) is now calculated for both, players first, and
the page offers the two narrower questions ("Which player ...?", "Which team ...?") as buttons
(`rag_service._both_sides`, `fact_engine.players_and_teams`). Whole-game questions are unchanged.

**Replacing a player.** "Who would be a good signing for the Lakers to play next to Luka Dončić and have the same
influence as LeBron does, because LeBron is leaving?" names a team (the buyer), a player who stays and one who
leaves. `fact_engine.replacement_roles` tells them apart by the words nearest each name: "next to", "alongside",
"with" before a name make a partner; "replace", "same influence as", "instead of" before it, or "is leaving",
"'s role" after it, make the one who leaves. With one name, he is the one who leaves.

`recommend_service.replacement` then scores every player not on that team (30+ games, 20+ minutes a game):

| Part | Weight | What it measures |
|---|---|---|
| plays like him | 45% | the learned similarity to the player who leaves, over his seasons (part 23) |
| his level | 35% | the overall score (part 6), capped at his: being better earns nothing extra |
| fit next to the partners | 20% | the ideal-teammate rule: covers their weak skills, minus overlap on the ball and the same position |

Each part is standardised over the candidates before it is weighed. The weights are a judgement, not learned:
there is no record of good and bad signings to learn them from, so they are written down here and shown in every
answer. The answer also says which skills the team loses most without him (the squad's minutes-weighted skills with
and without him, `team_needs(..., without=...)`), and where he himself would rank on fit. For the Lakers example the
list is Scottie Barnes, Stephon Castle, Jalen Johnson, Jalen Williams, Paolo Banchero, Julius Randle: big creators
like LeBron. LeBron himself would rank 238th of 244 on fit next to Dončić, because two players who both need the
ball overlap; the fit part says that honestly rather than hiding it. Contracts, salaries, injuries and who is
really available are not in the database, and the answer says so.

The language-model reader (prompt "reader-5", live site only) reads such questions as topic "other" with the team
and both players named, and hands them to this calculation. reader-1, which the evaluations use, is byte for byte
the one of the last commit (checked by building its messages and schema from both versions of the code).
Hand-checked on four wordings (`tests/test_game_parts.py`), development data only.

## 28. Follow-ups that point into the answer (reader-6)

A conversation showed the gap: "Most points by a team in one quarter" was answered correctly (the Miami Heat, 53 in
the first quarter against the Charlotte Hornets on 7 November 2025), but "which players scored those 53 points?"
was not. Two things were missing.

**The reader never saw the answers.** It got the earlier *questions* of the chat, so "those 53 points" pointed at
nothing. Now `chat_service.answer_before` gives it the last answer in short: the text without the [n] marks, and the
first six rows of its table, which hold the names, opponents, days and quarters a follow-up can point at. It goes
into the reader's message as "(The answer to the last question: …)".

**One game could not be asked about.** A query had no field for a day, and players' quarter numbers were season
totals only (part 24). The StatQuery got `dates` (only the games on these days), and a player's quarter, half or
overtime in the games of one day is now counted from that game's play-by-play (`game_parts.player_game_rows`,
part 26's files). Minutes and plus-minus are left missing there, because that needs who was on the court. For the
example the nine Heat players add up to exactly 53, and the Hornets' seven to 33, as in the box score. The answer
names the game once and adds the total ("Together 53 points").

**The model is not reliable on vague follow-ups.** gpt-4o-mini read "which players scored those 53 points?" right,
but "and the Hornets in that quarter?" went wrong in different ways on different tries. With one worked example in
the prompt it copied that example's teams and day (the Denver Nuggets on 12 January) into unrelated follow-ups;
without it, it answered about the team instead of its players. Two different examples, placed in the middle of the
list, fixed the main question but not every wording. Two deterministic aids were added rather than more prompt
tuning:
- a team never plays itself: an opponent that is also the team asked about is dropped (a follow-up kept the old one);
- `rag_service.follow_ups`: when an answer is about one game (the first row of its table has a day, and a team or a
  player), the page offers questions about that game written out in full ("Which Miami Heat players scored in the
  first quarter against the Charlotte Hornets on 7 November 2025?", the other side, the whole game). Asked as they
  stand, they leave nothing to resolve; even the word-matching reader answers the whole-game ones.

Prompt "reader-6" (live site only). reader-1, which the evaluations use, is byte for byte the committed one (its
messages and schema hashed from both versions of the code: identical). Tests: `tests/test_follow_ups.py`.
Hand-checked on one conversation of four questions, development data only.

**Without the language model.** When the OpenRouter credit ran out, the word-matching reader answered "most points by
a team in one quarter" with points per game, the wrong question. It now knows that question (single quarters of
every game ranked, `rag_service._TEAM_QUARTER`, only when the question says "team"), and it reads back the offered
follow-ups ("Which Miami Heat players scored in the first quarter against …"), whose wording is ours
(`rag_service._offered`). So the whole conversation above works with or without the model.

## 29. Every play, any day, and a chat that remembers (2026-12-01)

**Why.** The aim was a chat ready for any question the data can answer: player and team numbers, single plays such
as a buzzer-beater, one game, any stretch of the season. With the OpenRouter credit spent, the live site answers
with the word-matching reader, so that reader was tested first. Eighty-five questions of my own were asked, written
for this and taken from no test set (scratch files, not kept). Before the work below, about 40 of them got a wrong or
empty answer:
- **Single plays did not exist.** Buzzer-beaters, game-winners, the longest shot, comebacks, lead changes, technical
  fouls, and-ones and the first basket got "which statistic?" or the wrong ranking. "Who got the most technical
  fouls?" ranked all fouls; "which team hit the most game-winners?" listed the highest-scoring games.
- **A day with a year chose the wrong season.** "Christmas 2024" and "October 22, 2024" were declined ("the database
  covers 2025-26 only"), and "Warriors record in January 2025" was counted in January 2026.
- **Slices of games were dropped without a word.** These were answered for the whole season: between two days, after
  the All-Star break, back-to-backs, "when trailing at halftime", "against teams over .500", "against the West".
- **Bugs.** "Who shot the best from three with at least 200 attempts?" listed the worst shooters first ("at least"
  was read as "least"). "Who scored 50 points in a game?" was read as a 50-point *average* ("nobody"). "Most points
  in a losing effort" gave season averages. Player streaks ("30-point games in a row") were answered with team
  winning streaks.

### 29.1 The play-by-play index

`scripts/build_plays.py` reads all 3,959 downloaded games once (part 26's files: three regular seasons, play-ins
and playoffs) and writes two files a season to `data/plays/` (about 3.8 MB and 40 KB; git-ignored, like the
play-by-play):
- **plays**: every made field goal and free throw, every miss in the last two minutes of the fourth quarter or
  overtime or in the last 3 seconds of any period, and every technical foul, flagrant foul and ejection of a player.
  Each row has the clock and the score before and after, from the shooting team's side.
- **games**: one row per team and game, with the final score, the largest lead and deficit, the lead changes, the
  times tied and the longest run.

Each play is checked once against the game's later events. These definitions are fixed in `plays.py` and repeated in
every answer:

| Term | Definition |
|---|---|
| buzzer-beater | a made field goal with 1.0 second or less on the clock, the last shot of its quarter or overtime |
| go-ahead | a made shot or free throw that put the team in front, from tied or behind |
| game-winner | the winning team's last go-ahead field goal (it never trailed or was tied again), in the last 24 seconds of the game; a question may name another window ("in the last minute") |
| forced overtime | the tying score that ended the fourth quarter (or an overtime) level |
| and-one | a made field goal followed, at the same moment, by one free throw ("1 of 1") of the same player |
| lead changes, times tied | the times the team in front changed (ties in between included); the times the score became level after the first basket |
| run | points scored by one team in a row, without the other scoring |
| technical fouls | the ones counted against a player (unsportsmanlike, double technicals for both players); team, coach, delay-of-game, defensive-three-seconds and flopping technicals are left out |

**Checked.** The play-by-play ends on the box score's final score in 3,957 of 3,959 games. The index matches the
public record of known plays. Tyrese Haliburton's 2025 playoff shots come out with their clocks:
- the game-winner at Cleveland on 6 May, a three with 1.1 seconds left;
- the shot at the buzzer that forced overtime against the Knicks on 21 May;
- the Finals Game 1 winner on 5 June, with 0.3 seconds left.
The longest made shot of 2024-25 (Nikola Jokić, 66 feet, end of the third quarter on 23 January 2025) is also the
longest in NBA.com's shot charts, a separate feed. Anthony Edwards leads 2024-25 in technical fouls, as was reported
at the time. The counts can be a little above the league's: a technical the league rescinded later is still in the
play-by-play.

### 29.2 Questions about plays and games (`play_facts.py`)

The reader recognises the words for each play (buzzer-beater, game-winner, go-ahead, game-tying, sent to overtime,
the last shot, the longest shot or half-court shot, and-one or four-point play, the first basket) and the words for a
game's flow (comeback, blown lead, largest lead, lead changes or ties, run, double or triple overtime). It then filters
by everything else the question says: the player, the team or the two teams of a game, the opponent, the day or
stretch, home or road, the quarter.
- **Rankings**: "Who has the most game-winners?" counts per player or team.
- **Lists**: "Did Curry hit any game-winners?" lists each play with the day, the opponent, the clock and the score
  before and after, so it can be checked on the game page's play-by-play.
- **Counts against a threshold**: "Did the Knicks blow any 20-point leads?" gives "no; the biggest was 19, at San
  Antonio on 31 December 2025".

### 29.3 Days and stretches of the season (`when.py`)

**Dates.** A date names its season, and its kind of games, in any spelling: "March 14, 2025", "14 March 2025",
"2025-03-14", "14/3/2025", "Christmas Day 2024", "December 2024". "June 22, 2025" is a playoff day (the 2025 Finals
Game 7), found by checking which kind of games was played that day. A day without a year belongs to the season
being asked about.

**Stretches** of the season:
- between two days or months;
- since, after, before or through a day;
- before or after the All-Star break. The break is not stored: it is the longest gap between game days in February,
  read from the schedule. "The first half of the season" means before it, and the answer says so.
- after the trade deadline (the league's announced dates, written in the code because they are not in the database);
- opening night, the first or last week of the season.

**Other filters:**
- rest days, worked out from each team's schedule (a back-to-back is the second night, no day off);
- playoff rounds, from the playoff game id (`0042400401` is 2024-25, round 4, series 0, game 1).

**Situations and opponents.** Four kinds of filter, applied to both team and player questions:
- a situation in the game: "when trailing at halftime" or "when leading after three quarters", from the score by
  quarter;
- the opponent's conference ("against the West");
- the opponent's strength ("against teams over .500", by the final regular-season record; "against playoff teams",
  by the playoffs held);
- a teammate in or out ("the Lakers' record without LeBron James", "Austin Reaves without LeBron"), from the box
  scores.

On a slice, team records are ranked by winning percentage, because teams play different numbers of such games.

**Players are counted with the team they played for in those games**, not the one they finished the season with.
Before this, Anthony Davis was missing from the Lakers' January 2025 games, because he ended the season in Dallas.

### 29.4 Other answers on the live site (`live_facts.py`)

- **The champion and playoff series**, from the game ids. For example: "Who won the 2025 title?" (Thunder 4-3 over
  the Pacers), "Who won the West finals?", "How did the Knicks do in the 2025 playoffs?" (series by series), "Which
  teams played in the 2025 play-in?".
- **Player streaks**: games in a row with a condition (30 points, a double-double, a made three). This counts the
  games he played, as the league counts them.
- **The last or first time**: "When did the Celtics last lose?", "When did Curry last score 40?". With no season
  named, every season and kind of games held is searched. "The last time the Lakers beat the Celtics" is 23 January
  2025, because both 2025-26 meetings were losses.
- **One game**: the final score, the score by quarter and at halftime, three leaders a side, the largest leads, lead
  changes and the game-winner. Also a player's line in one game ("On 25 December 2025 ... Luka Dončić had 25 points").
- **Clutch time, overtime and a quarter of one game**, without the language model. The word-matching reader fills in
  the same structured query the model would (part 16) and the same calculation runs. "Who made the most threes in
  clutch time?" and "who scored the most in the fourth quarter of Game 7?" (counted from that game's play-by-play).
- **Questions across seasons** ("LeBron's points per game each season", "who improved most in assists from last
  season") are read the same way, instead of being declined when the model is unavailable.

### 29.5 A chat that remembers (`conversation.py`)

**What it stores.** Each answer leaves a short memo of what it was about:
- the players and teams the question named;
- the ones the answer named, in order (the leader first, then the rows of its table);
- the one game it was about;
- the season and kind of games;
- what was counted, and the stretch of games.

The memo is kept with the turn in `chat_messages`, so a conversation remembers across messages, reloads and devices.
The next question is read against the memos of the last eight turns before anything else reads it. The question
as rewritten is shown on the page as "understood", so a wrong guess can be seen.

| The question | Read as |
|---|---|
| "How many assists did he have?" after "Who scored the most points in the 2025 playoffs?" | "How many assists did Shai Gilgeous-Alexander have in the 2024-25 playoffs?" (he = the answer's leader; the season stays) |
| "And in the regular season?" | the question before, in the 2024-25 regular season |
| "What about the second one?" | the second row of the last list |
| "Who scored the most points in that game?" | the game of the last answer, written out with both teams and the day |
| "Who took the last shot?" after a question about one game | the same game |
| "How many did he hit in the playoffs?" after "Who hit the most game-winners in 2024-25?" | "How many game-winners did Trae Young hit in the playoffs in 2024-25?" ("Trae Young did not play in the 2024-25 playoffs") |
| "How did they do at home?", "And against the Celtics?" | the team of the conversation, and the question before for those games |
| "How many blocks did he have in March?", two questions after one about Wembanyama | Wembanyama: "he" reaches back past a question about a team |
| "What did I ask before?", "What did you say about the Celtics?", "Repeat the last answer" | answered from the memos |

**Without the model, too.** The language-model reader still gets the earlier questions and the last answer
(reader-6). The memory is for the word-matching reader, which answers today.

**"Those points."** A conversation on the page showed a gap. After "Most points by a team in one quarter" (the Miami
Heat, 53 in the first quarter against the Charlotte Hornets on 7 November 2025), "who scored those points for the
heat?" was answered with the season's top scorers. Three things were missing:
- **The memo kept no game for a ranking.** It now keeps the game of the answer's first row, with its team, opponent,
  day and quarter.
- **"Those points", "that quarter" and "in that game" did not point back.** They now point to the remembered game.
- **"the heat" in lower case was not a team.** It is now, inside a follow-up about a Heat game. A new question counts
  an ordinary-word nickname only where only a team fits ("for the heat", "did the heat", "the heat's"), never in
  "bring the heat".

The follow-up is written out in words the readers already know: "Which Miami Heat players scored in the first quarter
against the Charlotte Hornets on 7 November 2025?". That question is counted from the game's play-by-play: nine
players adding up to exactly 53, the quarter's score. Then:
- "and the hornets?" swaps the two sides (33 points);
- "that quarter" and "that game" without a team mean both teams;
- "those points" mean the leading team's;
- a named player keeps his own team: "how many rebounds did he have in that game?".

**When the model has no credit**, the reader no longer asks it on every question and waits for the failure
(`llm_reader.available`). After an HTTP 402 it is left alone for 10 minutes. Until then the answers stop carrying the
warning that the model "could not use this question".

### 29.6 The language model and the evaluations

**Prompt "reader-7"** (live site only). Single plays are no longer declined as "not recorded": they are topic "other",
which the play-by-play answers. When the model is available again, the questions the structured query has no field
for go straight to the word-matching reader (`rag_service.rules_first`): plays, stretches of the season, rest,
situations in games, the opponents' strength, a teammate in or out, streaks, "the last time".

**The evaluations are unchanged where they should be.** Everything above is live-site only. An evaluation pins one
season, and the new readings are switched off there. The single-season prompt "reader-1" is byte for byte the one of
before: its messages and schema hash to the same value, `ee1026fdce619bff`, before and after.

Four fixes apply everywhere, because they are bugs and not new readings:
- "at least N" is no longer read as "least";
- a stated minimum of attempts replaces the default one;
- "who scored N in a game" and "in a losing effort" or "in a playoff game" are single games;
- "the first half of the season" is not a game half.
Their effect on the used sets (development data): see 29.7.

### 29.7 Results

All runs below use the word-matching reader and no writer, so no language model is called and nothing is spent.

| Run | Before | After | What changed |
|---|---|---|---|
| Fact questions, dev (pinned 2024-25) | 40 of 40 | 40 of 40 | nothing |
| Fact questions, test (pinned, used once before, so development data) | 66 of 67 | 66 of 67 | nothing |
| External set, answerable (pinned, development data) | 20 of 91 | 24 of 91 | four fixed by the "at least" bug fix |
| External set, should decline | 38 of 137 | 38 of 137 | nothing |
| Live development set (`evaluation/run_live.py`) | | 63 of 63 | 37 questions and 8 conversations of 26 turns, covering every season held (2023-24, 2024-25, 2025-26), each with its regular season, play-in and playoffs |

**The four external-set gains.** The rule reader used to rank "who had the most offensive rebounds among players who
played at least 50 games" lowest first, with players on 0. One of the four (the most 40-minute games by a rookie) is
right only by coincidence: the rookie with the most games also has the most 40-minute games.

**The live development set is development data.** Its 63 checks were written while this was built, and the system was
changed until they passed. The keys come from outside the system: queries of their own on the raw tables, NBA.com's
shot charts, and the public record (titles, series, Haliburton's shots). They guard the new parts against breaking
later; they are not evidence of how well the parts work on unseen questions.

**A rough look at unseen wordings.** 38 more questions in new words (scratch, not kept) were right on the first try
for about 28. The misses were general gaps, all fixed, so those questions are development data now as well:
- "which team blew the most leads";
- "who won the most games after trailing at halftime" (read as players);
- "who led the Warriors in assists in that game" (answered with the game's story);
- "his team";
- "show me them";
- "led the league in scoring in 2023-24", which named Joel Embiid on 39 games. It now uses the league's rule for
  statistical leaders, 58 games, and names Luka Dončić, as the league did.

### 29.8 Limits

- **The definitions are ours.** A buzzer-beater is a shot with 1.0 second or less left; a game-winner, the last 24
  seconds. Lead changes and runs follow NBA.com's events, so a count can differ by one from a broadcast's. A
  technical the league rescinded later is still counted.
- **Not in the database.** The trade deadlines are written in the code from the league's announcements; the
  All-Star break is inferred from the schedule.
- **The memory is rules, so it can guess wrong.** "He" is the last player talked about, or the answer's leader. The
  page always shows the question as rewritten, so a wrong guess can be seen and the question asked again in full.
- **Prompt reader-7 is untested.** It could not be tried without credit. `rules_first` keeps the clear cases away
  from the model either way.
- **A new season needs a rebuild:** run `python scripts/build_plays.py` after its play-by-play is downloaded.
- **Memory use.** The play index takes about 25 MB per season in memory, loaded the first time a play question asks
  for that season.

## 30. Scout again: matches checked on everything, and two answer fixes (2026-12-13)

### 30.1 A false alarm in the ownership check

Part 18's check gives each number to the player or team named last before it. A player document says "Nikola Jokić is
a center who played 65 games **for the Denver Nuggets** … net rating +10.8", so +10.8 went to the Nuggets, and a
correct answer ("Jokić had a net rating of +10.8 versus Embiid's +5.8") was flagged in red as giving the Nuggets'
number to Jokić. Now a team named only as where someone plays ("for the", "with the", "of the", "on the") does not
take over the numbers after it, and the digits inside a name ("76ers") are not read as a number
(`grounding.attributed`, two tests in `tests/test_grounding.py`). Re-checked, that answer has 12 numbers and none
flagged. This changes the "right owner" measure of `run_generation.py` (part 18), which has not run yet, so no
reported number moves. The first-number comparison of the two readers (`lead`, part 19) changes only when a team name
with digits comes first and no name is found, which no reported result depended on.

The chat also showed citations written as "[2, 3]" as plain text; they are now two source buttons.

### 30.2 What the learned similarity model does not see

The learned model (parts 9 and 23) compares 42 numbers from box scores and shots: role, scoring, touch, shot
selection, playmaking, rebounding and defense. Its defense is only steals, blocks and fouls. The database holds more,
and a scout asks about it. `app/services/aspects.py` measures five more aspects for every player of the season:

| Aspect | Numbers | From |
|---|---|---|
| Size | height, weight | player profiles |
| Impact | net, offensive and defensive rating on court, PIE, plus-minus per 36 | advanced stats, box scores |
| Matchup defense | height and usage of the players he guards, points allowed per 100 possessions above those players' usual, opponents' FG% against their usual | man-to-man matchups, advanced stats |
| Clutch | clutch minutes per game, clutch points per 36, clutch true shooting | NBA.com clutch splits |
| Consistency | scoring swing and game-score swing from game to game, minutes swing | every game log |

Each number becomes a z-score against the season's qualified players (10 games, 8 minutes a game). Numbers on little
evidence are pulled toward the league: points allowed with a prior of 300 possessions, clutch shooting with 20
attempts, clutch scoring with 30 minutes. A swing is the standard deviation over the average plus 5, so a player who
averages 2 points is not "unsteady" for scoring 6 once.

**They are not part of the learned model, on purpose.** Nothing in them is trained. The model's weights were fitted so
a player finds his own next season (part 23), and that test cannot judge these aspects fairly: a player is as tall
next season, so adding height would raise the score without making matches better. Adding them to the model would
need another test, for example people judging matches (the "is this a good match?" votes, part 15).

### 30.3 Checking a match on everything, and choosing what must match

Every match on Scout's Find similar now shows twelve closeness bars: the model's seven areas and the five aspects,
each as exp(−mean squared z gap / 2), the same measure the model's areas used before. The model's closest and most
different numbers are shown next to each other, and so are the five aspects' numbers. Jalen Brunson's nearest match is
Jamal Murray at 74%: they guard players of the same size (6′5.7″ on average) and are 88% alike on matchup defense,
but Brunson lets his men shoot 3.6 points better than usual while Murray holds them to their usual, and they are 57%
alike in clutch time.

"Choose what must match" searches on any mix of the twelve. The distance is the mean of the chosen aspects' mean
squared gaps, so each aspect counts the same however many numbers it has (shot selection has 24, size 2), and a search
on one aspect ranks by exactly the closeness shown. A player measured on fewer than half of the chosen aspects is
left out. These scores run higher than the learned ones (a typical pair scores about 10% there), because matching two
areas is easier than matching 42 numbers; the page says so. The "is this a good match?" vote is offered only for the
learned searches, so the votes stay about the model.

The aspects describe one season, the regular season of the year picked, while the model can blend seasons (part 23).
The 470 qualified players of 2025-26 take about 12 s to measure on a cold start; the server measures them at start-up,
and a search then takes about 0.1 s.

### 30.4 The chat page

The question box now sits at the foot of the panel and the thread scrolls under it, instead of floating over a short
answer. The six starter questions name their kind (players, head to head, single plays, streaks, playoffs, team
building) and are taken from questions the live development set checks (part 29). Conversations are grouped by day,
and fold away above the chat on a phone.

## 31. Next-season projections, and seasons side by side in the chat (2026-12-15)

### 31.1 Projecting a player's next season

Young talent said "projections need earlier seasons; only 2024-25 is loaded". Three seasons are held now, so
`training/train_projections.py` projects every player's next regular season: minutes, points, rebounds, assists,
true shooting and Game Score per game, each with a likely range.

**Data.** Every player with at least 20 games in a season who played in the next one. Three seasons give two pairs:
2023-24 → 2024-25 (390 players) for training and 2024-25 → 2025-26 (409 players) for the test, which is never used to
fit or to choose anything.

**Method.** A ridge regression predicts the *change* from this season to the next, from this season's per-game
numbers, true shooting, Game Score, usage, PIE, games, age and age squared. Predicting the change makes "nothing
changes" the starting point; the model learns what moves players: the young improve, the older fall back, and an
unusually good or bad season drifts back towards the player's normal level. A per-game number from a handful of games
is noise, so a player's weight grows with next season's games (true shooting: next season's shot attempts). Ridge's
strength, and ridge against a gradient-boosted tree model, were chosen by 5-fold cross-validation on the training pair
alone; ridge won on all six numbers.

**Ranges.** The cross-validation errors on the training pair (out of fold) give the 10th and 90th percentile of
"actual − projected", separately for players aged 24 or under and for the rest. A projection's range is the
projection plus those two errors: meant as an 80% range.

**Test (2024-25 → 2025-26, weighted mean absolute error per game).**

| | Model | Same as this season | Same + average change for the age | Real number inside the range |
|---|---|---|---|---|
| Minutes | 4.03 | 4.46 | 4.43 | 76% |
| Points | 2.63 | 2.86 | 2.86 | 75% |
| Rebounds | 0.88 | 0.94 | 0.94 | 74% |
| Assists | 0.71 | 0.72 | 0.73 | 78% |
| True shooting | 3.42 | 3.77 | 4.04 | 80% |
| Game Score | 2.17 | 2.32 | 2.30 | 70% |

The model beats both baselines on every number. The gain is real but modest (8–10% on points and true shooting, 3%
on assists); for players aged 24 or under, assists are no better than "no change" (0.75 against 0.75), and the
age baseline is slightly better there (0.71). The ranges are too narrow: 70–80% of real numbers fell inside instead of
80%, worst for Game Score. They were not widened afterwards, because that would tune on the test; the page calls
them "likely ranges" and prints the test result under them. A projection assumes the player plays next season:
players who left the league are not in the pairs.

**On the site.** `models/projections.json` holds two views, served by `GET /players/projections?view=next|check`.
*Next season*: 2025-26 projected into 2026-27 by the same method refitted on both pairs (ranges from out-of-fold
errors on both pairs, folds split by player so nobody is trained and tested at once). *Check last year's*: the test
model's projections for 2025-26 beside what really happened. Young talent shows the projection of the ranked number
(Game Score for rankings that are not projected) in the table, and the four biggest projected jumps among the players
shown; checking, it counts how many of the players shown landed in range and compares the average miss with "no
change". Results: `evaluation/results/projections.json`.

### 31.2 Seasons side by side in the chat

Part 23 made questions about one statistic across seasons answerable ("Brunson's points in each season", "did Jokić's
assists go up?"). A whole season against another was not: "Was Tatum better this season or last season?" retrieved
documents of one season and said last season was missing, and "Compare Brunson's 2023-24 and 2025-26 seasons" was
declined with "the database covers 2023-24 only", because the word-matching reader took the first season it read as
the question's season.

`app/services/season_compare.py` reads the seasons and kinds of games a question names, in its order: "2024-25",
"this season", "last season" (or "this season or last"), "two seasons ago", "the 2024 playoffs" (the season ending in
2024), with "playoffs", "play-in" or "regular season" next to each, or said once for all ("better in the playoffs this
season or last season"); one season with "regular season and playoffs" compares the two. With two or more sides and a
comparing word it answers for one player, one team, or one player per season in order ("Tatum's 2023-24 season with
Brown's 2024-25 season"). Each side is counted inside its own scope from the box scores the season pages use, so
every number matches them; the answer has a table (games, minutes, points … true shooting, Game Score, plus-minus,
net rating, usage), the seasons oldest first, and a verdict that says what "better" is judged on: Game Score per game,
per 36 minutes when minutes moved by 4 or more, with a warning when a side has few games (under 20 in a regular season,
under 6 in the playoffs); for teams, winning percentage and average margin. A statistic named in the question leads
the answer ("Wembanyama, points per game: 21.4 in 2023-24 and 25.0 in 2025-26 (+3.6)").

It is a rules-first topic (part 29): the structured query has no field for it, so the language model is not asked,
and no prompt or schema changed. An evaluation pins one season, where `wanted` is false, so no reported result moves
(`tests/test_season_compare.py`, 10 tests, includes that guarantee).

### 31.3 Follow-ups and narrowed games across seasons (2026-12-16)

A conversation on the site showed three faults, all in the word-matching reader's path across seasons:

1. **"And at home?" lost the question before.** The follow-up rule for "the last question again, for these games"
   read the games after the opener, but the opener pattern takes "and at" as one word ("and at the Celtics game"),
   so "And at home?" left "home?" and never matched; the question fell through to a generic rewrite about the
   current season. The games are now read after the opener's first word (`conversation.SLICE_LEAD`/`SLICE`, which
   also know months and "the last 10 games"). After seasons side by side, "and in the playoffs?" keeps the seasons
   and changes the games, and "what about 2023-24?" adds a season, instead of dropping the season words.
2. **"At home" was dropped across seasons.** `rag_service._across_query` built the structured query without the
   games the question kept, so "How has Booker's scoring changed over the years at home?" answered with his whole
   seasons. It now carries home or away, wins or losses, opponents, months and the last games, all of which
   `query_executor` already counts per season. Narrowings tied to one season's dates (after the All-Star break, a
   day, rest, a playoff round, a situation) are declined with what can be asked instead, never silently dropped.
   The season comparison (31.2) keeps the same games in every season; ratings published only for whole seasons
   (net rating, usage) are left blank then.
3. **"Over the years" meant the last two seasons.** It now means every season held, with each season listed and the
   change from the first to the last he played (`season_span._change_over`). A change is the difference of the
   numbers as shown: "25.6 to 26.1" is +0.5, where it used to print the unrounded +0.4.

The answer's season badge names every season counted. Checked by SQL: Booker's home playoff games were 2 at 36.0
points in 2023-24 and 2 at 20.0 in 2025-26, and none in 2024-25 (the Suns missed the playoffs), as the chat answers.
The conversation is in the live development set (c9; 67 of 67), and the 63 earlier answers are unchanged word for
word. Evaluation is pinned to one season and reaches none of this.

### 31.4 Gemini as a second provider (2026-12-16)

The OpenRouter account ran out of credit, so the site can now also use Google's Gemini through its
OpenAI-compatible endpoint (`https://generativelanguage.googleapis.com/v1beta/openai`). `LLM_PROVIDER=gemini` in
`.env` switches both the reader and the writer; `GEMINI_API_KEY` and `GEMINI_MODEL` hold the key and the model
(`app/core/config.py`). The requests are the same as before; three things only OpenRouter understands are sent only
there: its two identifying headers, `usage: {include: true}` on streamed answers (Gemini gets the OpenAI form,
`stream_options.include_usage`) and `provider.require_parameters` on the reader's structured output.

What the first checks showed:

- **Thinking cut answers off.** Gemini Flash thinks before it answers, and the thinking counts against `max_tokens`.
  With the default setting one answer took 22 s and came back cut off (`finish_reason: length`, after 29 visible
  tokens of 800); with `reasoning_effort: minimal` the whole answer came back in about 5 s. `GEMINI_REASONING`
  (default `minimal`) sets it for the reader and the writer.
- **The free tier allows 20 requests a day per model.** A question uses one or two reader requests and one writer
  request, so about ten questions a day per model. When Gemini answers 429 (limit reached) the model is paused for ten
  minutes, as after 402 (no credit), and the rules read the question; the writer is skipped while paused.
- **Models.** `gemini-3.8-flash` did not answer within 60 s; `gemini-2.5-flash` is closed to new users;
  `gemini-3.5-flash` and `gemini-3.5-flash-lite` answered. Each has its own daily count.
- **Reading and writing.** `gemini-3.5-flash` read "How many points did Jokic average this season?", "Who had the
  most assists in the 2024-25 playoffs?" and "Best three point shooters on the Celtics last season, at least 100
  attempts" into the intended query (team, playoffs, a 100-attempt minimum). In the chat page `gemini-3.5-flash-lite`
  read the Jokic and Celtics questions and resolved the follow-up "And in the playoffs?" to Jokic in the 2025-26
  playoffs. Its written answers passed the number check. The reader took 4-10 s (GPT-4o-mini: median 2.8 s) and about 10,000 prompt tokens.

Results measured with GPT-4o-mini stay as they are; a Gemini run of the development sets would be a separate run under
its own name, and a model comparison, not a replacement.

### 31.5 Replacing a player: "next season", "why him?" and the number check (2026-12-16)

A chat of the user's showed three faults around replacement questions (`team_facts.replacement_answer`):

1. **"Who should replace Booker next season?" was declined**, because "next season" is in the planner's list of
   topics the database does not hold (`query_planner.OTHER_TOPICS`). A replacement is chosen from the seasons played,
   so on the live site "next season" no longer declines a question that asks to replace, sign or succeed someone. Such
   an answer now adds each candidate's projected points for the next season with the 80% range (the Young Talent
   model, 31.1); the ranking itself stays on the seasons played.
2. **"Why is Murray the ideal replacement?" was read as "who could replace Murray"**, and answered with Murray's
   replacements. A new answer, `team_facts.replacement_why` with `recommend_service.replacement_case`, explains one
   candidate with the same ranking the list used (plays like him 45%, his level 35%, fit next to partners 20%): his
   rank among all candidates, his place on each measure, the player ranked first when it is someone else, where the
   two players are alike and where they differ most (`similarity_service.explain`), and the rule that left him out
   when he is no candidate. The chat's memo of a replacement answer keeps who leaves and who was explained
   (`conversation.memo`: `replacing`, `next_to`, `candidate`), so "why is Murray the ideal replacement?", "why not
   Jaylen Brown?" and "why him?" become "Why is Jamal Murray a good replacement for Devin Booker?"; a "why" question
   about something else is left alone. The surname is matched against the list just shown, so "Murray" is Jamal
   Murray. Replacement questions go to the word-matching reader first (`rag_service._REPLACING`): the structured
   query has no field for them, and the model's reading only added a warning that it "could not use this question".
3. **The number check flagged correct sentences.** "Anthony Edwards ... 95 and 98, respectively" gave 95 to Cole
   Anthony, because "Anthony" also matched his surname; "assists per 36" gave the 36 to a player; and "the two
   players have a similarity of 0.74" gave the pair's number to one of them. `grounding.attributed` now drops a
   surname found inside another player's full name, pairs names and numbers in order in a sentence with
   "respectively", reads "per 36/48/100" as a unit, and gives a pair's number to no one.

Checked on the user's questions in the chat page and in the live development set (conversation c10; 70 of 70, the
67 earlier answers unchanged word for word); 167 unit tests pass.

### 31.6 A page for next season, and the machine learning on the home page (2026-12-16)

- **Next season** (`frontend/src/pages/Projections.tsx`, `#projections`, first in the Analysis menu): the projections
  of 31.1 for every projected player, not only the young. A report card of the test on the held-out season for each
  of the six numbers (average miss of the model, of "nobody changes" and of the age curve, and how often the real
  number fell inside the likely range); the five biggest projected risers and fallers among players on 20+ minutes;
  a table with the likely range drawn as a bar (projection, this season, and, in "Check last year's calls", what
  really happened); and how the model is made and what it cannot know. Filters: statistic, age group, position, team.
- **Home** (`Home.tsx`): the hero's first button opens the AI Scout, three sample questions open it and ask at once
  (the chat's `ask-pending`), and a band "The machine learning inside" shows the four parts that learned from data,
  each with its measured result read live from the evaluation files (`/evaluation/summary`, the projections' test):
  the Scout chat (model reader against word rules on the third set), Find similar (a player's own next season found
  first: learned model against twelve averages), next-season projections (points miss against "no change"), and the
  blind test by people (`#judge`).

### 31.7 Projections learn from 25 seasons, and how stars age (2026-12-16)

The first projection model (31.1) learned from one pair of seasons. Its clearest fault: established stars past
30 were projected to fall like any player of their age. On the check season, stars aged 32+ (top 50 by Game Score)
came out 1.6 Game Score and 1.9 points too low; Curry was projected 21.1 points and scored 26.6.

- **More seasons.** `backend/scripts/fetch_history.py` downloads 2000-01 .. 2022-23 regular-season totals and rates
  (NBA leaguedashplayerstats through nba_api) into `data/history/<season>.parquet`: on this computer, not in
  Supabase, used only for training. Training now has 22 pairs (2002-03 -> 2003-04 .. 2023-24 -> 2024-25, about 8,000
  player-seasons) instead of about 400; the test pair is still 2024-25 -> 2025-26.
- **History features.** The player's level over his last three seasons (games-weighted, 5-4-3), his best season so
  far, seasons played and last season's games. One good season regresses; three are a level.
- **Ageing by level and era.** Age crossed with level (overall, past 30, under 25) and with the era; a season pair
  six years older counts half.
- **How it was chosen.** On the 2023-24 -> 2024-25 pair, training on the pairs before it; the test pair was scored
  once the choice was made. Variants tried there (Game Score miss / bias of stars aged 32+, real minus projected):
  two seasons, old features 1.724 / +0.39; all seasons 1.709 / +0.64; + history 1.689 / +0.70; + age by level, era
  and recency 1.674 / +0.02 (chosen). Gradient-boosted trees: 1.701.
- **Test (2024-25 -> 2025-26), before -> after.** Average miss: minutes 4.03 -> 3.89, points 2.63 -> 2.61, rebounds
  0.88 -> 0.84, assists 0.71 -> 0.69, true shooting 3.42 -> 3.20, Game Score 2.17 -> 2.10. Stars aged 32+ (9
  players): bias +1.60 -> +0.58 Game Score, +1.92 -> +1.17 points. Top-15 players now lean slightly the other way
  (-0.63 Game Score, -0.79 points), and the points miss of the top 15 rose a little (2.01 -> 2.17): 15 players, so
  noise is large. Per-group numbers are in `evaluation/results/projections.json` (`groups`).
- **What it still cannot do.** It still projects most players in their late 30s to fall, because history says so:
  of 29 seasons since 2000-01 where a player aged 34+ scored 20+ a game, 25 were followed by a drop (2.5 points on
  average). Curry 2026-27: 23.4 points, likely range 19.7-26.6 (was 22.7).

### 31.8 Older seasons for Find similar, historical comparables and replacements (2026-12-16)

`data/history` now also holds every box score and shot of 2000-01 .. 2022-23 (`scripts/fetch_history_games.py`)
and the All-Star and All-NBA selections (`scripts/fetch_awards.py`): 31 MB on this computer, not in Supabase (the
free database is at 432 of 500 MB), used only for training.

- **Find similar learns from more seasons.** `training/train_similarity_seasons.py` now also trains on the seasons
  from 2013-14 (an older season counts half every three seasons; 32 dimensions). Finding a player's own next season
  among everyone: 0.821 -> 0.840. With one season's description already this good, the blend of earlier seasons was
  dropped (decay 0), so "All seasons" now describes a player by this season.
- **Historical comparables** (`training/train_comparables.py`, player page, Similar tab): the ten players of
  2000-01 .. 2022-23 most like him at the same age, and what became of them. A "star season" is an All-NBA or
  All-Star season, or being his team's best player by Game Score (40+ games). How much the level counts beside the
  style was chosen on 2021-22 (weight 2.0; Brier 0.098 against 0.134 for the base rate); on the test season 2022-23
  (103 young players, 14 later had a star season in 2023-24 .. 2025-26) the share of comparables who became stars
  ranks them with AUC 0.868 (Brier 0.078 against 0.117). For next season's points the comparables alone (miss 2.85)
  are worse than "the same as this season" (2.79) and the projection (2.63), so they are shown, not used for points.
- **Replacements** (player page, team page "Ideal replacements", `/insights/players/{id}/replacements`, and the chat,
  31.5) and every similar-player list now keep to the same position (`style_model.shares_position`): a centre is not
  offered as a point guard's replacement. The judge test of part 9 is unchanged by it.

## 32. Gemini, the model alone, and a head-to-head comparison (2026-12-17)

The €5 of Gemini credit (31.4: the free tier allows 20 requests a day) paid for the runs that had waited for credit.
All runs use `gemini-3.5-flash-lite` with minimal thinking. GPT-4o-mini results stay as they were; these are
separate runs under their own names.

### 32.1 The third set read by Gemini

`run_external.py --reader llm --name external_llm_gemini` (prompt reader-1, as for GPT-4o-mini). The third set is
development data since 2026-11-26, so this is a comparison of two models after seeing the set, not a test result.

| Third set (2024-25) | GPT-4o-mini reader | Gemini reader | Rule reader |
|---|---|---|---|
| Answerable: correct | 40 of 91 (44%) | 44 of 91 (48%) | 20 of 91 |
| Should decline: declined | 118 of 137 (86%) | 135 of 137 (99%) | 38 of 137 |
| Reader tokens | 1.10 M | 0.91 M | - |

Gemini answers a little more and declines far better: two answers to questions it should have declined, against 19.
Its weak spot is the same as GPT-4o-mini's, "who led ..." questions with conditions (23 of 54 right).

### 32.2 The model alone: a baseline

`evaluation/run_baseline.py` asks the language model each question with no database, no retrieval and no web
search, and grades the answer with the same function as the platform (`run_external.grade`). The model declines by
starting with "I can't answer". Two prompts: **cautious** (decline when not sure) and **guess** (always give the best
guess; decline only what statistics cannot answer). Answers are cached in `results/baseline_cache.jsonl`, so a run
can be repeated exactly.

The first answers showed why a database is needed: asked about 2024-25, Gemini said the season "is ongoing" and
declined. Its training data ends during that season.

| Third set, answerable questions correct | 2024-25 | 2023-24 (`--season 2023-24`) |
|---|---|---|
| Model alone, cautious | 8 of 91 (it declined 76) | 17 of 91 |
| Model alone, guess | 11 of 91 | 17 of 91 |
| Platform, rule reader | 20 of 91 | 23 of 91 |
| Platform, Gemini reader | 44 of 91 | 46 of 91 |

`--season` runs the answer keys and the platform on another season (the season tables pinned as in `pinning.py`;
the frozen single-season reader is unchanged, since it names no season). A key that is NULL in 2023-24 (an average
over nobody: no player averaged a triple-double) counts as "nobody qualifies", for other seasons only.

Of the cautious mode's 8 on 2024-25, 7 are "nobody qualifies" questions, where declining counts as right; on
questions with a real answer it was right once in 84. The "should decline" column is left out on purpose: it means
"outside this database" (careers, playoffs, other seasons), which a model answering from memory may well attempt.
On 2023-24 the model knows the season and does better, but the third set's questions are hard for it (exact
numbers: 0-2 of 11; "who led": 7-10 of 52).

### 32.3 Head-to-head on questions both can answer

To compare like with like, a new set was made in which every question is about a season the model saw in training
and can be answered from the database: `evaluation/compare_questions.py`, 148 questions on the 2023-24 regular
season, made by `evaluation/make_compare_set.py` before any system answered one.

- Seven kinds: season leaders (18), a named player's average (35), a named player's total (20), teams (25),
  top-three lists (15), single games (20), how many players reached a mark (15).
- Templates and wording are fixed in the script; players, teams and statistics are drawn at random (seed 20231024,
  players with 50+ games); a question whose answer is a tie is skipped. Every question states its qualifier (58
  games, 300 made field goals ...), so each has one right answer.
- No question names the season: the model alone is told "2023-24" in its instructions, the platform is pinned to it.
- Frozen 2026-12-17 14:02 UTC, sha256 `b18b091deeb058aca795358d9b54b78e0dac0b6f56827f618649202c7fba5c8c`
  (commit 6cec2c4); every key was read by hand against the 2023-24 season before freezing.

| Comparison set (2023-24) | Model alone, cautious | Model alone, guess | Platform, rules | Platform, Gemini reader |
|---|---|---|---|---|
| Leaders | 13/18 | 14/18 | 13/18 | 18/18 |
| A player's average | 26/35 | 26/35 | 34/35 | 33/35 |
| A player's total | 7/20 | 6/20 | 20/20 | 20/20 |
| Teams | 23/25 | 23/25 | 22/25 | 25/25 |
| Top three | 5/15 | 4/15 | 2/15 | 14/15 |
| Single games | 10/20 | 11/20 | 20/20 | 20/20 |
| Reached a mark | 1/15 | 3/15 | 3/15 | 15/15 |
| **All** | **85 (57%)** | **87 (59%)** | **114 (77%)** | **145 (98%)** |

The same model that gets 59% from memory gets 98% when it only reads the question and the database calculates.
From memory it is good at what is written about (team wins 92%, scoring leaders) and poor at what has to be counted
(a player's totals 30%, top threes 27%, how many players reached a mark 20%). The rule reader alone fails where the
wording varies (top threes, counts).

Limits, said plainly: the questions were written from templates by the person who built the platform, and they are
the kind of question it was built for; 98% is "on in-scope questions of these seven kinds", not on questions in
general. The independent test is still the fourth set (part 19), to be run once at the end. GPT models were not
compared: their training ends around October 2023, before this season, and the user chose not to add them.

### 32.4 Written answers (generation) with Gemini

`run_generation.py --set external --name generation_external_gemini`, on the third set's 91 answerable questions
(the GPT-4o-mini run of 2026-11-30 ended at 0 answers when credit ran out). 57 answers were written by the model;
the others were calculated sentences or declines.

| Written answers (57) | Result |
|---|---|
| Every number appears in a source | 56 (98%) |
| No number given to the wrong player or team | 53 (93%) |
| Cites sources, none missing | 55 (96%) |
| Right answer (as graded) | 45 (79%) |
| Right calculated sentence made wrong by the writer | 0 of 56 |
| Median writing time | 0.8 s, about 1,130 tokens an answer |

The writer never turned a right calculated answer into a wrong one (0 of the 56 answers with a calculated
sentence to compare); the wrong written answers come from what was calculated, not from the writing.

Hand scores (2026-12-17). A sample of 40 written answers (`random.Random(7)`) was scored by the author in
`generation_external_gemini_to_rate.md`, 0 to 2 on each measure. The sheet first showed only the first 600
characters of each source; it was rebuilt with the sources in full (`full_sources_sheet.py`, 39 of 40 fully
rebuilt, answer 74 marked) before any score was given, and `run_generation.py` now keeps sources whole.

| 40 scored answers | Mean (0-2) | 0 / 1 / 2 |
|---|---|---|
| Faithful to the sources | 1.25 | 3 / 24 / 13 |
| Complete for the question | 1.05 | 4 / 30 / 6 |
| Clear | 1.80 | 3 / 2 / 35 |

The scores were given against what a user means, not only against the pinned season: a question that says
"in a season" was taken to mean any season in the database, while the evaluation answers it on 2024-25 alone
(32.3, `pinning.py`). Those answers were right and faithful for 2024-25 but scored 1 on faithful and complete,
so the means are lower than a 2024-25-only scoring would give. The three zeros are real errors: 141 (most
losses by 20 or more: "no team", which is false), 124 (most players under 25 with a double-double for one
team) and 78 (most players averaging 10 points for one team): the calculation gave the writer nothing usable. The other notes ask for more than the question's bare answer: the closest result when nobody meets a
mark (99, 95, 55), the numbers behind a ranking (4, 5, 8, 177), the full list (74), a player's games against a
team set against his averages (157), and a clarifying reading of "most points in a season" (51).

### 32.5 The live chat: every question read by the model (2026-12-17)

Until now some questions skipped the language model on the live site (`rag_service.rules_first`): single plays,
stretches of the season, streaks and season comparisons, because the structured query has no field for them and
the model tended to drop the condition. Now every question is read by the model first; for those kinds the model's
reading (names, follow-ups, the season, whether to decline) is handed to the word-matching and play-by-play side,
which holds the condition. When the model declines such a question as "not recorded" though the prompt says the
play-by-play holds it, the decline is overridden (seasons, careers and the rest are still declined). A handed-over
reading is not counted as a fallback, so it no longer carries a low-confidence warning (`_fell_back`); the
single-season evaluations keep the old signal, so their numbers are unchanged.

Also on the live site only:

- **Plays across seasons** (`play_facts.answer_across`): "the 5 longest shots in all the seasons you have", "most
  buzzer-beaters across all seasons", "comebacks over the past two seasons" count the plays of those seasons together.
- **Closest to the buzzer**: "shots made closest to the final buzzer", "latest shots", "clutchest shots". Made field
  goals are ranked by the time left; at the same time, shots that put the team ahead or level first. Without a
  quarter named it is the end of the game; with "clutch", only shots when the score was within five points (the
  NBA's clutch rule). When more shots went in at 0.0 seconds than are listed, the answer says how many.
- **"Final buzzer" is not the Finals**: only "Finals" or "NBA Final" mean the playoffs now.

The Scout page's tables were redrawn: rows tinted with the player's or team's colour, headshots and logos (hidden
when the NBA's image server cannot be reached), medals for the top three of a ranking, a bar for the statistic, and
a layout that fits a phone.

### 32.6 Scaling: does the design hold when the data and the users grow?

Three parts: **A** vector search with more vectors, **B** statistics questions with more seasons (`evaluation/scaling.py`,
results/scaling.md), **C** more scouts using the site at once and more scouts' data (`evaluation/load_test.py`,
`evaluation/volume_test.py`). All on the thesis laptop (8 cores, 7.5 GB RAM, no GPU) with the free Supabase plan.

**A. Vector search.** Today every similar-player and document search is exact: every stored vector is compared
(pgvector without an index). faiss's exact search (the same arithmetic) was set against an approximate index (HNSW,
M=32) from today's vectors up to a million. The larger sizes are today's real vectors with 5% noise added (not new
players or documents); queries are 200 other noisy copies; one thread, as one web request uses.

| Vectors | Count | Exact ms/query | HNSW ms/query (ef 32) | Recall@10 | HNSW build | Memory exact / HNSW |
|---|---|---|---|---|---|---|
| Player styles (32 numbers) | 1,723 (today) | 0.017 | 0.024 | 1.000 | 0.1 s | 0.2 / 0.7 MB |
| | 14,358 (about 25 seasons) | 0.12 | 0.040 | 0.999 | 0.9 s | 1.8 / 5.5 MB |
| | 100,000 | 1.9 | 0.048 | 0.996 | 9 s | 12 / 38 MB |
| | 1,000,000 | 16.6 | 0.088 | 0.994 | 133 s | 122 / 382 MB |
| Documents (384 numbers) | 9,384 (today) | 2.0 | 0.15 | 0.963 | 2 s | 14 / 16 MB |
| | 78,200 (about 25 seasons) | 14.5 | 0.10 | 0.988 | 19 s | 115 / 135 MB |
| | 100,000 | 14.6 | 0.11 | 0.995 | 23 s | 147 / 172 MB |

- **At today's size, and at 25 seasons, exact search is fine**: 0.02-15 ms, against 57 ms for a bare round trip to
  the database (the site's similar-player search takes 56 ms in all, the document search 61 ms). The network, not
  the search, sets the time.
- **Exact search grows in step with the data** (ten times the vectors, about ten times the time); the approximate
  index barely grows (0.02 -> 0.09 ms from 1,700 to a million vectors) and still finds 99.4% of the exact ten, at
  the cost of building it (2 minutes for a million) and about three times the memory. pgvector offers the same index
  (`create index ... using hnsw`), so the step is one line of SQL, worth taking past about 100,000 vectors.
- Recall for today's documents is lower (96%): many documents are near-copies of each other (a player's season and
  his per-part pages), so the tenth place is often a near-tie; a larger `ef` did not change it.

**B. Statistics questions with more seasons.** The comparison set's kinds of question in DuckDB on the box scores of
the last 1 to 23 seasons of `data/history` (2000-01 .. 2022-23; one-season questions ask about 2022-23 while the
table holds all of them), with Supabase Postgres (three seasons) as the reference; medians of 20 runs.

| Seasons held | Rows | Leader | A player's average | Top three | How many reached | Best seasons across all held |
|---|---|---|---|---|---|---|
| 1 | 25,894 | 8.9 ms | 3.9 | 7.2 | 6.1 | 8.9 |
| 3 | 74,987 | 7.6 | 5.9 | 6.9 | 6.0 | 9.7 |
| 10 | 253,403 | 6.7 | 6.8 | 8.0 | 6.4 | 14.8 |
| 23 | 570,070 | 9.7 | 6.9 | 7.2 | 9.2 | 19.1 |
| Postgres, 3 seasons (network) | 79,358 | 73 | 56 | 74 | 72 | 87 |

- **One-season questions do not slow down with more seasons** (4-10 ms from 1 to 23 seasons); a question across all
  seasons grows gently (9 -> 19 ms for 23 times the data). Twenty-three seasons of box scores are 6.8 MB on disk.
- On Supabase the same questions take 56-87 ms, of which about 57 ms is the round trip: the database does them in
  0-30 ms. So more seasons are a question of storage (the free plan's 500 MB), not of speed. A design that grows: the
  live seasons in Postgres for the site, older seasons as Parquet read by DuckDB for history questions and training
  (as `data/history` already is).

**C1. Many scouts at once** (`evaluation/load_test.py`). Virtual scouts open pages one after another with a random
pause (1 s on average) between pages; a page is the requests the browser makes for it, sent together: home 15%, Top
players 15%, a player's page 35% (the player, his seasons, game logs, shots, similar players, also viewed), a team
10%, a game and its play-by-play 10%, a chat question 15% (read by the rules: the test server ran without a language
model, so no credit was spent and the platform, not a model provider, was measured). 1, 5, 10, 25, 50 and 100 scouts
at once, 60 s each after a 10 s warm-up, one server process; the client ran on the same laptop.

The first run found three things. Every request computed its page again, though the data only changes when a season
is loaded (a player's seasons 0.5 s, the season totals 1.1 s, similar players 2.6 s, mostly round trips to the
database); under load the requests then waited for one of the twelve database connections and failed after 30 s
(225 of the errors); and similar players failed for players without minutes this season (a NaN in the answer, also
on the live site; fixed: such a player is described by his latest season). The fix for the first two is the usual
one, a response cache (`app/core/response_cache.py`): the answer to a data page is kept for ten minutes, keyed by its
whole address (season and kind of games included), and when many ask for the same page at once one request computes
it and the others wait for that answer. Nothing that depends on who asks is cached (account, chats, a scout's own
activity, chat questions). Large answers are sent compressed (gzip), and the cache keeps them compressed.

| Scouts at once | Before: pages/s | Before: page median / 95% | Before: errors | After: pages/s | After: page median / 95% | After: errors | Cache hits |
|---|---|---|---|---|---|---|---|
| 1 | 0.50 | 1.0 / 1.6 s | 0.9% | 0.30 | 1.7 / 4.5 s | 0 | 3% |
| 5 | 1.69 | 1.5 / 5.1 s | 1.1% | 1.84 | 1.0 / 6.7 s | 0 | 39% |
| 10 | 1.64 | 3.2 / 17.6 s | 0.9% | 2.83 | 0.19 / 7.4 s | 0 | 79% |
| 25 | 0.76 | 13.1 / 40.2 s | 0.8% | 5.06 | 1.5 / 15.7 s | 0 | 80% |
| 50 | 1.24 | 35.1 / 55.9 s | 0.4% | 5.07 | 6.6 / 18.2 s | 0 | 87% |
| 100 | 0.55 | 40.2 / 62.8 s | 63.6% | 5.86 | 13.2 / 26.6 s | 0.4% | 90% |

(results/load_test_before.md, load_test_after.md; load_test_cache_step1.md is the run in between, with pages
compressed again on every hit.) With one scout the cache is still empty, so the first visits are as slow as before.

- **Before**, one server process managed about 1.7 pages a second and broke down past five scouts at once. **After**,
  it serves three to four times as much (5-6 pages a second) and stays without errors up to 50 scouts; at ten scouts
  the median page takes 0.19 s.
- **What limits it now is the one process on the laptop**: at 25 scouts and more it uses 4-4.6 cores (the chat
  questions, about 1.5 s of calculation each, and pages not yet in the cache), and pages queue. More scouts need more
  server processes, which this design allows: everything shared is in the database, and each process keeps its own
  cache. This laptop could not show it: one process takes about 650 MB and less than 0.7 GB was free.
- **In people**: a virtual scout here opens a page every one or two seconds; a person reading a page takes about
  half a minute (an assumption, not measured). By that measure 5.5 pages a second is roughly 150 people browsing at
  once on one process, and the 2.8 pages a second at sub-second median roughly 85.

**C2. More scouts' data** (`evaluation/volume_test.py`). The 600 simulated scouts were copied up to six times (each
copy an account with one scout's views, moved by up to 20 days), the reads that use page views were timed without the
site's caches, and everything added was then deleted (the tables compacted; the counts back to 600 scouts and 14,438
views, the database 429.7 MB).

| Scouts | Views | Views table | Most viewed (30 days) | Most viewed (ever) | Trending | Users also viewed | A scout's activity | Record a view |
|---|---|---|---|---|---|---|---|---|
| 600 | 14,438 | 4.4 MB | 158 ms | 73 | 76 | 91 | 245 | 294 |
| 1,798 | 42,784 | 7.3 MB | 180 | 98 | 90 | 131 | 267 | 293 |
| 3,595 | 86,944 | 13.5 MB | 241 | 132 | 110 | 200 | 278 | 293 |

- Six times the scouts make the reads 1.1-2.2 times slower, not six times: the tables have indexes on the player, the
  scout and the time, and part of every time is the round trip to Supabase. Recording a view does not change (293 ms,
  five round trips). The site keeps "most viewed" and "trending" in memory for a while, so they are not computed per
  request.
- A scout costs about 3 KB (24 views). 100,000 scouts would be about 300 MB: more than the free plan's 500 MB allows
  beside the seasons, so growth of the audience is a question of the database plan, not of the design.

**What this shows, and what it does not.** The data side scales: more seasons barely change the time of a question
(B), vector search stays fast to 25 seasons and has a one-line upgrade beyond (A), and more scouts' data grows the
audience reads slowly (C2). The serving side scales by adding processes behind the cache (C1). What was not shown: more
than one process, a server separate from the client, and the language model under load (each chat question also
waits 2-10 s for the model, and the provider's rate limits apply, 31.4); those are for a deployment, not this laptop.

### 32.7 What the hand scores changed (2026-12-17)

The notes given with the hand scores (32.4) were turned into changes. The third set is development data (part 30), so
changing the system for what it showed is allowed; the fourth set (`web_questions.py`) stays unseen. Single-season
reader prompt reader-1 is unchanged.

Calculation, in every mode (so the pinned evaluations see them too):

| Change | Before | After |
|---|---|---|
| Wins, losses or games under a single-game condition ("most losses by 20 or more") are a count of those games (`query_executor.counted_games`) | the condition was tested on the season average, so no team qualified (answer 141, scored 0) | Wizards 2025-26, 28 such losses |
| A count of games with no player named ("at least 70 points in a loss") | an empty answer ("in losses.") | the games, or none |
| Nobody reached the mark: the closest (`_closest_games`, `_closest_season`) | "no player" | "...Closest: Anthony Edwards with 55 points against the San Antonio Spurs..." (99, 95, 55) |
| An "average" over one player | "the average age of the 1 players is 30.0" | "Only one player...: Nikola Jokić... There is no average to take" (2); up to 60 players, each one's number is listed |
| A team's win percentage (wins per game) | shown as the count of wins | 82.9% (Thunder 2024-25) |
| A player against one team (`_against_line`) | points per game only (157) | his whole line in those games, his season's, and how far apart (points, shooting) |

Live site only (several seasons held; the evaluation is pinned and does not reach these):

- **"In a season", no season named** (`season_span.best_season`): every season held is a candidate and one season of
  a player or team is one row, with the season and the team named; the current season's best is added when it is
  not among them. Before, the current season alone was answered (28, 84, 56, 15 and the rest scored 1).
- **"Most points in a season"** (51): with no word for total, average or one game, all three are given.
- **Most players of one team who...** (`team_counts.py`, 78 and 124, both scored 0): the conditions are read from the
  words (averages, an averaged double- or triple-double, an age, rookies); qualified players only (58 games, in
  proportion for an unfinished season); when no team has two, that is said and the best five are listed.
- **The most in any N games in a row** (`game_runs.py`, 177): runs within one season, each player's best run once,
  with the total and the average a game.
- The writer's prompt (`rag_service.SYSTEM_PROMPT`; the one measured in 32.4 is kept as `WRITER_1`): the number behind
  every name, the season and team, the whole list a source gives, "only one" said plainly, who came closest, one
  sentence on how it was counted, and a plain verdict where the sources allow a comparison ("he struggles against
  them"), with small differences called small. The answer cap went from 800 to 1,200 tokens for whole lists.

Checks after the changes: 167 unit tests pass; the third set with the word-matching reader went from 20 to 24 of 91
answerable questions right, with the same 38 of 137 declined (`check_external_rules_20261217`); the comparison set
with the word-matching reader is unchanged at 114 of 148 (`check_compare_rules_20261217`). The hand scores of 32.4
stay as given: they measure the writer before these changes. Scoring a new sample would measure the new one.

### 32.8 A second hand-scored sample: fresh questions on the live site (2026-12-17)

To measure the writer of 32.7 without the questions it was changed for, 40 new questions were written
(`evaluation/live_sample_questions.py`, sha256 201dcc90...978433) in the styles people use on the web: StatMuse-like
short queries, records "in a season", single games, runs of games, a player against a team, this season's
game-winners, judgements. Each was compared with the frozen fourth set by text similarity only, without reading it
(two too close were replaced; the highest left is 0.69). They were answered as the live site answers them, every season held
(`run_live_generation.py --name generation_live_20261217`).

| 39 written answers (1 declined) | Result |
|---|---|
| Every number appears in a source | 36 (92%) |
| No number given to the wrong player or team (automatic) | 23 (59%) |
| Cites sources, none missing | 37 (95%) |
| Median writing time / time a question | 1.0 s / 4.0 s |
| Tokens | about 1,500 an answer |

The automatic owner check does not fit the new answers: they name the season and the team right after a player
("Shai Gilgeous-Alexander (2024-25, Oklahoma City Thunder): 36 steals"), and the check gives a number to the
nearest name, so most of its 16 flags are the team's name or the "58 games" minimum, not a wrong owner. The hand
scores of `generation_live_20261217_to_rate.md` (faithful, complete, clear) decide it.

Hand scores (the author, 2026-12-17), against the first sample (32.4):

| Mean (0-2) | First sample: 40, writer 1, the third set's questions | Second sample: 40 fresh questions, the writer of 32.7, live site |
|---|---|---|
| Faithful | 1.25 (0 / 1 / 2: 3 / 24 / 13) | 1.68 (4 / 5 / 31) |
| Complete | 1.05 (4 / 30 / 6) | 1.68 (4 / 5 / 31) |
| Clear | 1.80 (3 / 2 / 35) | 1.85 (3 / 0 / 37) |

Without the declined question 24 (scored 0 / 0 / 0) the second sample is 1.72 / 1.72 / 1.90. The two samples differ
in questions and in mode (the first pinned to 2024-25, the second every season held), so the rise is the writer, the
live-only calculations and the questions together, not the writer alone. 31 of 40 got 2 / 2 / 2. The lower scores
are again about which seasons were searched (6, 7, 21, 22, 33, 35: one season, or three added up, where one season
of any was meant) and four questions the system could not answer (13 rookies per team, 24 the last seconds of close
games, 39 games won by 1-5 points, all 0).

### 32.9 What the second sample changed (2026-12-17)

The author's notes on the second sample (32.8), turned into changes on the live site. These questions are not used
again to measure: a third sample would need fresh questions.

- **No season named means every season held** (`season_span._unnamed`, `best_season_wanted`, `every_game_wanted`),
  unless a word means now ("this season", "currently", "leads", "so far", "recent"...). Rankings and lists of season
  numbers are ranked over every season of a player or team (22, 33: "players who shot 50/40/90", listing every season
  that did, or each season's closest); single games over every game held (35); "in a season since 2023" is one
  season of those, not the seasons added up (21). Before, the current season alone was answered.
- **A player against a team with no season named** (6, 7): the current season against his averages as before, then
  the head-to-head of each season held and all of them together.
- **Totals need no games minimum:** the 58-games note now appears only for averages, also in the steps the writer
  sees ("at least 58 games a season for averages" was shown for total wins and total assists).
- **Rookies or teenagers per team** (13): `team_counts.py` reads "which team had the most rookies averaging 10
  points"; rookies are each season's own (experience 1 in that season: Wembanyama 2023-24, Castle 2024-25, Flagg
  2025-26). A season the model named is kept.
- **Made shots in the last N seconds of close games** (24, `play_facts`): counted per player from the play-by-play,
  in the last N seconds of the fourth quarter or the last overtime, the score within five before the shot. "Final" is
  blanked by the reader as "the Finals", so the words matched are "N seconds of (close) games". 2024-25: Jamal
  Murray 5, Trae Young 4.
- **Games won or lost by N points or fewer** (39, `rag_service._close_margin`): the model kept the wins and dropped
  the margin; now wins by 1 to N points are counted as games (Magic 2025-26, 19 wins by 1 to 5 points).
- **Point guards, small forwards**: the database records guard, forward and center only; the answer now says that
  "point guards" were read as all guards (22 listed Saddiq Bey, a forward-guard).

Checks: 167 unit tests pass; with the word-matching reader the third set (24 of 91, 38 of 137 declined) and the
comparison set (114 of 148) are unchanged (`check2_*_20261217`), so the pinned evaluation is not touched.

### 32.10 Demo rehearsal and diagnostic questions (2026-12-17)

Rehearsing the defence demo (`docs/thesis/demo-script.md`) found three answers that had worked before and failed
now, and two rounds of diagnostic questions written for this (80 in all, in StatMuse, chat and quiz styles, none taken
from a test set; scratch files, not kept) found more. The model's reading of one question changes from run to run:
"which team lost the most games by 20 or more points?" was read three ways in one day (a margin of +20 on lost games,
"other", declined). The fixes therefore rest on the words of the question where the reading is unstable. Live site
unless said otherwise.

| Question | Before | Fix | After |
|---|---|---|---|
| Lost the most games by 20 or more | declined, or nothing found: a loss with margin +20 | `query_executor.signed_margins` (every mode): a positive margin on lost games is a loss by that much; `margin_query` reads it from the words when the model declines or hands it on | Wizards 2025-26, 28 |
| Won the most games by 1 to 5 points | the close-game win % ranked, then "no count" | `_close_margin` takes "by 1 to 5" and a `close` reading when the question asks how many | Magic 2025-26, 19 |
| Lost the most games by 5 or fewer | the model's "lowest" order, called "the most" | "most" or "fewest" in the words sets the order | the most, as asked |
| How did Jokić play against the Lakers? | headline "53.5 points + rebounds + assists" nobody asked for; per-season part dropped by the writer | no statistic named: his line against them is the answer (`_stat_named`); writer rule: every season and the total | his line, season by season, all seasons together |
| Celtics won at home | "30-0 at home in wins" | wins counted without the wins filter (every mode) | 30-11 at home |
| Team records | "64-18. Earlier seasons: 82.9%" | the table holds the record | "Earlier seasons: 68-14; 57-25" |
| Most rebounds in a season | declined as an all-time record | "in a season", no year or "ever": every season held | Sabonis 2024-25, 13.9 |
| Longest winning streak this season | declined | streak words go to the game logs | Thunder, 16 |
| Gilgeous-Alexander at home versus away | his points per game | `query_executor.home_away`: the whole line at home and on the road (a team: record, points for and against) | both lines |
| Comebacks from 20 points down | counted from 10 down ("20 points" not read) | `play_facts` threshold reads "points" | Celtics and Nuggets, 2 |
| Under 22 and averaging 20 | the ages listed as the number; "less than 22 age" | the statistic's number; "younger than 22" | Banchero 22.6 ... |
| Tallest player | Wembanyama once per season | height, weight, age: a player once, latest season | Wembanyama, Marjanovic |
| Most points in the 2025 Finals | the whole playoffs | playoff round from the words (game ids carry it) | Gilgeous-Alexander 30.3 a game, as reported; 2024 conference finals Dončić 32.4 |
| Which rookie is scoring the most | every season | present tense ("is scoring", "are averaging") means this season | Flagg 21.0 |
| Best passer among power forwards | read three ways (total, average, one game) | three readings only for "in a season" | assists per game |
| Most threes in a game | "the highest. Next: 12, 12 ..." | ties said as ties (every mode) | "5 games tied ..." |
| Best record on the road | right numbers, label without "on the road" | the slice in the label | "win percentage on the road" |
| Best rookie season since 2023 | 2023-24 only | "since" a year: every held season from it | every season |
| Similar players to Cooper Flagg; best duos | declined | similar players, duos and lineups go to the side that computes them; writer rule: the similar players in order | the five nearest; the duos |
| "celtics vs lakers" | declined | two teams and "vs": the first one's record against the other | 2-0; 1-1; 1-1 |

Not fixed: "Spurs best lineup" gives the team's season (the platform rates a five-man lineup that is named; it does not
keep the lineups a team used); "which teams are over .500 in the West" lists every team in the standings, not only
those over .500; the writer sometimes says "only X did it" of a ranking's leader.

Checks: 167 unit tests pass; the word-matching reader on the third set (24 of 91, 38 of 137) and on the comparison set
(114 of 148) is unchanged (`check3_*_20261217`). The fourth set was not run again: it is used.

### 32.11 Coverage sweep: every stored statistic in every common question form (2026-12-17)

`backend/evaluation/coverage_sweep.py` asks the live chat 245 generated questions (development data, not a test set): each of
the 46 player statistics as one player's value, the league leader, two players compared and "closest to a player"; each of the
36 team statistics as one team's value, the best team and two teams compared; 15 filters and splits; 15 teammate and matchup
questions. One-value answers are checked against the database; every answer is triaged (declined, "the sources do not",
no number, wrong value). Results: `evaluation/results/coverage_sweep_20261217_run1.jsonl` and `_run2.jsonl`.

| | Run 1 | Run 2 (after the fixes below) |
|---|---|---|
| Right (triage) | 231 / 245 | 241 / 245 |
| One player's value, checked against the database | 46 / 46 | 45 / 46 (the regression below, fixed after) |
| Closest to a player | 12 / 16 | 16 / 16 |
| Teammates and matchups | 8 / 15 | 14 / 15 (the 15th: five-man lineups, declined on purpose) |

Fixes:

| Problem | Fix |
|---|---|
| "Who matches Booker's FGA?": read as an opinion, or as "exactly 0 shots"; nobody found | `query_executor.nearest_value` + `rag_service.nearest_query`: everyone who qualifies, ordered by the distance from his value; says how many share it exactly |
| "Closest to Booker in effective FG% / offensive rebound % / turnover %" fell through | `_stat_named` also uses each statistic's own words (`Metric.words`); with no statistic in the reading, the one the question's words name |
| Matchups declined as outside the data (4 of 5) | `matchup_facts.py`: the tracking table `player_matchups`, every regular season held summed when none is named; defenders of a player (fewest points per 100 possessions, lowest FG%, most points, most possessions), attackers a defender guarded, two players each way; small samples left out (40 possessions, 15 shots) |
| The writer cut a ranking to its leader ("who guards Jokić best?") | Live writer rule (SYSTEM_PROMPT only; WRITER_1 of the evaluations unchanged): the first, then the whole ranking as a numbered list |
| "Points allowed in the paint" declined as not recorded | `paint_facts.py`: made shots in NBA's restricted area and paint zones, two points each, per game, scored or allowed |
| "Best five-man lineup": an empty answer | Declined plainly: only two-man pairs are stored; points to the pair question and the Lineup Builder |
| Run 2 regression: "opponent FG% when he defends" taken as a matchup | Statistics named after defending, and "compare", stay season questions unless matchup words are used |

`tests/test_matchups.py` holds the routing cases (no database, no model). The paint fix and the regression fix were checked
offline only (direct database calls and unit tests), as the user's model credit was running low.
