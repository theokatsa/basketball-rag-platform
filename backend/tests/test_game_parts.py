"""Parts of the game, judgements and team advice (2026-11-29, reader-4): the contract, the multi-season prompt,
the lower-case team names of the rule reader, and the guarantee that the single-season reader is unchanged."""

import unittest

from app.core.scope import SEASONS, use_scope
from app.services import game_parts, llm_reader
from app.services.query_planner import find_teams
from app.services.stat_query import PARTS, SEASON_FIELDS, StatQuery, json_schema

HELD = sorted(SEASONS)
TEAMS = [
    {"nba_team_id": 1, "full_name": "Los Angeles Lakers", "nickname": "Lakers", "city": "Los Angeles"},
    {"nba_team_id": 2, "full_name": "Los Angeles Clippers", "nickname": "Clippers", "city": "Los Angeles"},
    {"nba_team_id": 3, "full_name": "Miami Heat", "nickname": "Heat", "city": "Miami"},
    {"nba_team_id": 4, "full_name": "Golden State Warriors", "nickname": "Warriors", "city": "Golden State"},
]


def names(question: str) -> list[str]:
    return [t["full_name"] for t in find_teams(question, TEAMS)[0]]


class Contract(unittest.TestCase):
    def test_part_and_opinion_only_in_the_multi_season_schema(self):
        one, many = json_schema(None)["properties"], json_schema(HELD)["properties"]
        self.assertNotIn("part", one)
        self.assertNotIn("opinion", one["topic"]["enum"])
        self.assertEqual(many["part"]["enum"], PARTS)
        self.assertIn("opinion", many["topic"]["enum"])
        self.assertIn("part", SEASON_FIELDS)

    def test_whole_game_is_the_default(self):
        self.assertEqual(StatQuery().part, "game")
        self.assertEqual(StatQuery(part="q4").part, "q4")
        with self.assertRaises(ValueError):
            StatQuery(part="fifth_quarter")

    def test_every_part_has_words(self):
        for part in PARTS[1:]:
            self.assertTrue(game_parts.words(part).startswith("in "), part)


class Prompt(unittest.TestCase):
    def test_multi_season_prompt_no_longer_declines_quarters_and_judgements(self):
        with use_scope(HELD[-1]):
            prompt = llm_reader.system_prompt()
        self.assertNotIn("a player's points by quarter.", prompt)
        self.assertNotIn("- not_a_statistic: opinions,", prompt)
        self.assertIn('topic "opinion"', prompt)
        self.assertIn("part:", prompt)
        self.assertIn("who should the Lakers sign", prompt)
        # reader-7 (2026-12-01): single plays are in the play-by-play index, so they are topic "other", never "not recorded"
        self.assertNotIn("single plays inside a game", prompt)
        self.assertIn("buzzer-beaters, game-winners", prompt)
        self.assertEqual(llm_reader.MULTI_VERSION, "reader-8")

    def test_single_season_rules_keep_their_lines(self):
        self.assertIn("a player's points by quarter.", llm_reader.RULES)
        self.assertIn("- not_a_statistic: opinions,", llm_reader.RULES)
        for _, answer in llm_reader.EXAMPLES:
            self.assertNotIn('"part":', answer)

    def test_new_examples_validate(self):
        with use_scope(HELD[-1]):
            examples = dict(llm_reader._season_examples())
        self.assertEqual(StatQuery.model_validate_json(examples["best clutch scorer"]).part, "clutch")
        self.assertEqual(StatQuery.model_validate_json(examples["Who is better, Jayson Tatum or Jaylen Brown?"]).topic, "opinion")


class TeamNames(unittest.TestCase):
    def test_lower_case_nicknames_that_are_no_ordinary_word(self):
        self.assertEqual(names("who should the lakers sign"), ["Los Angeles Lakers"])
        self.assertEqual(names("lakers or clippers?"), ["Los Angeles Lakers", "Los Angeles Clippers"])

    def test_full_names_and_two_word_cities_in_lower_case(self):
        self.assertEqual(names("how good are the golden state warriors"), ["Golden State Warriors"])
        self.assertEqual(names("golden state's defense"), ["Golden State Warriors"])

    def test_ordinary_words_still_need_a_capital(self):
        self.assertEqual(names("who can stand the heat in the fourth"), [])
        self.assertEqual(names("the Heat in the fourth"), ["Miami Heat"])


class PlayersOrTeams(unittest.TestCase):
    """"Who scored the most in the fourth quarter?" says neither players nor teams: both are answered."""

    def test_which_questions_name_no_side(self):
        from app.services.fact_engine import names_no_side
        self.assertTrue(names_no_side("Who scored the most points in the fourth quarter this season?"))
        self.assertFalse(names_no_side("Which team scored the most points in the fourth quarter?"))
        self.assertFalse(names_no_side("Which player scored the most in the clutch?"))
        self.assertFalse(names_no_side("best fourth-quarter scorers"))

    def test_the_two_narrower_questions(self):
        from app.services.fact_engine import side_options
        self.assertEqual(side_options("Who scored the most points in the fourth quarter?"),
                         ["Which player scored the most points in the fourth quarter?", "Which team scored the most points in the fourth quarter?"])
        self.assertEqual(side_options("most points in the third quarter"), ["most points in the third quarter, players only?", "most points in the third quarter, teams only?"])

    def test_one_answer_and_table_for_both(self):
        from app.services.fact_engine import players_and_teams
        from app.services.question_reader import Fact
        players = Fact("Players by Points in the fourth quarter", "A 600 points.", "Qualified: 10 games.", "league", [1, 2], [],
                       {"columns": ["#", "Player", "Points"], "rows": [[1, "A", "600"], [2, "B", "590"]]}, ["Players", "Measure: Points", "Highest first, top 1"])
        teams = Fact("Teams in the fourth quarter", "T 30.0 points.", "", "league", [], [9], {"columns": ["Team", "Points"], "rows": [["T", "30.0"]]}, ["Teams", "Measure: Points"])
        both = players_and_teams(players, teams)
        self.assertEqual(both.answer, "Players: A 600 points. Teams: T 30.0 points.")
        self.assertEqual((both.player_ids, both.team_ids), ([1, 2], [9]))
        self.assertEqual(both.table["rows"], [["Player", 1, "A", "600"], ["Player", 2, "B", "590"], ["Team", 1, "T", "30.0"]])
        self.assertTrue(both.plan[0].startswith("Players or teams:"))  # rag_service offers the two narrower questions on this line
        self.assertIn("Measure: Points", both.plan)


class Replacement(unittest.TestCase):
    """"Who could the Lakers sign next to Luka Doncic to do what LeBron does, now that he is leaving?": who leaves, who stays."""

    def roles(self, text: str, *names: str):
        from app.core.scope import chat_seasons
        from app.services.fact_engine import replacement_roles
        from app.services.question_reader import Query
        if len(chat_seasons()[0]) < 2:
            self.skipTest("live site only")
        q = Query(text, players=[{"player_id": n, "full_name": name} for n, name in enumerate(names, 1)])
        found = replacement_roles(q)
        return found and (found[0]["full_name"], [p["full_name"] for p in found[1]])

    def test_the_question_as_asked(self):
        self.assertEqual(self.roles("who would be a good signing for the Lakers to play next to Luka Doncic and have the same influence as Lebron does because Lebron is leaving at the end of the season",
                                    "Luka Dončić", "LeBron James"), ("LeBron James", ["Luka Dončić"]))

    def test_other_wordings(self):
        self.assertEqual(self.roles("Who could the Celtics get to replace Jrue Holiday next to Jayson Tatum?", "Jrue Holiday", "Jayson Tatum"), ("Jrue Holiday", ["Jayson Tatum"]))
        self.assertEqual(self.roles("Which players could take over Jimmy Butler's role next to Bam Adebayo?", "Jimmy Butler", "Bam Adebayo"), ("Jimmy Butler", ["Bam Adebayo"]))
        self.assertEqual(self.roles("Bam Adebayo needs a partner now that Jimmy Butler is leaving, who?", "Bam Adebayo", "Jimmy Butler"), ("Jimmy Butler", ["Bam Adebayo"]))
        self.assertEqual(self.roles("who could replace LeBron James", "LeBron James"), ("LeBron James", []))

    def test_not_a_replacement(self):
        self.assertIsNone(self.roles("players similar to LeBron James", "LeBron James"))
        self.assertIsNone(self.roles("Did the Lakers lose more with LeBron James?", "LeBron James"))


if __name__ == "__main__":
    unittest.main()
