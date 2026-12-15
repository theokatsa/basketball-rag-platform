"""The aspects the learned similarity model does not see (app/services/aspects.py), without the database."""

import math
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from app.services import aspects
from app.services.style_model import NAMES

Z = pd.DataFrame(0.0, index=[1, 2, 3, 4], columns=aspects.EXTRA_NAMES)
Z.loc[2, ["inches", "weight"]] = [0.2, 0.0]  # player 2: as big as 1
Z.loc[3, ["inches", "weight"]] = [2.0, 2.0]  # player 3: much bigger
Z.loc[4, :] = np.nan  # player 4: nothing measured
RAW = pd.DataFrame({"qualified": True, **{n: 1.0 for n in aspects.EXTRA_NAMES}}, index=[1, 2, 3, 4])
MODEL_Z = pd.Series({i: np.zeros(len(NAMES)) for i in (1, 2, 3, 4)}, dtype=object)
POOL = pd.DataFrame(index=[2, 3, 4])


class Aspects(unittest.TestCase):
    def test_every_aspect_is_in_the_catalogue_once(self):
        keys = [a["key"] for a in aspects.catalogue()]
        self.assertEqual(len(keys), len(set(keys)))
        self.assertEqual(sum(a["in_model"] for a in aspects.catalogue()), 7)
        self.assertEqual({a["key"] for a in aspects.catalogue() if not a["in_model"]}, set(aspects.EXTRA))
        self.assertEqual(sum(len(ix) for _, ix in aspects.MODEL.values()), len(NAMES))  # every model number in one area

    @patch.object(aspects, "zscores", lambda db: Z)
    def test_custom_search_ranks_by_the_chosen_aspect(self):
        found = aspects.custom_neighbours(None, 1, ["size"], MODEL_Z, POOL, 5)
        self.assertEqual([r["player_id"] for r in found], [2, 3])  # 4 was never measured, so it is left out
        self.assertAlmostEqual(found[0]["similarity"], math.exp(-(0.2**2 / 2) / 2))  # the closeness shown for the match

    @patch.object(aspects, "zscores", lambda db: Z)
    def test_unknown_or_empty_focus_falls_back_to_the_model_areas(self):
        found = aspects.custom_neighbours(None, 1, ["nonsense"], MODEL_Z, POOL, 5)
        self.assertEqual({r["similarity"] for r in found}, {1.0})  # identical model numbers

    @patch.object(aspects, "zscores", lambda db: Z)
    def test_a_player_measured_on_half_of_what_was_asked_counts(self):
        found = aspects.custom_neighbours(None, 1, ["size", "role"], MODEL_Z, POOL, 5)
        self.assertIn(4, [r["player_id"] for r in found])  # role measured, size not: still compared, on role

    @patch.object(aspects, "zscores", lambda db: Z)
    @patch.object(aspects, "raw", lambda db: RAW)
    def test_compare_gives_closeness_and_numbers(self):
        out = {a["key"]: a for a in aspects.compare(None, 1, 3)}
        self.assertEqual(set(out), set(aspects.EXTRA))
        self.assertAlmostEqual(out["size"]["closeness"], math.exp(-4 / 2))
        self.assertEqual(out["impact"]["closeness"], 1.0)
        self.assertIsNone({a["key"]: a for a in aspects.compare(None, 1, 4)}["size"]["closeness"])


if __name__ == "__main__":
    unittest.main()
