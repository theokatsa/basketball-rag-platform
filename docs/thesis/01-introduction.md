# 1. Introduction

## 1.1 Motivation

Scouts, analysts and fans ask questions about basketball statistics in ordinary language: "who led the league in
assists?", "how did Curry play against the Suns?", "which team won the most games decided by five points or
fewer?". The answers exist, but they sit in tables of box scores, play-by-play logs and shot charts, and getting
them out takes either a specialised search tool with its own syntax or a query language.

Large language models (LLMs) understand such questions well, and they answer fluently. They are, however, poor
sources of statistics. Their knowledge stops at a training cut-off, they cannot count over thousands of games, and
when they do not know a number they tend to produce a plausible one. In this work the same model,
`gemini-3.5-flash-lite`, answered 59% of a set of 148 in-scope questions correctly from memory, about a season it
had seen in training; on a season after its training it said the season "is ongoing" and declined almost
everything (Chapter 6).

Retrieval-Augmented Generation (RAG) addresses this by retrieving evidence first and letting the model write only
from it (Lewis et al., 2020). In its usual form the evidence is text passages found by vector similarity. Sports
statistics expose a weakness of that form: most questions ask for a number that no passage contains ("most 40-point
games", "points per game at home in January") and that must be calculated, and embedding similarity cannot rank,
filter or count. Part of this thesis is the measurement of that weakness and the design that answers it.

## 1.2 Aim and research questions

The aim is to design, build and evaluate a scouting platform for NBA statistics in which a language model is used
for what it is good at, reading the question and writing the answer, while every number comes from a database.

The thesis answers four questions:

1. **RQ1 — Retrieval.** How well do keyword, vector and hybrid retrieval find the evidence for statistical
   questions, and what does a structured plan add?
2. **RQ2 — Reading.** Can a language model that translates a question into a structured, validated query, with the
   calculation left to the database, answer questions written by other people more accurately than a rule-based
   reader, and than the same model answering alone?
3. **RQ3 — Writing and abstaining.** Are the written answers faithful to the evidence, and can the system tell
   when it should not answer?
4. **RQ4 — Scale.** Does the design hold when the data (seasons, vectors) and the number of users grow?

## 1.3 Contributions

- A working platform: a FastAPI back end over PostgreSQL with pgvector, a React front end with a chat ("Scout")
  and pages for players, teams, games, shot charts and play-by-play, three NBA seasons with play-in and playoffs.
- A question-answering design in which the language model fills a schema-validated structured query
  (`StatQuery`) and never writes a number; the database calculates, a grounding check verifies every number of the
  written answer against the sources, and the answer carries a confidence.
- A learned measure of player similarity, trained so that a player's own other games are his nearest match, and
  next-season projections with ranges, both tested on data they were not fitted on.
- An evaluation protocol with four question sets, three of them written outside the project, each frozen with a
  checksum before it was run, and the last one run exactly once at the end; a head-to-head of the platform against
  the same language model alone; two rounds of human scoring of the written answers; and a scaling experiment.

## 1.4 Main result in brief

On the held-out fourth question set (138 questions from the web, never seen during development) the platform with
the language-model reader answered 60 of 70 answerable questions correctly (86%) and declined all 64 questions it
should decline. The same model alone got 6 of 70 right when cautious and 17 of 70 when told to guess; the
rule-based reader got 31 of 70 (Chapter 6).

## 1.5 Structure

Chapter 2 introduces RAG, vector search and the related work. Chapter 3 describes the data, Chapter 4 the system.
Chapter 5 sets out how it was evaluated, Chapter 6 the results, and Chapter 7 discusses them and their limits.
Chapter 8 concludes and names future work.
