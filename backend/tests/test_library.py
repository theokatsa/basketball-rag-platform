"""The Scout page's question library and test mode (2026-11-29): one request answered as the evaluation answers it,
the frozen fourth set never listed, and answers graded with the rules of evaluation/run_facts.py."""

import unittest

from app.core.scope import SEASONS, chat_seasons, pin_request, scope
from app.services import llm_reader, test_library
from app.services.test_library import _correct


class TestMode(unittest.TestCase):
    def test_pin_request_is_one_season_and_reader_1(self):
        self.assertGreater(len(chat_seasons()[0]), 1)
        with pin_request("2024-25"):
            self.assertEqual(chat_seasons(), (["2024-25"], False))
            self.assertEqual(scope().season, "2024-25")
            self.assertEqual(llm_reader.version(), "reader-1")
        self.assertEqual(chat_seasons()[0], list(SEASONS))  # the rest of the process is untouched
        self.assertEqual(llm_reader.version(), llm_reader.MULTI_VERSION)


class Library(unittest.TestCase):
    def test_lists_the_used_sets_without_keys_and_never_the_frozen_one(self):
        lib = test_library.library()
        self.assertEqual([s["key"] for s in lib["sets"]], ["retrieval", "facts", "external"])
        self.assertEqual([len(s["questions"]) for s in lib["sets"]], [49, 107, 246])
        for s in lib["sets"]:
            self.assertFalse(any("sql" in q for q in s["questions"]))
        from evaluation.web_questions import W  # noqa: F401 - the frozen set exists, and none of its questions is listed
        listed = {q["text"] for s in lib["sets"] for q in s["questions"]}
        self.assertFalse(listed & {q["text"] for q in W})


class Grading(unittest.TestCase):
    NAMES = ["Nikola Jokić", "Joel Embiid", "Boston Celtics"]

    def test_numbers(self):
        self.assertTrue(_correct("num", "He averaged 27.6 points [1].", ["27.6"], self.NAMES))
        self.assertTrue(_correct("num", "27.62 a game", ["27.6"], self.NAMES))  # decimals within 0.06
        self.assertFalse(_correct("num", "In 2024-25 he scored 54.", ["55"], self.NAMES))  # whole numbers exactly; seasons ignored

    def test_lead_is_the_first_named(self):
        self.assertTrue(_correct("lead", "Nikola Jokić, then Joel Embiid.", ["Nikola Jokić"], self.NAMES))
        self.assertFalse(_correct("lead", "Joel Embiid, then Nikola Jokić.", ["Nikola Jokić"], self.NAMES))
        self.assertTrue(_correct("lead", "Nikola Jokic leads.", ["Nikola Jokić"], self.NAMES))  # accents do not matter


if __name__ == "__main__":
    unittest.main()
