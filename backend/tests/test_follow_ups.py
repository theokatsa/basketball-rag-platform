"""Follow-ups that point into the last answer (2026-11-30, reader-6): the field dates, the answer the reader is given,
the season a day belongs to, the questions offered about the game an answer named, and the single-season reader unchanged."""

import unittest

from app.core.scope import SEASONS, use_scope
from app.services import llm_reader
from app.services.chat_service import answer_before
from app.services.rag_service import _TEAM_QUARTER, _offered, follow_ups, pd_day, season_of_day
from app.services.stat_query import SEASON_FIELDS, StatQuery, json_schema

HELD = sorted(SEASONS)
QUARTER = {"provider": "calculated", "understood": "The most points a team scored in a single quarter.", "season": {"kind": "regular"},
           "answer": "Miami Heat (first quarter) 53 points at home against the Charlotte Hornets on 7 November 2025, the highest. [1]",
           "table": {"columns": ["#", "Team", "Opponent", "Date", "points"], "rows": [[1, "Miami Heat (first quarter)", "Charlotte Hornets", "2025-11-07", "53"]]}}


class Contract(unittest.TestCase):
    def test_dates_only_in_the_multi_season_schema(self):
        self.assertNotIn("dates", json_schema(None)["properties"])
        self.assertIn("dates", json_schema(HELD)["properties"])
        self.assertIn("dates", SEASON_FIELDS)

    def test_dates_are_days(self):
        self.assertEqual(StatQuery(dates=["2025-11-07"]).dates, ["2025-11-07"])
        with self.assertRaises(ValueError):
            StatQuery(dates=["7 November 2025"])

    def test_the_season_of_a_day(self):
        self.assertEqual(season_of_day("2025-11-07"), "2025-26")
        self.assertEqual(season_of_day("2026-04-12"), "2025-26")
        self.assertEqual(season_of_day("2024-06-17"), "2023-24")
        self.assertEqual(pd_day("2025-11-07"), "7 November 2025")


class AnswerBefore(unittest.TestCase):
    def test_text_without_marks_and_the_first_rows(self):
        said = answer_before(QUARTER)
        self.assertNotIn("[1]", said)
        self.assertIn("Miami Heat (first quarter) | Charlotte Hornets | 2025-11-07 | 53", said)

    def test_nothing_from_a_declined_answer(self):
        self.assertIsNone(answer_before({"provider": "declined", "answer": "Not in the database."}))

    def test_the_reader_sees_it_and_keys_it(self):
        with use_scope(HELD[-1]):
            plain = llm_reader._messages("who scored them?", None, None, ["q"])
            given = llm_reader._messages("who scored them?", None, None, ["q"], "the answer")
            self.assertEqual(plain[:-1], given[:-1])
            self.assertTrue(given[-1]["content"].endswith("(The answer to the last question: the answer)"))
            self.assertNotEqual(llm_reader._key("q", None, ["a"]), llm_reader._key("q", None, ["a"], "the answer"))
            self.assertEqual(llm_reader._key("q", None, ["a"]), llm_reader._key("q", None, ["a"], None))  # old cache keys still match


class Prompt(unittest.TestCase):
    def test_follow_up_preserves_the_prior_game_set_and_adds_conditions(self):
        with use_scope(HELD[-1]):
            prompt = llm_reader.system_prompt()
        self.assertIn("Carry forward every filter that defined it, then add the new conditions", prompt)
        question, answer = next((q, a) for q, a in llm_reader.EXAMPLES if "30-point games were also double-doubles" in q)
        self.assertIn("LeBron James", question)
        query = StatQuery.model_validate_json(answer)
        self.assertEqual(query.topic, "game_count")
        self.assertEqual(query.operation, "value")
        self.assertEqual(
            {(condition.stat, condition.basis, condition.op, condition.value) for condition in query.conditions},
            {("points", "in_game", ">=", 30), ("double_doubles", "in_game", ">=", 1)},
        )

    def test_multi_season_prompt_counts_one_game_by_quarter(self):
        with use_scope(HELD[-1]):
            prompt = llm_reader.system_prompt()
            examples = llm_reader._season_examples()
        self.assertNotIn("a player's numbers in one quarter of one game", prompt)
        self.assertIn("Follow-ups:", prompt)
        dated = [StatQuery.model_validate_json(a) for _, a in examples if '"dates":["' in a]
        self.assertEqual(len(dated), 2)
        self.assertTrue(all(q.entity == "player" and q.topic == "single_game" for q in dated))

    def test_single_season_reader_never_sees_dates(self):
        self.assertNotIn("Follow-ups:", llm_reader.RULES)
        for _, answer in llm_reader.EXAMPLES:
            self.assertNotIn('"dates"', answer)


class Suggestions(unittest.TestCase):
    def test_a_quarter_of_one_game(self):
        asks = follow_ups(None, QUARTER)
        self.assertEqual(asks[0], "Which Miami Heat players scored in the first quarter against the Charlotte Hornets on 7 November 2025?")
        self.assertIn("Which Charlotte Hornets players scored in the first quarter against the Miami Heat on 7 November 2025?", asks)

    def test_the_question_just_asked_is_not_offered_again(self):
        asked = QUARTER | {"understood": "Which Miami Heat players scored points in the first quarter against the Charlotte Hornets on 7 November 2025?"}
        self.assertNotIn("Which Miami Heat players scored in the first quarter against the Charlotte Hornets on 7 November 2025?", follow_ups(None, asked))

    def test_playoffs_say_so_and_tables_without_a_game_give_nothing(self):
        playoffs = QUARTER | {"season": {"kind": "playoffs"}}
        self.assertTrue(follow_ups(None, playoffs)[0].endswith("on 7 November 2025 in the playoffs?"))
        self.assertEqual(follow_ups(None, {"provider": "calculated", "table": {"columns": ["#", "Player", "Points"], "rows": [[1, "A", 30]]}}), [])



class WithoutTheModel(unittest.TestCase):
    """When the language model is not available (no credit), the word reader still answers these."""

    def test_every_offered_question_reads_back(self):
        for ask in follow_ups(None, QUARTER):
            if ask.startswith("Which"):
                q = _offered(ask)
                self.assertIsNotNone(q, ask)
                self.assertEqual((q.part, q.dates, q.entity), ("q1", ["2025-11-07"], "player"))

    def test_team_quarter_records_but_not_players(self):
        self.assertTrue(_TEAM_QUARTER.search("Most points by a team in one quarter"))
        self.assertTrue(_TEAM_QUARTER.search("fewest points in a quarter by a team"))
        self.assertFalse(_TEAM_QUARTER.search("who scored the most points in a quarter"))
        self.assertFalse(_TEAM_QUARTER.search("most points in the fourth quarter"))

if __name__ == "__main__":
    unittest.main()
