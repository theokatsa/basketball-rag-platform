import unittest

from app.services.grounding import check

SOURCE = ["Nikola Jokić played 70 games in 2024-25. Averages: 29.6 points, 12.7 rebounds. 57.6% from the field. 1,464 shots."]


class Grounding(unittest.TestCase):
    def test_supported(self):
        result = check("Jokić averaged 29.6 points [1].", "How is Jokic?", SOURCE)
        self.assertTrue(result["grounded"])
        self.assertEqual(result["cited"], [1])

    def test_rounding_is_allowed_but_changing_is_not(self):
        self.assertTrue(check("About 30 points [1].", "?", SOURCE)["grounded"])
        self.assertEqual(check("He averaged 29.8 points [1].", "?", SOURCE)["unsupported_numbers"], ["29.8"])

    def test_adding_precision_is_not_support(self):
        self.assertEqual(check("70.4 games [1]", "?", SOURCE)["unsupported_numbers"], ["70.4"])

    def test_numbers_from_the_question_and_lists_and_seasons(self):
        self.assertTrue(check("1. Jokić has more than 10 rebounds in 2024-25 [1]\n2. Nobody else.", "more than 10 rebounds?", SOURCE)["grounded"])

    def test_thousands(self):
        self.assertTrue(check("1464 shots [1]", "?", SOURCE)["grounded"])

    def test_invalid_citation(self):
        result = check("29.6 points [1, 4]", "?", SOURCE)
        self.assertEqual(result["invalid_citations"], [4])
        self.assertFalse(result["grounded"])


LIST = ["Shai Gilgeous-Alexander with 32.7 points per game, the highest. Next: Giannis Antetokounmpo 30.4, Nikola Jokić 29.6, Anthony Edwards 27.6."]
NAMES = ("Shai Gilgeous-Alexander", "Giannis Antetokounmpo", "Nikola Jokić", "Anthony Edwards", "Oklahoma City Thunder")


class Attribution(unittest.TestCase):
    def test_a_real_number_given_to_the_wrong_player(self):
        result = check("Jokic averaged 30.4 points [1].", "?", LIST, NAMES)
        self.assertEqual(result["unsupported_numbers"], [])  # the number exists, so the old check passed it
        self.assertEqual(result["misattributed"], ["30.4 (Nikola Jokić)"])
        self.assertFalse(result["grounded"])

    def test_the_right_owner_passes(self):
        self.assertTrue(check("Giannis Antetokounmpo is second with 30.4 [1], ahead of Jokić's 29.6.", "?", LIST, NAMES)["grounded"])

    def test_numbers_without_a_name_and_list_numbers_are_not_judged(self):
        self.assertTrue(check("1. Shai Gilgeous-Alexander 32.7\n2. Giannis Antetokounmpo 30.4 [1]", "?", LIST, NAMES)["grounded"])
        self.assertTrue(check("The leader scored 32.7 points a game [1].", "?", LIST, NAMES)["grounded"])

    def test_the_team_he_plays_for_does_not_take_his_numbers(self):
        docs = ["Nikola Jokić is a center who played 65 games for the Denver Nuggets in 2025-26. Advanced: net rating +10.8.",
                "Joel Embiid is a center who played 38 games with the Philadelphia 76ers in 2025-26. Advanced: net rating +5.8."]
        names = ("Nikola Jokić", "Joel Embiid", "Denver Nuggets", "Philadelphia 76ers")
        self.assertTrue(check("Jokić had a net rating of +10.8 versus Embiid’s +5.8 [1, 2].", "?", docs, names)["grounded"])
        self.assertEqual(check("Jokić had a net rating of +5.8 [2].", "?", docs, names)["misattributed"], ["5.8 (Nikola Jokić)"])

    def test_a_surname_inside_another_full_name(self):
        # "Anthony" of "Anthony Edwards" is not Cole Anthony (found 2026-12-16)
        docs = ["Anthony Edwards (MIN; overall score 98). Cole Anthony (MIL; overall score 95)."]
        names = ("Anthony Edwards", "Cole Anthony")
        self.assertTrue(check("Anthony Edwards has an overall score of 98 [1].", "?", docs, names)["grounded"])
        self.assertEqual(check("Anthony Edwards has an overall score of 95 [1].", "?", docs, names)["misattributed"], ["95 (Anthony Edwards)"])

    def test_respectively_pairs_names_and_numbers_in_order(self):
        docs = ["Jaylen Brown (BOS; overall score 95). Anthony Edwards (MIN; overall score 98)."]
        names = ("Jaylen Brown", "Anthony Edwards")
        self.assertTrue(check("Jaylen Brown and Anthony Edwards have overall scores of 95 and 98, respectively [1].", "?", docs, names)["grounded"])
        self.assertFalse(check("Jaylen Brown and Anthony Edwards have overall scores of 98 and 95, respectively [1].", "?", docs, names)["grounded"])

    def test_per_36_and_numbers_of_a_pair(self):
        docs = ["Jalen Brunson (NYK; plays like him 0.74; alike in assists per 36)."]
        names = ("Jalen Brunson", "Jamal Murray")
        answer = "Jalen Brunson could take over Jamal Murray's role [1]. The two players have a similarity of 0.74, alike in assists per 36 [1]."
        result = check(answer, "?", docs, names)
        self.assertEqual((result["misattributed"], result["unsupported_numbers"]), ([], []))

    def test_without_names_nothing_changes(self):
        self.assertTrue(check("Jokic averaged 30.4 points [1].", "?", LIST)["grounded"])


if __name__ == "__main__":
    unittest.main()
