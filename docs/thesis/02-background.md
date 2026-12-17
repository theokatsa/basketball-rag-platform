# 2. Background and related work

## 2.1 Language models and hallucination

A large language model generates text one token at a time from patterns learned in training. It has no access to
data after its training cut-off and no mechanism for exact counting over large tables. When the answer is not in what
it learned, it may produce fluent but false content, a behaviour known as hallucination (Ji et al., 2023). For
statistics the effect is direct: a wrong number looks exactly like a right one.

## 2.2 Retrieval-Augmented Generation

RAG combines a retriever with a generator: the retriever finds passages relevant to the question, and the generator
conditions its answer on them (Lewis et al., 2020). Surveys describe the common pipeline (indexing, retrieval,
generation) and its extensions: query rewriting, hybrid retrieval, re-ranking and the use of structured data (Gao et
al., 2023). Evaluation frameworks separate the retriever's quality from the faithfulness of the generated text to
the retrieved context (Es et al., 2024); this thesis measures both, the second partly by hand.

## 2.3 Embeddings and vector search

A sentence embedding maps text to a fixed-length vector so that texts with similar meaning lie close together.
Sentence-BERT trains such embeddings with siamese networks (Reimers & Gurevych, 2019); the model used here,
`all-MiniLM-L6-v2` (384 dimensions), is a small distilled transformer in that family (Wang et al., 2020). Dense
retrieval with such vectors can outperform keyword search on open-domain questions (Karpukhin et al., 2020).

Exact nearest-neighbour search compares the query with every vector; its cost grows linearly. Approximate methods
trade a little recall for speed; Hierarchical Navigable Small World graphs (HNSW) walk a layered graph towards the
query (Malkov & Yashunin, 2020) and are available in libraries such as faiss (Johnson et al., 2021) and in
PostgreSQL through the pgvector extension. Keyword and vector results can be merged by Reciprocal Rank Fusion, which
combines ranks rather than scores (Cormack et al., 2009).

## 2.4 Questions over tables: text-to-SQL and structured queries

Answering a question over a database is traditionally a semantic-parsing problem: the question is translated into
a query language. Text-to-SQL benchmarks such as Spider (Yu et al., 2018) show that the task is hard across unseen
databases, and LLMs have made it far more accessible (Rajkumar et al., 2022). Free SQL generation, however, gives
the model the power to write any query, including a wrong one that runs without error. This thesis takes a narrower
route: the model fills a small JSON schema with a fixed vocabulary of statistics and operations, the schema is
validated, and fixed, tested code turns it into the calculation (Chapter 4).

## 2.5 Abstaining: selective prediction

A system that may decline to answer is judged on two axes: how often it answers (coverage) and how often its
answers are wrong (risk). Selective classification studies this trade-off (Geifman & El-Yaniv, 2017); the area under
the risk-coverage curve (AURC) summarises it in one number, lower being better (Geifman et al., 2019). Chapter 6
reports AURC for the platform's confidence.

## 2.6 Basketball analytics

Basketball statistics are built from counts per game (points, rebounds, assists, attempts and makes) and from rates
that adjust for pace and possessions (Oliver, 2004). Public leaderboards apply minimum samples before ranking rates
and averages; the platform follows the NBA.com minimums (58 games; 300 made field goals for field-goal percentage, 82
made threes for three-point percentage, 125 made free throws for free-throw percentage). Commercial tools answer
natural-language statistical questions (StatMuse) or offer structured search forms (Stathead, Basketball-Reference);
their example questions were used as outside test material in this work (Chapter 5), not their systems.

## 2.7 Position of this work

The design sits between classic RAG and text-to-SQL. Like RAG it shows numbered sources and asks the model to cite
them; like semantic parsing it calculates exact answers from structured data. What it adds is a measured case, in one
domain, for letting the model read and write but not count, with an evaluation that includes questions written
outside the project, the same model as a baseline, abstention, human scoring and scale.
