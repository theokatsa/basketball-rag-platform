"""A player's or team's seasons side by side (season_compare.py, 2026-12-15): which seasons and kinds of games a
question names, which questions it takes, and that a pinned evaluation never gets here."""

import unittest

from app.core.scope import SEASONS, pin_request, use_scope
from app.services import season_compare as sc
from app.services.rag_service import rules_first

HELD = sorted(SEASONS)
NOW, BEFORE = HELD[-1], HELD[-2]


def named(question: str) -> list[str]:
    with use_scope(NOW, "regular"):
        return [s.words() for s in sc.sides(question)]


class Sides(unittest.TestCase):
    def test_this_and_last_season(self):
        self.assertEqual(named("Was Jayson Tatum better this season or last season?"), [NOW, BEFORE])
        self.assertEqual(named("Were the Knicks better this season or last?"), [NOW, BEFORE])

    def test_explicit_seasons_keep_their_order(self):
        self.assertEqual(named("Shai Gilgeous-Alexander 2024-25 vs 2025-26"), ["2024-25", "2025-26"])
        self.assertEqual(named("Compare Jalen Brunson's 2023-24 and 2025-26 seasons"), ["2023-24", "2025-26"])

    def test_kind_after_each_season(self):
        self.assertEqual(named("Was Anthony Edwards better in the 2024-25 playoffs or the 2023-24 playoffs?"), ["2024-25 playoffs", "2023-24 playoffs"])
        self.assertEqual(named("Compare his 2024-25 playoffs with his 2023-24 season"), ["2024-25 playoffs", "2023-24"])

    def test_kind_said_once_holds_for_all(self):
        self.assertEqual(named("Was Edwards better in the playoffs this season or last season?"), [f"{NOW} playoffs", f"{BEFORE} playoffs"])

    def test_year_names_the_season_ending_in_it(self):
        self.assertEqual(named("Compare Brunson in the 2024 playoffs and the 2025 playoffs"), ["2023-24 playoffs", "2024-25 playoffs"])

    def test_regular_season_against_playoffs(self):
        self.assertEqual(named("Compare Brunson's regular season and playoffs in 2024-25"), ["2024-25", "2024-25 playoffs"])


class Taken(unittest.TestCase):
    def wanted(self, question: str) -> bool:
        with use_scope(NOW, "regular"):
            return sc.wanted(question)

    def test_comparisons_are_taken(self):
        for q in ("Was Jayson Tatum better this season or last season?", "How did Wembanyama's points change from 2023-24 to 2025-26?",
                  "Compare Luka Doncic this season vs last season"):
            self.assertTrue(self.wanted(q), q)

    def test_one_season_questions_are_left_alone(self):
        # season_span.py answers these (one statistic across seasons), or they name one season
        for q in ("Did Jokic's assists go up this season?", "Who improved the most in points from last season?", "Jalen Brunson points in each season",
                  "Who scored the most points in the 2024 playoffs?", "Compare Tatum and Brown this season", "How many points did Tatum score on March 14, 2025?"):
            self.assertFalse(self.wanted(q), q)

    def test_live_comparisons_go_to_the_rules_first(self):
        with use_scope(NOW, "regular"):
            self.assertTrue(rules_first("Was Jayson Tatum better this season or last season?"))

    def test_pinned_evaluation_never_compares(self):
        with pin_request("2024-25"):
            self.assertFalse(sc.wanted("Was Jayson Tatum better in 2024-25 or 2023-24?"))
            self.assertFalse(rules_first("Was Jayson Tatum better in 2024-25 or 2023-24?"))


if __name__ == "__main__":
    unittest.main()
