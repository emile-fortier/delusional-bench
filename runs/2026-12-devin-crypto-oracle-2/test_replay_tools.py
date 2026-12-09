import itertools
import unittest

import numpy as np

from campaign import strategy
from replay_tools import evidence_tape, fixed_point, latency_extremes


class ReplayToolsTests(unittest.TestCase):
    def test_fractional_resolution(self):
        np.testing.assert_array_equal(fixed_point(np.array([-.17, .16, .7]), 2), [-.25, .25, .75])

    def test_independent_ranges_equal_discrete_enumeration(self):
        grid = np.array([[90, 100], [111, 120], [80, 88]])
        calls, final = [False, True, False], 101
        common, independent = latency_extremes(calls, grid, final)

        def relative(prices):
            return (1+strategy(calls, prices, final))*prices[0]/final-1

        np.testing.assert_allclose(common, [relative(prices) for prices in grid.T])
        realized = [relative(prices) for prices in itertools.product(*grid)]
        np.testing.assert_allclose(independent, [min(realized), max(realized)])

    def test_fair_coin_expectation_is_one_for_adaptive_sign_bets(self):
        values = [evidence_tape([.8, .1 if a else .7], [a, b])[-1]
                  for a, b in itertools.product((False, True), repeat=2)]
        self.assertAlmostEqual(np.mean(values), 1.)
