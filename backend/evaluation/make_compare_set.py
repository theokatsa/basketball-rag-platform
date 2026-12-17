"""Writes evaluation/compare_questions.py: the comparison set, the platform against the language model alone.

    python -m evaluation.make_compare_set            writes the file once; it refuses to overwrite it

Why a new set: the third set is development data now, and most of the fourth set's questions are about
2024-25, a season the language model (Gemini) had not seen to the end. This set is about the 2023-24
regular season, which the model saw in training and which is in the database in full, and every question
can be answered from the database. So both systems can in principle answer all of them, and the
comparison is about accuracy alone.

How the questions are made, decided before any system answered one:
  - seven kinds of question (the "source" of each): season leaders, a named player's average, a named
    player's total, teams, top-three lists, single games, and how many players reached a mark;
  - the templates and their wording are fixed here; the players, teams and statistics are drawn at random
    (seed below) from the 2023-24 data, players from those with at least 50 games;
  - a question whose answer is a tie is skipped, so every question has one right answer;
  - no question names the season: the model alone is told "2023-24" in its instructions, and the platform
    is pinned to 2023-24 (run_external.py --season 2023-24);
  - the answer keys are SQL, computed when a run starts, on the season tables pinned to 2023-24.
After writing, the file is frozen: its sha256 is in every report, and it is not edited.
"""

import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.stdout.reconfigure(encoding="utf-8")

from evaluation.pinning import key_connection, keys  # noqa: E402

SEASON = "2023-24"
SEED = 20231024  # the first day of the 2023-24 regular season
OUT = Path(__file__).parent / "compare_questions.py"
MIN_GAMES = 58  # the NBA's minimum for per-game leaders (70% of 82 games)

PLAYERS = """select p.id, p.full_name, count(*) gp, avg(b.points) ppg, avg(b.reb) rpg, avg(b.ast) apg, avg(b.stl) spg,
 avg(b.blk) bpg, avg(b.tov) tpg, avg(b.minutes) mpg, avg(b.tpm) tpmpg, sum(b.points) pts, sum(b.reb) reb, sum(b.ast) ast,
 sum(b.stl) stl, sum(b.blk) blk, sum(b.tpm) tpm, sum(b.tpa) tpa, sum(b.ftm) ftm, sum(b.fta) fta, sum(b.fgm) fgm, sum(b.fga) fga,
 sum(b.minutes) mins, max(b.points) high
 from player_box_scores b join players p on p.id = b.player_id where b.minutes > 0 group by p.id, p.full_name"""

# per-game and percentage statistics: (key, SQL value over PLAYERS, words, qualifier in words, SQL qualifier)
PER_GAME = [
    ("ppg", "ppg", "points per game", f"at least {MIN_GAMES} games", f"gp >= {MIN_GAMES}"),
    ("rpg", "rpg", "rebounds per game", f"at least {MIN_GAMES} games", f"gp >= {MIN_GAMES}"),
    ("apg", "apg", "assists per game", f"at least {MIN_GAMES} games", f"gp >= {MIN_GAMES}"),
    ("spg", "spg", "steals per game", f"at least {MIN_GAMES} games", f"gp >= {MIN_GAMES}"),
    ("bpg", "bpg", "blocks per game", f"at least {MIN_GAMES} games", f"gp >= {MIN_GAMES}"),
    ("mpg", "mpg", "minutes per game", f"at least {MIN_GAMES} games", f"gp >= {MIN_GAMES}"),
    ("tpg", "tpg", "turnovers per game", f"at least {MIN_GAMES} games", f"gp >= {MIN_GAMES}"),
    ("tpmpg", "tpmpg", "three-pointers made per game", f"at least {MIN_GAMES} games", f"gp >= {MIN_GAMES}"),
    ("fgp", "100.0 * fgm / nullif(fga, 0)", "field goal percentage", "at least 300 field goals made", "fgm >= 300"),
    ("tpp", "100.0 * tpm / nullif(tpa, 0)", "three-point percentage", "at least 82 three-pointers made", "tpm >= 82"),
    ("ftp", "100.0 * ftm / nullif(fta, 0)", "free throw percentage", "at least 125 free throws made", "ftm >= 125"),
]
TOTALS = [("pts", "total points"), ("reb", "total rebounds"), ("ast", "total assists"), ("stl", "total steals"),
          ("blk", "total blocks"), ("tpm", "three-pointers made"), ("ftm", "free throws made"), ("mins", "minutes played")]
GAME = [("points", "points"), ("reb", "rebounds"), ("ast", "assists"), ("tpm", "three-pointers"), ("blk", "blocks"), ("stl", "steals")]


def q_player(where: str) -> str:
    return f"select {{v}} from ({PLAYERS}) s where {where}"


def main():
    if OUT.exists():
        sys.exit(f"{OUT.name} exists and is frozen; delete it by hand only if it was never run.")
    rng = random.Random(SEED)
    out: list[dict] = []

    def add(kind, check, text, sql):
        out.append({"id": len(out) + 1, "source": kind, "ref": len(out) + 1, "original": text, "text": text, "check": check, "reason": None, "sql": sql})

    with key_connection(SEASON) as kc:
        def unique_top(sql_rows: str) -> bool:  # the first two values differ: one right answer
            rows = list(kc.exec_driver_sql(sql_rows).all())
            return len(rows) == 1 or (len(rows) >= 2 and rows[0][1] != rows[1][1])

        # 1. season leaders (lead), 20: every per-game statistic and every total, wording drawn
        leaders = [(w, v, qw, qs) for _, v, w, qw, qs in PER_GAME] + [(w, k, None, "true") for k, w in TOTALS]
        for words, value, qual_words, qual_sql in leaders:
            if len([o for o in out if o["source"] == "leaders"]) >= 20:
                break
            rows = f"select full_name, round(({value})::numeric, 3) from ({PLAYERS}) s where {qual_sql} and ({value}) is not null order by 2 desc limit 2"
            if not unique_top(rows):
                continue
            among = f" among players with {qual_words}" if qual_words else ""
            text = rng.choice([f"Who led the league in {words}{among}?", f"Which player had the most {words}{among}?" if not words.endswith("percentage") else f"Which player had the best {words}{among}?"])
            add("leaders", "lead", text, f"select full_name from ({PLAYERS}) s where {qual_sql} and ({value}) is not null order by ({value}) desc limit 1")

        players = [tuple(r) for r in kc.exec_driver_sql(f"select id, full_name, fga, tpa, fta from ({PLAYERS}) s where gp >= 50 order by full_name").all()]
        drawn = rng.sample(players, 60)

        # 2. a named player's average (num), 35
        for pid, name, fga, tpa, fta in drawn[:35]:
            options = [("ppg", "points per game"), ("rpg", "rebounds per game"), ("apg", "assists per game")]
            if tpa >= 150:
                options.append(("100.0 * tpm / nullif(tpa, 0)", "three-point percentage"))
            if fta >= 150:
                options.append(("100.0 * ftm / nullif(fta, 0)", "free throw percentage"))
            value, words = rng.choice(options)
            text = rng.choice([f"How many {words} did {name} average?", f"What was {name}'s {words}?"]) if "per game" in words else f"What was {name}'s {words}?"
            add("player average", "num", text, f"select round(({value})::numeric, 2) from ({PLAYERS}) s where id = {pid}")

        # 3. a named player's total (num), 20
        for pid, name, *_ in drawn[35:55]:
            value, words = rng.choice([("gp", "games did {n} play"), ("pts", "points did {n} score in total"), ("tpm", "three-pointers did {n} make"),
                                       ("reb", "rebounds did {n} have in total"), ("ast", "assists did {n} have in total"), ("high", "points did {n} score in his best game")])
            add("player total", "num", f"How many {words.format(n=name)}?", f"select {value} from ({PLAYERS}) s where id = {pid}")

        # 4. teams (num and lead), 25
        teams = [r[0] for r in kc.exec_driver_sql("select distinct t.full_name from team_box_scores g join teams t on t.nba_team_id = g.nba_team_id order by 1").all()]
        team_sql = "from team_box_scores g join teams t on t.nba_team_id = g.nba_team_id"
        for team in rng.sample(teams, 14):
            add("teams", "num", rng.choice([f"How many games did the {team} win?", f"How many wins did the {team} have?"]),
                f"select count(*) filter (where g.won) {team_sql} where t.full_name = '{team}'")
        for team in rng.sample([t for t in teams], 6):
            value, words = rng.choice([("g.points", "points per game did the {t} score"), ("g.opponent_points", "points per game did the {t} allow")])
            add("teams", "num", f"How many {words.format(t=team)}?", f"select round(avg({value})::numeric, 2) {team_sql} where t.full_name = '{team}'")
        for value, order, text in [("count(*) filter (where g.won)", "desc", "Which team won the most games?"),
                                   ("count(*) filter (where g.won)", "asc", "Which team won the fewest games?"),
                                   ("avg(g.points)", "desc", "Which team scored the most points per game?"),
                                   ("avg(g.opponent_points)", "asc", "Which team allowed the fewest points per game?"),
                                   ("avg(g.tpm)", "desc", "Which team made the most three-pointers per game?"),
                                   ("avg(g.reb)", "desc", "Which team had the most rebounds per game?")]:
            if len([o for o in out if o["source"] == "teams"]) >= 25:
                break
            rows = f"select t.full_name, round(({value})::numeric, 3) {team_sql} group by t.full_name order by 2 {order} limit 2"
            if unique_top(rows):
                add("teams", "lead", text, f"select t.full_name {team_sql} group by t.full_name order by {value} {order} limit 1")

        # 5. top-three lists (names), 15
        lists = [(w, v, qw, qs) for _, v, w, qw, qs in PER_GAME] + [(w, k, None, "true") for k, w in TOTALS]
        rng.shuffle(lists)
        for words, value, qual_words, qual_sql in lists:
            if len([o for o in out if o["source"] == "top three"]) >= 15:
                break
            rows = list(kc.exec_driver_sql(f"select full_name, round(({value})::numeric, 3) from ({PLAYERS}) s where {qual_sql} and ({value}) is not null order by 2 desc limit 4").all())
            if len(rows) < 4 or rows[2][1] == rows[3][1]:  # third and fourth tied: no single top three
                continue
            among = f" among players with {qual_words}" if qual_words else ""
            best = "highest" if words.endswith("percentage") else "most"
            add("top three", "names", rng.choice([f"Who were the top three players in {words}{among}?", f"Which three players had the {best} {words}{among}?"]),
                f"select full_name from ({PLAYERS}) s where {qual_sql} and ({value}) is not null order by ({value}) desc limit 3")

        # 6. single games (lead and num), 20
        game_sql = "from player_box_scores b join players p on p.id = b.player_id where b.minutes > 0"
        for col, words in GAME:
            rows = f"select p.full_name, b.{col} {game_sql} order by 2 desc limit 2"
            if unique_top(rows):
                add("single games", "lead", f"Who had the most {words} in a single game?", f"select p.full_name {game_sql} order by b.{col} desc limit 1")
        for col, words in [("points", "points"), ("tpm", "three-pointers")]:
            add("single games", "num", f"What was the most {words} a player had in one game?", f"select max(b.{col}) {game_sql}")
        add("single games", "num", "What was the most points a team scored in one game?", f"select max(g.points) {team_sql}")
        for pid, name, *_ in drawn[55:60] + rng.sample([p for p in players if p not in drawn], 20):
            if len([o for o in out if o["source"] == "single games"]) >= 20:
                break
            col, words = rng.choice([("points", "points"), ("reb", "rebounds"), ("ast", "assists")])
            add("single games", "num", f"What was {name}'s season high in {words}?", f"select max(b.{col}) {game_sql} and b.player_id = {pid}")

        # 7. how many players reached a mark (num), 15
        marks = [("ppg", 20), ("ppg", 25), ("ppg", 30), ("rpg", 10), ("rpg", 12), ("apg", 7), ("apg", 9), ("spg", 1.5), ("bpg", 1.5),
                 ("tpmpg", 3), ("mpg", 35), ("pts", 2000), ("tpm", 250), ("reb", 800), ("ast", 600)]
        names = {k: w for k, _, w, _, _ in PER_GAME} | dict(TOTALS)
        for col, mark in marks:
            per_game = col in {k for k, *_ in PER_GAME}
            qual = f" (at least {MIN_GAMES} games)" if per_game else ""
            text = f"How many players averaged at least {mark} {names[col]}{qual}?" if per_game else f"How many players had at least {mark} {names[col]}?"
            add("reached a mark", "num", text, f"select count(*) from ({PLAYERS}) s where {col} >= {mark}" + (f" and gp >= {MIN_GAMES}" if per_game else ""))

        for q in out:  # every key runs and gives an answer
            got = keys(kc, q["sql"])
            assert got and got != ["None"], (q["id"], q["text"], got)

    lines = ['"""The comparison set (made by evaluation/make_compare_set.py, seed %d, on %s). Frozen: do not edit."""' % (SEED, SEASON), "", "C = ["]
    lines += [f"    {q!r}," for q in out]
    lines += ["]", ""]
    OUT.write_text("\n".join(lines), encoding="utf-8")
    from collections import Counter
    print(len(out), "questions:", dict(Counter(q["source"] for q in out)))


if __name__ == "__main__":
    main()
