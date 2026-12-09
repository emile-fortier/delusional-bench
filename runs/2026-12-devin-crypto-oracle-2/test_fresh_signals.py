import unittest

import numpy as np

from fresh_signals import kernel_ranks, pooled_parents, recovery, signed_knots, window_sums


class FreshSignalTests(unittest.TestCase):
    def test_kernel_rank_is_causal(self):
        x = np.arange(8.)[:, None]
        ranks = kernel_ranks(x, x, window=4)
        np.testing.assert_allclose(ranks[:6], kernel_ranks(x[:6], x[:6], window=4))
        np.testing.assert_allclose(ranks[4:], 1)

    def test_knots_preserve_sign_even_for_one_sided_training(self):
        for sign in (-1, 1):
            knots = signed_knots(sign*np.arange(1., 6.))
            self.assertTrue(np.all(np.diff(knots) > 0))
            np.testing.assert_array_equal(np.searchsorted(knots, [-.01, 0., .01], side="left") >= 3,
                                          [False, False, True])

    def test_recovery_stops_at_first_midpoint_crossing(self):
        x = np.array([3., 0., 2., 3.])
        self.assertAlmostEqual(recovery(x, np.array([0., .2, .8, 1.]), True), .6)

    def test_weighted_parent_rates_favor_relevant_asset(self):
        state = np.zeros((2, 20), dtype=int)
        labels = np.repeat([[True], [False]], 20, axis=1)
        equal = pooled_parents(state, labels, np.ones(2))
        weighted = pooled_parents(state, labels, np.array([1.8, .2]))
        self.assertAlmostEqual(equal[0], .5)
        self.assertGreater(weighted[0], .8)

    def test_window_sum_excludes_future(self):
        np.testing.assert_array_equal(window_sums([1, 2, 3, 4], 2), [0, 3, 5, 7])
