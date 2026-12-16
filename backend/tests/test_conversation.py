"""The chat's memory (conversation.py): follow-ups read against the memos of earlier turns, on the made-up league of
test_facts.py (Boston Celtics with Jayson Tatum, Denver Nuggets with Nikola Jokić)."""

import unittest
from unittest.mock import patch

from app.core.scope import CURRENT_SEASON
from app.services import conversation, league_data as data
from tests.test_facts import BOX, PEOPLE, TEAM_GAMES, TEAMS


def memo(**more) -> dict:
    base = {"question": "", "understood": "", "answer": "", "provider": "calculated", "season": CURRENT_SEASON, "kind": "regular", "players": [], "teams": [],
            "named_players": [], "named_teams": [], "rows": [], "game": None, "where": [], "stat": "", "counted": ""}
    return base | more


class Memory(unittest.TestCase):
    def setUp(self):
        for name, frame in (("team_list", TEAMS), ("people", PEOPLE), ("team_games", TEAM_GAMES), ("box_scores", BOX)):
            patcher = patch.object(data, name, lambda db, f=frame: f)
            patcher.start()
            self.addCleanup(patcher.stop)
        patcher = patch.object(data, "season_name", lambda db: "2024-25")
        patcher.start()
        self.addCleanup(patcher.stop)

    def resolve(self, question: str, *memos: dict) -> str:
        return conversation.resolve(None, question, list(memos))[0]

    def test_and_at_home_keeps_the_question_before(self):
        # "and at" is one opener for LEAD; the games ("at home") must still be read (2026-12-16)
        last = memo(understood="Jayson Tatum points per game", named_players=["Jayson Tatum"], players=["Jayson Tatum"], stat="points")
        self.assertEqual(self.resolve("And at home?", last), "Jayson Tatum points per game at home?")
        self.assertEqual(self.resolve("and in wins?", last), "Jayson Tatum points per game in wins?")

    def test_follow_ups_keep_seasons_compared(self):
        last = memo(understood="Was Jayson Tatum better this season or last season?", named_players=["Jayson Tatum"], players=["Jayson Tatum"])
        self.assertEqual(self.resolve("And at home?", last), "Was Jayson Tatum better this season or last season at home?")
        self.assertEqual(self.resolve("And in the playoffs?", last), "Was Jayson Tatum better this season or last season in the playoffs?")
        self.assertEqual(self.resolve("What about 2023-24?", last), "Was Jayson Tatum better this season or last season or 2023-24?")

    def test_why_a_candidate_after_a_replacement_list(self):
        # "why is Murray the ideal replacement?" was read as "who could replace Murray" (2026-12-16)
        listed = memo(understood="Who could replace Jayson Tatum?", replacing="Jayson Tatum", rows=["Nikola Jokić"], players=["Jayson Tatum", "Nikola Jokić"])
        self.assertEqual(self.resolve("why is Jokic the ideal replacement?", listed), "Why is Nikola Jokić a good replacement for Jayson Tatum?")
        self.assertEqual(self.resolve("Why him?", listed), "Why is Nikola Jokić a good replacement for Jayson Tatum?")
        explained = memo(understood="Why is Nikola Jokić a good replacement for Jayson Tatum?", replacing="Jayson Tatum", candidate="Nikola Jokić")
        self.assertEqual(self.resolve("and why him?", explained), "Why is Nikola Jokić a good replacement for Jayson Tatum?")
        # a "why" about something else is left alone
        self.assertNotIn("replacement", self.resolve("Why did the Denver Nuggets lose so many games at home?", listed))

    def test_nothing_remembered_nothing_changed(self):
        self.assertEqual(conversation.resolve(None, "How old is he?", []), ("How old is he?", []))

    def test_he_is_the_leader_of_the_last_answer(self):
        last = memo(understood="Who scored the most points?", players=["Nikola Jokić", "Jayson Tatum"], rows=["Nikola Jokić", "Jayson Tatum"], stat="points")
        self.assertEqual(self.resolve("How old is he?", last), "How old is Nikola Jokić?")

    def test_he_is_the_player_the_last_question_named(self):
        last = memo(understood="How many points did Jayson Tatum score?", named_players=["Jayson Tatum"], players=["Jayson Tatum"])
        self.assertEqual(self.resolve("What were his assists?", last), "What were Jayson Tatum's assists?")

    def test_he_reaches_back_past_a_question_about_a_team(self):
        first = memo(understood="Tell me about Jayson Tatum's season", named_players=["Jayson Tatum"], players=["Jayson Tatum"])
        second = memo(understood="Who are the Celtics' top scorers?", named_teams=["Boston Celtics"], players=["Jayson Tatum", "Nikola Jokić"])
        self.assertEqual(self.resolve("How many blocks did he have?", first, second), "How many blocks did Jayson Tatum have?")

    def test_they_are_the_team(self):
        last = memo(understood="Boston Celtics record", named_teams=["Boston Celtics"], teams=["Boston Celtics"])
        self.assertEqual(self.resolve("How did they do at home?", last), "How did the Boston Celtics do at home?")

    def test_the_second_one_is_the_second_row_of_the_last_list(self):
        ranking = memo(understood="Who scored the most points?", players=["Nikola Jokić", "Jayson Tatum"], rows=["Nikola Jokić", "Jayson Tatum"])
        age = memo(understood="How old is Nikola Jokić?", named_players=["Nikola Jokić"], players=["Nikola Jokić"], rows=["Nikola Jokić"])
        self.assertEqual(self.resolve("What about the second one?", ranking, age), "How old is Jayson Tatum?")

    def test_that_game_is_written_out(self):
        game = {"id": "g3", "date": "2025-01-10", "teams": ["Boston Celtics", "Denver Nuggets"]}
        last = memo(understood="What was the score of the Celtics Nuggets game on January 10, 2025?", game=game, season="2024-25")
        self.assertEqual(self.resolve("Who scored the most points in that game?", last),
                         "Who scored the most points in the game between the Boston Celtics and the Denver Nuggets on 10 January 2025?")
        self.assertEqual(self.resolve("How many points did the Celtics score in that game?", last),
                         "How many points did the Boston Celtics score against the Denver Nuggets on 10 January 2025?")

    def test_the_game_of_a_ranking_is_its_first_row(self):
        from app.services.question_reader import Query
        result = {"table": {"columns": ["#", "Team", "Opponent", "Date", "Points"],
                            "rows": [[1, "Boston Celtics (first quarter)", "Denver Nuggets", "2025-01-10", 40], [2, "Denver Nuggets (third quarter)", "Boston Celtics", "2024-11-01", 38]]}}
        self.assertEqual(conversation._game(None, result, Query(""), TEAMS),
                         {"id": "g3", "date": "2025-01-10", "teams": ["Boston Celtics", "Denver Nuggets"], "part": "the first quarter"})

    def test_those_points_are_the_lead_teams_in_that_quarter(self):
        game = {"id": "g3", "date": "2025-01-10", "teams": ["Boston Celtics", "Denver Nuggets"], "part": "the first quarter"}
        last = memo(understood="The most points a team scored in a single quarter.", game=game, season="2024-25")
        self.assertEqual(self.resolve("who scored those points?", last),
                         "Which Boston Celtics players scored in the first quarter against the Denver Nuggets on 10 January 2025?")
        self.assertEqual(self.resolve("who scored those points for the nuggets?", last),
                         "Which Denver Nuggets players scored in the first quarter against the Boston Celtics on 10 January 2025?")
        # "that quarter" is a time, not a team's: both teams, in that quarter
        self.assertEqual(self.resolve("who had the most rebounds in that quarter?", last),
                         "who had the most rebounds in the first quarter in the game between the Boston Celtics and the Denver Nuggets on 10 January 2025?")
        self.assertEqual(self.resolve("who had the most rebounds for the nuggets in that quarter?", last),
                         "Who had the most rebounds for the Denver Nuggets in the first quarter against the Boston Celtics on 10 January 2025?")

    def test_and_the_other_team_swaps_the_sides(self):
        game = {"id": "g3", "date": "2025-01-10", "teams": ["Boston Celtics", "Denver Nuggets"], "part": "the first quarter"}
        last = memo(understood="Which Boston Celtics players scored in the first quarter against the Denver Nuggets on 10 January 2025?", game=game, season="2024-25")
        self.assertEqual(self.resolve("and the nuggets?", last),
                         "Which Denver Nuggets players scored in the first quarter against the Boston Celtics on 10 January 2025?")

    def test_a_play_without_a_game_is_about_the_last_game(self):
        game = {"id": "g3", "date": "2025-01-10", "teams": ["Boston Celtics", "Denver Nuggets"]}
        last = memo(understood="What happened in the Celtics Nuggets game on January 10, 2025?", game=game, season="2024-25")
        self.assertIn("between the Boston Celtics and the Denver Nuggets on 10 January 2025", self.resolve("Who took the last shot?", last))

    def test_the_same_question_in_other_games(self):
        last = memo(understood="Who scored the most points in 2024-25?", season="2024-25", stat="points")
        self.assertEqual(self.resolve("And in the playoffs?", last), "Who scored the most points in the 2024-25 playoffs?")
        playoffs = memo(understood="How many assists did Jayson Tatum have in the 2024-25 playoffs?", season="2024-25", kind="playoffs", named_players=["Jayson Tatum"])
        self.assertEqual(self.resolve("And in the regular season?", playoffs), "How many assists did Jayson Tatum have in the 2024-25 regular season?")

    def test_a_follow_up_stays_in_the_season_of_the_conversation(self):
        last = memo(understood="Who scored the most points in the 2025 playoffs?", season="2024-25", kind="playoffs", players=["Jayson Tatum"], rows=["Jayson Tatum"], stat="points")
        self.assertEqual(self.resolve("How many assists did he have?", last), "How many assists did Jayson Tatum have in the 2024-25 playoffs?")

    def test_what_was_counted_carries_over(self):
        last = memo(understood="Who hit the most game-winners in 2024-25?", season="2024-25", players=["Jayson Tatum"], rows=["Jayson Tatum"], counted="game-winners")
        self.assertEqual(self.resolve("How many did he hit in the playoffs?", last), "How many game-winners did Jayson Tatum hit in the playoffs in 2024-25?")

    def test_follow_up_resolves_the_player_without_hard_coding_the_intersection(self):
        last = memo(
            understood="How many 30-point games did LeBron James have in the 2025-26 season?",
            season="2025-26",
            named_players=["LeBron James"],
            players=["LeBron James"],
            counted="30-point games",
        )
        resolved = self.resolve("in how many of those games did he have a double-double?", last)
        self.assertIn("LeBron James", resolved)
        self.assertIn("double-double", resolved)
        self.assertNotIn("at least 30 points", resolved)

    def test_questions_about_the_conversation(self):
        memos = [memo(question="Who scored the most points?", understood="Who scored the most points?", answer="Nikola Jokić with 27.5 points per game."),
                 memo(question="How old is he?", understood="How old is Nikola Jokić?", answer="Nikola Jokić was 29.", players=["Nikola Jokić"])]
        self.assertIn("1. Who scored the most points?; 2. How old is he?", conversation.about_chat("What did I ask before?", memos))
        self.assertIn("29", conversation.about_chat("What did you say about Jokić?", memos))
        self.assertIn("Who scored the most points?", conversation.about_chat("What was my first question?", memos))
        self.assertIsNone(conversation.about_chat("Who scored the most points?", memos))
        self.assertIn("start of the conversation", conversation.about_chat("What did I ask before?", []))


if __name__ == "__main__":
    unittest.main()
