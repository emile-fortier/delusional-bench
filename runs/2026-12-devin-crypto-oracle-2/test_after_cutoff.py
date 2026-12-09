import unittest

import numpy as np

from after_cutoff import run_states, simplex_weights


class AfterCutoffTests(unittest.TestCase):
    def test_state_caps_age_and_resets_on_reversal(self):
        np.testing.assert_array_equal(run_states([True, True, True, True, False, False, True]),
                                      [3, 4, 5, 5, 0, 1, 3])

    def test_simplex_favors_better_expert_and_sums_to_one(self):
        y = np.array([0., 1., 0., 1.])
        w = simplex_weights(np.column_stack((y, 1-y, np.full(4, .5))), y)
        self.assertAlmostEqual(w.sum(), 1.)
        self.assertTrue((w >= 0).all())
        self.assertGreater(w[0], .9)
