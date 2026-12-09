import unittest

import numpy as np

from structural import changepoint_rows, excitation, rolling_beta, trade_counts


class StructuralTests(unittest.TestCase):
    def test_marked_excitation_is_strictly_past(self):
        marks = np.array([[3., 0.], [0., 1.], [100., 200.]])
        values = excitation(marks)
        np.testing.assert_allclose(values[1], [3, 0, 3, 0])
        np.testing.assert_allclose(values[:2], excitation(marks[:2]))

    def test_truncated_trade_seconds_are_not_complete_observations(self):
        rows = [["0", "1000", "1", "0", "0", str(i), side]
                for i, side in [(1200, "true"), (2000, "false"), (3000, "true"), (4000, "true")]]
        counts, _ = trade_counts(rows)
        np.testing.assert_array_equal(counts, [[1, 0], [0, 1]])

    def test_factor_loading_does_not_use_current_outcome(self):
        market = np.linspace(-0.1, 0.1, 90)
        btc = 1.2 * market
        btc[61] = 300
        self.assertAlmostEqual(rolling_beta(btc, market)[61], 1.2)

    def test_latest_regime_never_uses_future(self):
        returns = np.r_[np.zeros(25), [0.25, -0.6]]
        features = changepoint_rows(returns)
        np.testing.assert_allclose(features[:26], changepoint_rows(returns[:26]))
        self.assertGreater(features[25, 0], features[24, 0])
