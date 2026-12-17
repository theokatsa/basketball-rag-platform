# Demo script for the defence (about 10 minutes)

Every chat question below was asked on the running site on 2026-12-17; the expected answer is what came back.
Run them all again the morning of the defence (answers about 2025-26 change as the season goes on).
Type the questions exactly as written: other wordings of some of them are known to fail (see the end).

**Before you start:** back end and front end running, Gemini credit checked, browser zoom 125%, a fresh chat,
the backup video open in another window.

---

## Part 1 — "How it works" page (1.5 min)

**Do:** open How it works. Run one question through both readers and the four search methods side by side.

**Say:** "A standard RAG system retrieves text passages by meaning. Here you can see that the vector search finds
documents *about* the right topic, but it cannot rank or filter: no document says 'I am the league's best'. On my
retrieval test, vector search scored 0.45 nDCG, and turning the question into a structured plan scored 0.88. That
is why the platform calculates instead of retrieving numbers."

---

## Part 2 — Scout chat (5 min)

### 2.1 It calculates what no document says

**Ask:** `Who led the league in points per game in 2024-25?`

**Expect:** Shai Gilgeous-Alexander, 32.7 (Oklahoma City Thunder); then Giannis 30.4, Jokić 29.6, Edwards 27.6,
Tatum 26.8; "qualified players played at least 58 games"; citations [1], [2]; confidence 0.95.

**Say:** "The language model only read the question. The number comes from the database, with the NBA.com
minimum of 58 games applied. Every number in the answer is checked against the sources, and the model and the
rule-based reader agreed, so confidence is high."

### 2.2 Follow-up

**Ask:** `and at home?`

**Expect:** understood as "...points per game at home in the 2024-25 regular season"; Gilgeous-Alexander 33.4,
Giannis 31.5, Jokić 31.0; minimum scaled to 30 home games.

**Say:** "Follow-ups are rewritten into a complete question, and the minimum is scaled to the slice of games."

### 2.3 The reading is visible and can be corrected

**Ask:** `Who shot the best from three with at least 200 attempts in 2024-25?`

**Expect:** Zach LaVine, 44.6%; Prince and Jerome 43.9%, Krejčí 43.7%, Batum 43.3%; condition "at least 200 total
threes attempted"; confidence 0.95.

**Do:** point at the chips (players, condition, measure). Change the condition from 200 to 400 attempts and press
**Recalculate**. Read out the new leader. (Not run in advance: do it once while rehearsing.)

**Say:** "The model translates the question into this structured query, and the user can see and correct it.
Recalculating does not call the model again. The model never writes a number."

### 2.4 It declines what it cannot answer

**Ask:** `Who won MVP in 2019?`

**Expect:** declined: "Award winners, All-Star selections, the draft, contracts and salaries are not in the
database..."

**Say:** "On the held-out test set, the same model answering alone declined 18 of these 64 questions when told to
guess. The platform declined all 64."

(Second example if asked: `What was Stephen Curry's career high in points?` → declined, careers are not held.)

### 2.5 Play-by-play depth

**Ask:** `Tyrese Haliburton game-winners in the 2025 playoffs`

**Expect:** 3 game-winners: 29 April vs Milwaukee (layup, 1.4 s, overtime, 119-118), 6 May at Cleveland (three,
1.1 s, 120-119), 5 June at Oklahoma City (jumper, 0.3 s, 111-110); the definition of a game-winner.

**Say:** "These come from 3,959 games of play-by-play. The definition is fixed in code and stated in every
answer. The clocks match the public record."

**Ask (optional):** `What was the longest made shot of the 2024-25 season?`

**Expect:** Nikola Jokić, 66 feet, end of the third quarter vs Sacramento, 23 January 2025; next Jokić 62, Kuzma 55.

### 2.6 Across seasons

**Ask:** `Most wins in close games decided by 5 points or fewer`

**Expect:** Orlando Magic 2025-26, 19 wins by 1 to 5 points; Lakers 2023-24 18; Rockets 2024-25 and Nuggets
2025-26 15; Hawks 2024-25 14.

**Say:** "No season named means every season held, each team-season counted on its own. That rule came from my
hand scoring of the answers."

### 2.6b A player against a team (optional)

**Ask:** `How did Nikola Jokic play against the Lakers?`

**Expect:** his line in 2 games against the Lakers in 2025-26 (26.0 points, 14.0 rebounds, 13.5 assists) against his
season (27.7, 12.9, 10.7), then season by season (2023-24: 3 games, 29.3 points; 2024-25: 3 games, 24.7) and all 3
seasons together: 8 games, 26.8 points, 12.1 rebounds, 9.6 assists.

**Say:** "A scout asked for the whole line and the history, not one number. That came from my hand scoring."

(Alternative: `How does Shai Gilgeous-Alexander play at home versus away?` → 31.2 points at home, 31.0 on the road;
47.7% from three on the road against 31.8% at home.)

### 2.7 Show a failure on purpose

**Ask:** `How many games did both teams score over 110 points in 2024-25?`

**Expect:** declined.

**Say:** "This is answerable from the data, but my query format has no way to put a condition on both teams of a
game, so it declines rather than answering an easier question. Two of the ten wrong answers on the held-out set
were of this kind. It is the first item of future work."

---

## Part 3 — Player page (2 min)

Check these on the page the day before; they were not run in this script.

1. **Stephen Curry → Projection:** 2026-27, 23.4 points, likely range 19.7–26.6. "Ridge regression on the change
   from one season to the next, trained on 25 seasons. It beats 'same as this season' on every number. I report
   that the ranges are too narrow: 70–80% of real values fell inside instead of 80%."
2. **Similar tab, Find similar:** the learned measure. "A player's own next season is his closest match 84% of
   the time among players the model never saw."
3. **Historical comparables:** "the ten most similar players of 2000-2023 at the same age, and how many became
   stars."

(Chat alternative: `Which players are most similar to Jalen Brunson?` → Jamal Murray, De'Aaron Fox, CJ
McCollum, Donovan Mitchell, Keyonte George.)

---

## Part 4 — Back to the slides (30 s)

Fourth set: 60 of 70 right and 64 of 64 declined, against 17 of 70 for the model alone. Comparison set: 98%
against 59%.

---

## If something fails live

- The model does not answer (credit, network): the site falls back to the rule-based reader. Say: "This is
  requirement 4: without the model the platform still answers, with lower quality." Then switch to the video.
- An answer differs from this script: read it, check that it has sources, and move on.

## Do not ask in the demo

- "Spurs best lineup": the platform rates a five-man lineup you name; it does not keep the lineups a team used.
- "Which teams are over .500 in the West?": lists the whole conference.
- Anything about the Bam Adebayo 83-point game, until checked against an outside source.

Fixed on 2026-12-17 and safe to ask now (technical record, part 32.10): "Which team lost the most games by 20 or more
points?" (Wizards 2025-26, 28), "Which team won the most games by 1 to 5 points?" (Magic 2025-26, 19), "celtics vs
lakers", "Who are the most similar players to Cooper Flagg?".
