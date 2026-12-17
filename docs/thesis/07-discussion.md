# 7. Discussion and limitations

## 7.1 What the results say

**Embeddings find, they do not count.** Vector search found the right kind of document about as well as one would
expect from a small general model, and was useless for rankings and filters (nDCG 0.05). This is not a weakness of
MiniLM that a better embedding would fix: no document says "I am the league's best", and "under 25" sits next to "over
25" in any embedding space. For statistics, the retrieval step has to be a calculation.

**Let the model read, not count.** The same language model gets 59% of in-scope questions right from memory on a season
it saw, and 98% when it only translates the question into a structured query. On the held-out fourth set the gap is
wider (17 of 70 guessing, 60 of 70 in the platform), because the season is partly after its training. The model's
contribution is real and specific: compared with the word-matching reader on the same calculation it nearly doubles the
right answers (31 → 60 of 70) and turns declining from a coin toss (29 of 64) into a reliable behaviour (64 of 64).

**A narrow interface is a feature.** Because the model fills a small schema instead of writing SQL, a misreading can be
seen and corrected by the user (the chips), and code checks names and statistics before anything is calculated. The
price is coverage: a question whose condition the schema cannot express (streaks, "as a teenager", conditions on both
teams of a game) is either declined or, worse, answered without the condition. That is the main remaining source of
error on the third set and a visible one on the fourth.

**Agreement is a good confidence signal, with one blind spot.** On the fourth set, when both readers agreed, 30 of 31
answers were right. On the third set, agreement failed when both readers dropped the same condition. A signal for
"words of the question that no field accounts for" would cover that case; it was not built.

**The writer is not the weak link.** Across 117 automatically checked written answers, the writer never turned a right
calculated sentence into a wrong answer. Its faults are of a different kind: it sometimes subtracts two source numbers,
and early on it gave the bare answer where a scout wanted the context (the closest player, the numbers behind a ranking,
every season). The hand scores rose after instructions asked for that context.

**What users mean matters as much as what they type.** The biggest single theme of the hand-scoring notes was scope: a
question that names no season was meant as "any season held", not the current one. The evaluation, pinned to one
season for repeatability, cannot see this; the live site now answers over every season held unless the question says
"this season".

## 7.2 Threats to validity

- **One author.** The author wrote the platform, the answer-key SQL, the comparison set's templates and both hand
  scores. The outside sets reduce this for the wording of questions, not for the keys or the scoring. The hand scores
  were not blind and had a single rater; no agreement between raters can be reported.
- **Small and partly used test sets.** The fourth set has 70 answerable and 64 should-decline questions; differences of
  a few questions are within noise. The third set, the comparison set and both hand-scoring samples have been used.
- **Different difficulty.** The fourth set is easier in its wording than the third, so 86% on it and 48% on the third
  set do not measure the same thing.
- **Lenient grading.** A number counts as right if it appears in the answer, which favours long answers; the same rule
  applies to every system compared.
- **One season pinned.** The evaluations measure the 2024-25 regular season. Multi-season behaviour of the live site
  (every season held, head-to-head by season, runs of games) was checked by hand only.
- **The baseline's knowledge.** The model's training ends during 2024-25, so on the fourth set the model alone is
  partly answering about a season it has not seen. The comparison set on 2023-24 was made for that reason.
- **One provider, one size.** Only small, cheap models were used (`gemini-3.5-flash-lite`, GPT-4o-mini). Larger models
  may read better; the design does not depend on the model.
- **Simulated audience.** "Most viewed", "also viewed" and the volume test use simulated scouts; the blind similarity
  test and the user study (Scout feedback) were built but have too few participants to report.
- **Laptop scale.** The load test ran client and server on one laptop with one process, without the language model
  under load.

## 7.3 Limitations of the platform

- Conditions the schema cannot express: both teams of a game, non-statistical lookups (nicknames, cities), records
  against every team at once, "scored in every game".
- Per-100-possession numbers are not stored; positions are only guard, forward and center.
- The projection ranges are too narrow (70–80% instead of 80%).
- The automatic owner check misfires on the current answer format and needs rewriting.
- Older seasons (2000-01 to 2022-23) are used only for training and history, not served, because of the free
  database's 500 MB.
- The language model costs money per question and is rate-limited by the provider; the site falls back to the
  word-matching reader without it.

## 7.4 Ethics and data

The data are public statistics about professional athletes. The Scout logs store no account, name or address; a
random number kept by the browser groups one visitor's questions, and logging can be switched off on the page. The
reader is instructed to decline personal, non-statistical questions about players, which the outside test sets contain
("would you let your daughter marry him?").
