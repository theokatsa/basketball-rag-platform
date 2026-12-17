"""Which questions go to the matchup table, paint points, or "closest to a player" (coverage sweep, 2026-12-17), without
the database or a language model."""

import unittest

from app.services import matchup_facts, paint_facts, query_executor


class MatchupWanted(unittest.TestCase):
    CASES = {
        # who guarded whom
        "Who guards Jokic best?": (["Nikola Jokić"], True),
        "Which defender held Tatum to the lowest field goal percentage?": (["Jayson Tatum"], True),
        "Who did Booker score the most against when guarded?": (["Devin Booker"], True),
        "Which defenders did Curry face most?": (["Stephen Curry"], True),
        "Who does Tatum score best against?": (["Jayson Tatum"], True),
        "Who does Wembanyama guard most?": (["Victor Wembanyama"], True),
        "Jokic matchups against Embiid": (["Nikola Jokić", "Joel Embiid"], True),
        "How does Wembanyama score against Jokic?": (["Victor Wembanyama", "Nikola Jokić"], True),
        "Booker vs Edwards head to head": (["Devin Booker", "Anthony Edwards"], True),
        # season statistics, named after defending or comparing: not matchups (run 2 regression)
        "What is Devin Booker's opponent field goal percentage when he defends this season?": (["Devin Booker"], False),
        "Compare Devin Booker and Nikola Jokic in opponent field goal percentage when he defends": (["Devin Booker", "Nikola Jokić"], False),
        "Booker vs Edwards points per game": (["Devin Booker", "Anthony Edwards"], False),
        "Compare Booker and Jokic in points per game": (["Devin Booker", "Nikola Jokić"], False),
        "Edwards against the Thunder this season": (["Anthony Edwards"], False),
        "Who are Cunningham's teammates?": (["Cade Cunningham"], False),
        "Best five-man lineup for the Knicks": ([], False),
    }

    def test_cases(self):
        for question, (players, want) in self.CASES.items():
            with self.subTest(question=question):
                self.assertEqual(matchup_facts.wanted(question, players), want)


class PaintWanted(unittest.TestCase):
    def test_cases(self):
        self.assertTrue(paint_facts.wanted("Which team allows the fewest points in the paint?", []))
        self.assertTrue(paint_facts.wanted("Best paint defense in the league", []))
        self.assertFalse(paint_facts.wanted("Booker's points in the paint", ["Devin Booker"]))
        self.assertFalse(paint_facts.wanted("Which team allows the fewest points?", []))


class Nearest(unittest.TestCase):
    def test_words(self):
        for q in ["who matches booker's FGA ?", "Who is closest to Jokic in rebounds?", "Who has the same usage rate as Booker?"]:
            with self.subTest(q=q):
                self.assertTrue(query_executor.NEAREST.search(q))
        self.assertFalse(query_executor.NEAREST.search("Who has the highest points per game this season?"))


if __name__ == "__main__":
    unittest.main()
