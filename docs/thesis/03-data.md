# 3. Data

## 3.1 Source

All statistics come from NBA.com's public statistics endpoints, read through the open-source `nba_api` Python
package. Ingestion scripts (`backend/scripts/ingest_*.py`, `download_pbp.py`, `build_plays.py`) download, clean and
load them; the index of retrievable documents is rebuilt after every ingestion (`build_rag_index.py`, which embeds
only what changed).

## 3.2 What the platform holds

| Data | Coverage | Where |
|---|---|---|
| Players, teams, rosters, ages, experience, positions | 3 seasons | PostgreSQL (Supabase) |
| Box scores of every game (player and team) | 2023-24, 2024-25, 2025-26 | PostgreSQL |
| Play-in and playoff games | the same seasons, in separate `postseason_*` tables | PostgreSQL |
| Shots with location and zone | the same seasons | PostgreSQL |
| One-on-one matchups, lineups, pairs | the same seasons | PostgreSQL |
| Play-by-play | 3,959 games (regular season, play-in and playoffs) | files, indexed into plays and games |
| History: box scores, shots, season totals, All-Star and All-NBA | 2000-01 to 2022-23 | local Parquet files (31 MB), training only |

Play-in and playoff games are never mixed with the regular season; play-in games do not count towards the
playoffs, as on NBA.com (technical record, part 22). The current season, 2025-26, was still in progress when the
work was done. The older seasons are kept on the development computer rather than in the database because the free
database plan allows 500 MB, of which about 430 MB is used.

**Checks.** The play-by-play ends on the box score's final score in 3,957 of 3,959 games. Known plays come out as
they were reported (for example Tyrese Haliburton's three game-winning or tying shots of the 2025 playoffs, with
their clocks), and the longest made shot of 2024-25 agrees with NBA.com's separate shot-chart feed (part 29.1).
Several answer keys of the fourth test set could be compared with numbers printed on quiz pages written outside
the project (rebounds leader 13.9, blocks leader 2.4, FG% 70.6%, FT% 93.3%, 3P% 45.6%, steals 3.0, most wins 68, most
losses 65); all agree (part 17).

## 3.3 Derived data

**Documents for retrieval.** Each document answers one kind of question about one entity: a player's season,
shot profile, matchups, recent form; a team's season; pairs of team-mates; a game. In 2024-25 there are 3,127
documents (569 player seasons, 447 shot profiles, 429 matchup documents, 392 form documents, 30 team seasons, 30 pair
documents, 1,230 games), 9,384 over the three seasons. Each stores the text, its 384-number embedding, a full-text
index and the same facts as numbers. Documents are kept under 256 tokens, the length the embedding model reads.

**Vectors of players.** Two kinds: 12 averages as z-scores (how far a player is from the league mean, in standard
deviations), and a learned 32-number description built from 42 features of role, scoring, shot selection,
passing, rebounding and defence (Chapter 4.6). A style-only version leaves minutes out.

**Plays.** From the play-by-play, every made shot, the misses of the last two minutes, and every technical and
flagrant foul, each with the clock and the score before and after; and per team and game, the largest lead, lead
changes, times tied and the longest run. The definitions (buzzer-beater, game-winner, go-ahead, and-one, run and
others) are fixed in code and repeated in every answer that uses them (part 29.1).

**Audience data.** Page views of 600 simulated scouts (14,438 views) feed "most viewed", "trending" and "users
also viewed". They are simulated because the platform has not had enough real users; this is stated wherever
they appear. Questions asked on the Scout page and the feedback given on answers are logged without any personal
data (part 15).

## 3.4 Statistical conventions

- Rates and averages are ranked only over players who meet the NBA.com leaderboard minimums: 58 games; for
  percentages, 300 made field goals, 82 made threes, or 125 made free throws. The minimums are scaled to a slice of
  the season (for example, games at home), and a minimum stated in the question replaces them. Totals have no
  minimum.
- A "season" is the regular season unless the question names the play-in or playoffs.
- Positions are stored as guard, forward and center only; questions about point guards or small forwards are
  answered for the stored position and say so.
