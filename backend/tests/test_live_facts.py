"""Streaks and playoff series (live_facts.py) on made-up games."""

import unittest
from unittest.mock import patch

import pandas as pd

from app.services import league_data as data, live_facts


class Streaks(unittest.TestCase):
    def test_longest_run_and_the_run_at_the_end(self):
        days = pd.Series(pd.date_range("2025-01-01", periods=7))
        n, first, last, now = live_facts._runs(pd.Series([True, True, False, True, True, True, False]), days)
        self.assertEqual((n, first, last, now), (3, days[3], days[5], 0))
        self.assertEqual(live_facts._runs(pd.Series([False, True]), days[:2])[3], 1)


def playoff_games() -> pd.DataFrame:
    """A Finals that team 1 wins 4-1 (round 4) and a first-round series still going, 2-1 (round 1)."""
    rows = []
    for k, winner in enumerate([1, 1, 2, 1, 1], 1):
        for team, opp in ((1, 2), (2, 1)):
            rows.append({"game_id": f"004240040{k}", "team": team, "opp": opp, "won": team == winner, "game_date": pd.Timestamp(f"2025-06-0{k}"), "points": 100 + (team == winner), "a_points": 100 + (team != winner), "overtime": False})
    for k, winner in enumerate([3, 4, 3], 1):
        for team, opp in ((3, 4), (4, 3)):
            rows.append({"game_id": f"004240010{k}", "team": team, "opp": opp, "won": team == winner, "game_date": pd.Timestamp(f"2025-04-2{k}"), "points": 100, "a_points": 99, "overtime": False})
    return pd.DataFrame(rows)


class Series(unittest.TestCase):
    def test_series_from_the_game_ids(self):
        with patch.object(data, "team_games", lambda db: playoff_games()):
            held = live_facts.series(None)
        self.assertEqual([(s["round"], s["winner"], s["wins"]) for s in held], [(1, None, {3: 2, 4: 1}), (4, 1, {1: 4, 2: 1})])

    def test_words_for_a_series(self):
        names = {1: "One", 2: "Two"}
        self.assertEqual(live_facts._series_words({"teams": [1, 2], "wins": {1: 4, 2: 1}, "winner": 1}, names), "the One beat the Two 4-1")
        self.assertEqual(live_facts._series_words({"teams": [1, 2], "wins": {1: 1, 2: 2}, "winner": None}, names), "the Two led the One 2-1")


if __name__ == "__main__":
    unittest.main()
