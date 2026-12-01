"""Days and stretches of a season read from a question (when.py)."""

import unittest
from datetime import date

import pandas as pd

from app.services import when

# A made-up 2024-25 schedule: a game every day, with an All-Star break from 14 to 18 February.
SCHEDULE = pd.Series(pd.date_range("2024-10-22", "2025-04-13"))
SCHEDULE = SCHEDULE[~SCHEDULE.between("2025-02-14", "2025-02-18")]


def read(text: str) -> when.When:
    return when.read(text, "2024-25", SCHEDULE)


class Days(unittest.TestCase):
    def test_full_dates_in_every_spelling(self):
        for text in ("on March 14, 2025", "on 14 March 2025", "on 2025-03-14", "on 14/3/2025", "on 3/14/2025"):
            self.assertEqual(read(text).days, [pd.Timestamp("2025-03-14")], text)

    def test_a_day_without_a_year_belongs_to_the_season(self):
        self.assertEqual(read("on December 25").days, [pd.Timestamp("2024-12-25")])
        self.assertEqual(read("on March 1").days, [pd.Timestamp("2025-03-01")])
        self.assertEqual(when.read("on Christmas", "2023-24", None).days, [pd.Timestamp("2023-12-25")])

    def test_holidays_and_months(self):
        self.assertEqual(read("Christmas Day 2024").days, [pd.Timestamp("2024-12-25")])
        self.assertEqual(read("in December 2024").months, {12})

    def test_numbers_that_are_not_days(self):
        self.assertFalse(read("30-point games in March").days)  # "March 30-point" is not 30 March
        self.assertEqual(read("30-point games in March").months, {3})
        self.assertFalse(read("who may score 30"))

    def test_named_days_name_their_season(self):
        self.assertEqual(when.named_days("the Knicks Celtics game on October 22, 2024"), [(date(2024, 10, 22), date(2024, 10, 22))])
        self.assertEqual(when.named_days("in December 2024"), [(date(2024, 12, 1), date(2024, 12, 31))])
        self.assertEqual(when.named_days("on March 14"), [])
        self.assertEqual(when.season_of(date(2025, 6, 22)), "2024-25")
        self.assertEqual(when.season_of(date(2024, 10, 22)), "2024-25")


class Stretches(unittest.TestCase):
    def test_between_two_days(self):
        w = read("points per game between January 1 and February 15, 2025")
        self.assertEqual((w.start, w.end), (pd.Timestamp("2025-01-01"), pd.Timestamp("2025-02-15")))

    def test_months_across_new_year(self):
        w = read("record from November to January")
        self.assertEqual((w.start, w.end), (pd.Timestamp("2024-11-01"), pd.Timestamp("2025-01-31")))

    def test_since_after_before_through(self):
        self.assertEqual(read("since March 1").start, pd.Timestamp("2025-03-01"))
        self.assertEqual(read("after January").start, pd.Timestamp("2025-02-01"))
        self.assertEqual(read("before March 1").end, pd.Timestamp("2025-02-28"))
        self.assertEqual(read("through February").end, pd.Timestamp("2025-02-28"))

    def test_the_all_star_break_comes_from_the_schedule(self):
        self.assertEqual(read("since the All-Star break").start, pd.Timestamp("2025-02-19"))
        self.assertEqual(read("before the All-Star break").end, pd.Timestamp("2025-02-13"))
        self.assertEqual(read("in the first half of the 2024-25 season").end, pd.Timestamp("2025-02-13"))

    def test_opening_night_and_the_last_week(self):
        self.assertEqual(read("on opening night").days, [pd.Timestamp("2024-10-22")])
        w = read("in the last week of the season")
        self.assertEqual((w.start, w.end), (pd.Timestamp("2025-04-07"), pd.Timestamp("2025-04-13")))

    def test_trade_deadline(self):
        self.assertEqual(read("after the trade deadline").start, pd.Timestamp("2025-02-07"))


class RestAndRounds(unittest.TestCase):
    def test_rest(self):
        self.assertEqual(read("on the second night of back-to-backs").rest, 0)
        self.assertEqual(read("with two days of rest").rest, 2)

    def test_playoff_rounds(self):
        self.assertEqual(read("in the Finals").round, 4)
        self.assertEqual(read("in the Western Conference finals").round, 3)
        self.assertEqual(read("in the conference semifinals").round, 2)
        self.assertEqual(read("in the first round").round, 1)
        self.assertEqual(when.round_of("0042400401"), 4)
        self.assertIsNone(when.round_of("0022400401"))

    def test_spans_are_reported_for_blanking(self):
        w = read("Who scored the most between January 1 and February 15, 2025?")
        self.assertTrue(w.spans)


if __name__ == "__main__":
    unittest.main()
