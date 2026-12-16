"""Questions for the live site: several seasons, the word-matching reader, single plays, stretches of the season and the
chat's memory (docs/vector-and-rag.md part 29).

A DEVELOPMENT set, written on 2026-12-01 while those parts were built, and the system was changed until it passed: it
guards against breaking them later and is not evidence of how well they work on questions nobody has seen (that is the
fourth test set's job). Its numbers must not be reported as a test result.

Every key was checked outside the system: "sql" by a query of its own on the raw tables (player_box_scores,
team_box_scores, team_period_scores, postseason_*), "shots" against NBA.com's shot charts (another NBA.com feed than the
play-by-play), "record" against the public record of the NBA. An answer passes when it contains every expected piece.

    python evaluation/run_live.py            (no language model is called: the word-matching reader, no writer)
"""

LIVE = [
    # player games and seasons
    (1, "Most points in a game this season", ["Bam Adebayo", "83"], "sql"),
    (2, "Who scored the most points on Christmas Day 2024?", ["Victor Wembanyama", "42"], "sql, record"),
    (3, "Who scored 50 points in a game this season?", ["17 games", "Bam Adebayo 83"], "sql"),
    (4, "Most points in a losing effort", ["Anthony Edwards 55"], "sql"),
    (5, "Who shot the best from three with at least 200 attempts?", ["the highest", "At least 200 threes attempted"], "the minimum stated, best first"),
    (6, "Jalen Brunson points per game between January 1 and February 15, 2025", ["27.6", "20 games"], "sql"),
    (7, "Who made the most threes in March 2025?", ["Luka Dončić", "64"], "sql"),
    (8, "Who scored the most points in December 2024?", ["Nikola Jokić", "451"], "sql"),
    (9, "Who averaged the most points after the All-Star break in 2024-25?", ["Shai Gilgeous-Alexander", "33.2"], "sql (from 19 February 2025)"),
    (10, "How many games in a row did Nikola Jokic have a double-double?", ["13 games"], "sql"),
    (11, "How many straight games did Stephen Curry make a three in 2024-25?", ["49 games"], "sql"),
    (12, "Who had a triple-double on Christmas Day 2025?", ["Nikola Jokić", "56 points"], "sql"),
    # teams, slices of the season, situations
    (13, "Warriors record in January 2025", ["8-8"], "sql"),
    (14, "Lakers record when trailing at halftime", ["14-26"], "sql (2025-26)"),
    (15, "What was the Thunder's record in back-to-backs?", ["7-7"], "sql (2025-26, second night)"),
    (16, "Celtics record against Western Conference teams", ["20-10"], "sql (2025-26)"),
    (17, "Lakers record without LeBron James this season", ["14-8"], "sql (2025-26)"),
    (18, "Celtics record in the first half of the 2024-25 season", ["39-16"], "sql (to 13 February 2025)"),
    (19, "Which team had the best record in 2024-25?", ["Oklahoma City Thunder", "68"], "record"),
    # games
    (20, "What was the score of the Lakers vs Warriors game on Christmas 2024?", ["115-113"], "sql, record"),
    (21, "Who won the Knicks Celtics game on October 22, 2024?", ["Boston Celtics", "132-109"], "sql, record"),
    (22, "Results of games on March 1, 2025", ["Washington Wizards beat the Charlotte Hornets 113-100"], "sql"),
    (23, "When was the last time the Lakers beat the Celtics?", ["23 January 2025", "117-96"], "sql (both 2025-26 games were losses)"),
    # playoffs
    (24, "Who won the 2025 NBA championship?", ["Oklahoma City Thunder", "Indiana Pacers", "4-3"], "record"),
    (25, "Who won the 2024 Finals?", ["Boston Celtics", "Dallas Mavericks", "4-1"], "record"),
    (26, "How did the Knicks do in the 2025 playoffs?", ["Detroit Pistons 4-2", "Boston Celtics 4-2", "Indiana Pacers beat the New York Knicks 4-2"], "record"),
    (27, "Which teams played in the 2025 play-in?", ["8 teams", "Atlanta Hawks", "Sacramento Kings"], "record"),
    # single plays
    (28, "Who hit the game-winner in the Pacers Cavaliers game on May 6, 2025?", ["Tyrese Haliburton", "1.1 seconds"], "record, shots (0:01 left)"),
    (29, "What was the longest made shot of 2024-25?", ["Nikola Jokić", "66-foot"], "shots (66 feet)"),
    # every season and kind of games held (added 2026-12-01): 2023-24 and 2025-26, play-in and playoffs
    (30, "Who scored the most points in a game in 2023-24?", ["Luka Dončić 73"], "sql, record"),
    (31, "Who scored 70 points in a game in 2023-24?", ["2 games", "Luka Dončić 73", "Joel Embiid 70"], "sql"),
    (32, "Which teams played in the 2024 play-in?", ["8 teams", "Los Angeles Lakers beat New Orleans Pelicans 110-106"], "sql"),
    (33, "Who scored the most points in the 2024 playoffs?", ["Luka Dončić", "635"], "sql"),
    (34, "Who hit the game-winner in the Nuggets Lakers game on April 22, 2024?", ["Jamal Murray", "101-99"], "record, sql"),
    (35, "Which teams played in the 2026 play-in?", ["8 teams", "Charlotte Hornets", "Portland Trail Blazers"], "sql"),
    (36, "Who won the 2026 NBA championship?", ["New York Knicks", "San Antonio Spurs", "4-1"], "sql"),
    (37, "Who scored the most points in the 2026 playoffs?", ["Jalen Brunson", "539"], "sql"),
]

# Conversations: each turn is asked with the memos of the turns before it, as the chat page does.
CHATS = [
    ("c1", [("Who scored the most points in the 2025 playoffs?", ["Shai Gilgeous-Alexander", "688"]),
            ("How many assists did he have?", ["150"]),
            ("And in the regular season?", ["486"]),
            ("What about Jalen Brunson?", ["475"])], "sql"),
    ("c2", [("What was the score of the Lakers Celtics game on January 23, 2025?", ["117-96"]),
            ("Who scored the most points in that game?", ["Anthony Davis", "24"]),
            ("What was the largest lead?", ["28"])], "sql, play-by-play"),
    ("c3", [("Who leads the league in rebounds?", ["Nikola Jokić"]),
            ("How old is he?", ["Nikola Jokić", "31"]),
            ("What about the second one?", ["Karl-Anthony Towns", "30"])], "sql"),
    ("c4", [("Which team has the best record this season?", ["Oklahoma City Thunder", "64"]),
            ("How did they do at home?", ["34-8"]),
            ("What did I ask before?", ["Which team has the best record this season?"])], "sql"),
    ("c5", [("Who won the 2024 Finals?", ["Boston Celtics"]),
            ("Who scored the most points in the Finals?", ["Luka Dončić", "146"]),
            ("And in the conference finals?", ["Luka Dončić", "162"])], "sql"),
    ("c6", [("Who won the 2026 Finals?", ["New York Knicks"]),
            ("Who scored the most points in the Finals?", ["Jalen Brunson", "163"]),
            ("And in the conference finals?", ["Victor Wembanyama", "191"])], "sql"),
    # a conversation from the Scout page (2026-12-01), as typed: "those points", "the heat" in lower case, "the hornets"
    ("c7", [("Most points by a team in one quarter", ["53 points"]),
            ("who scored those points for the heat?", ["Norman Powell", "Together 53 points"]),
            ("and the hornets?", ["Tre Mann", "Together 33 points"]),
            ("who scored the most points in that game?", ["Kon Knueppel", "30"])], "sql (team_period_scores: Heat 53, Hornets 33 in the first quarter; box score)"),
    ("c8", [("Who scored the most points in a game this season?", ["Bam Adebayo", "83"]),
            ("who else scored for his team in that game?", ["Miami Heat", "Simone Fontecchio 18"]),
            ("how many rebounds did he have in that game?", ["9 rebounds"])], "sql"),
    # 2026-12-16, from a real conversation: follow-ups after seasons side by side, and conditions kept across seasons
    ("c9", [("Was Devin Booker better this season or last season?", ["25.6 → 26.1 points", "75 and 64 games"]),
            ("And at home?", ["Devin Booker at home", "24.3 → 25.8 points", "38 and 30 games"]),
            ("How has Devin Booker's scoring changed over the years at home?", ["25.1 in 2023-24", "24.3 in 2024-25", "25.8 in 2025-26", "+0.7"]),
            ("And in the playoffs?", ["at home in the playoffs", "36.0 in 2023-24", "20.0 in 2025-26", "no games in 2024-25"])],
     "sql (player_box_scores by season, home games; postseason_player_box_scores joined to home team rows: 2 games 36.0 in 2023-24, 2 games 20.0 in 2025-26)"),
    # The user's chat of 2026-12-16: "next season" was declined, and "why is Murray ..." was read as replacing Murray.
    ("c10", [("Who is the ideal player to replace Devin Booker next season?", ["take over Devin Booker's role on the Phoenix Suns", "Jamal Murray", "Projected points per game in 2026-27"]),
             ("why is Murray the ideal replacement?", ["Jamal Murray ranks 1st of", "Devin Booker's role", "Where they are alike"]),
             ("why not Jaylen Brown?", ["Jaylen Brown ranks", "Ranked first is Jamal Murray"])],
     "recommend_service.replacement / replacement_case (the same ranking: plays like him 45%, level 35%), projection_service next view"),
]
