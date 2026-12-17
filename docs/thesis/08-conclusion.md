# 8. Conclusion and future work

## 8.1 Answers to the research questions

**RQ1 — Retrieval.** Keyword, vector and hybrid retrieval find the right document for lookups but cannot answer
rankings or filters (nDCG@6 0.34, 0.45 and 0.41); a structured plan raises nDCG to 0.88. Hybrid search did not beat
vector search, and fine-tuning the embeddings learned the training templates rather than basketball. For statistics,
the "retrieval" of RAG is best done as a calculation, with vector search kept for documents and for similar players.

**RQ2 — Reading.** A language model that only translates the question into a validated structured query, with the
calculation left to the database, answered 60 of 70 answerable held-out questions right (86%) and declined all 64 it
should, against 31 and 29 for the rule-based reader and 6–17 right for the same model answering alone. On a season the
model saw in training, it scored 98% inside the platform against 59% from memory.

**RQ3 — Writing and abstaining.** The writer never turned a right calculated answer into a wrong one, cited its sources
in 95–98% of answers and kept to source numbers in 89–98%. Author-scored quality rose from 1.25 / 1.05 / 1.80
(faithful / complete / clear, out of 2) to 1.68 / 1.68 / 1.85 after the instructions were revised. Confidence from the
agreement of two readers separates right from wrong on held-out questions (AURC 0.020; 30 of 31 agreeing answers
right), but cannot see a condition both readers ignore.

**RQ4 — Scale.** The data side scales: one-season questions do not slow down with 23 seasons, and exact vector search
stays far below the network's round trip up to the size of 25 seasons, with a one-line index for beyond. The serving
side needed a response cache, after which one process served three to four times as many pages without errors up to
50 simultaneous simulated scouts.

## 8.2 Conclusion

The thesis set out to build a sports analytics platform on RAG and vector databases, and found that the standard form
of RAG, retrieval of passages by embedding similarity, is not enough for statistics. What works is a division of
labour: the language model reads the question into a narrow, checkable form and writes the answer from numbered
sources; the database calculates every number; checks verify the result; and a confidence tells the user when to
doubt it. Vector search keeps its place where similarity is the question: finding documents, and finding players who
play alike.

## 8.3 Future work

1. **A richer query schema**: conditions on both teams of a game, streaks and spans of games, records against every
   opponent, non-statistical lookups.
2. **A "words not accounted for" signal**, so that confidence drops when part of the question is not represented in
   the structured query.
3. **A user study**: questions, answer verdicts and the blind similarity test from scouts and fans other than the
   author, with a second rater for the hand scores.
4. **A fresh held-out set** for any change made after the fourth set, and runs with larger language models.
5. **Calibrated projection ranges**, widened on training data, and tested on the next season when it ends.
6. **Deployment at scale**: several server processes, the HNSW index past 100,000 vectors, and older seasons served
   from Parquet through DuckDB.
7. **A rewritten owner check** that pairs numbers with players, not with the team or season written after them.
