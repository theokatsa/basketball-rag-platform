"""Questions across seasons (2026-11-28): the contract, the season words of the rule reader, and the
guarantee that a pinned evaluation still sees the single-season reader of before."""

import unittest

from app.core.scope import SEASONS, use_scope
from app.services import llm_reader
from app.services.history_service import _together
from app.services.query_executor import QueryError
from app.services.rag_service import _ACROSS_WORDS, _ROSTER_WORDS, _named_season
from app.services.season_span import seasons_of
from app.services.stat_query import SEASON_FIELDS, StatQuery, json_schema

HELD = sorted(SEASONS)


class Contract(unittest.TestCase):
    def test_single_season_schema_has_no_season_fields(self):
        properties = json_schema(None)["properties"]
        self.assertFalse(SEASON_FIELDS & set(properties))
        self.assertNotIn("roster", properties["topic"]["enum"])

    def test_multi_season_schema(self):
        schema = json_schema(HELD)
        properties = schema["properties"]
        self.assertTrue(SEASON_FIELDS <= set(properties))
        self.assertEqual(set(schema["required"]), set(properties))  # structured output: every field required
        self.assertIn({"type": "null"}, properties["season"]["anyOf"])  # no season named: null, the current season
        self.assertIn("roster", properties["topic"]["enum"])

    def test_single_season_examples_never_show_season_fields(self):
        for _, answer in llm_reader.EXAMPLES:
            for field in SEASON_FIELDS:
                self.assertNotIn(f'"{field}":', answer)

    def test_examples_with_seasons_validate(self):
        with use_scope(HELD[-1]):
            for _, answer in llm_reader._season_examples():
                StatQuery.model_validate_json(answer)
            for _, answer in llm_reader.EXAMPLES:
                self.assertIsNone(StatQuery.model_validate_json(llm_reader._with_seasons(answer)).season)


class Seasons(unittest.TestCase):
    def query(self, **fields):
        return StatQuery.model_validate({"measure": {"stat": "points"}, **fields})

    def test_no_seasons_named_means_every_season_up_to_now(self):
        with use_scope(HELD[-1]):
            self.assertEqual(seasons_of(self.query(span="each")), HELD)
        with use_scope(HELD[1]):
            self.assertEqual(seasons_of(self.query(span="all")), HELD[:2])

    def test_change_defaults_to_last_season_and_this_one(self):
        with use_scope(HELD[-1]):
            self.assertEqual(seasons_of(self.query(span="change")), HELD[-2:])

    def test_unknown_season_is_declined(self):
        with use_scope(HELD[-1]), self.assertRaises(QueryError):
            seasons_of(self.query(span="each", seasons=["2018-19"]))

    def test_roster_with_one_season(self):
        with use_scope(HELD[-1]):
            self.assertEqual(seasons_of(StatQuery(topic="roster", roster="teammates", season=HELD[0])), [HELD[0]])


class Words(unittest.TestCase):
    def test_named_seasons(self):
        with use_scope(HELD[-1]):
            self.assertEqual(_named_season("points in 2023-24", HELD), "2023-24")
            self.assertEqual(_named_season("assists last season", HELD), HELD[-2])
            self.assertEqual(_named_season("the 2024 playoffs", HELD), "2023-24")
            self.assertIsNone(_named_season("most points this season", HELD))

    def test_questions_across_seasons(self):
        for question in ("points in each season", "did he improve", "over the last three seasons", "most points since 2023", "season by season"):
            self.assertTrue(_ACROSS_WORDS.search(question), question)
        for question in ("most points this season", "all season long", "who scored the most last season"):
            self.assertFalse(_ACROSS_WORDS.search(question), question)

    def test_roster_questions(self):
        for question in ("were Luka and Kyrie teammates", "did they play together", "which teams has he played for", "who was traded"):
            self.assertTrue(_ROSTER_WORDS.search(question), question)
        self.assertFalse(_ROSTER_WORDS.search("who scored the most points for the Lakers"))


class History(unittest.TestCase):
    def test_games_together_are_grouped_by_season_kind_and_team(self):
        games = [{"season": "2023-24", "kind": "regular", "team": 1, "players": [5, 6]}] * 3 + [{"season": "2023-24", "kind": "playoffs", "team": 1, "players": [5, 6]}]
        grouped = _together(games)
        self.assertEqual([(g["kind"], g["games"]) for g in grouped], [("regular", 3), ("playoffs", 1)])


if __name__ == "__main__":
    unittest.main()
