import unittest

import numpy as np

from dev import Candle
from reframes_more import bands, jump_rows, rank_drift, reflected_candles, volatility_scaling


class ReframesTests(unittest.TestCase):
    def test_hysteresis_uses_position_inside_band(self):
        np.testing.assert_array_equal(bands([.51, .54, .48, .44, .51], .03),
                                      [False, True, True, False, False])

    def test_reflection_inverts_return_and_flow_keeps_range_and_volume(self):
        start = Candle(100, 110, 90, 100, 400, 240)
        second = Candle(104, 115, 101, 110, 500, 200)
        first, reflected = reflected_candles([start, second], [True])
        self.assertEqual(first, start)
        self.assertAlmostEqual(reflected.close / first.close, 100/110)
        self.assertAlmostEqual(reflected.high/reflected.low, 115/101)
        self.assertEqual(reflected.quote_volume, second.quote_volume)
        self.assertAlmostEqual(reflected.imbalance, -second.imbalance)

    def test_variance_scale_and_rank_features_only_see_past(self):
        y = np.full(23, 0.02)
        self.assertAlmostEqual(volatility_scaling(y)[0], .02)
        y[20] = 1
        self.assertAlmostEqual(volatility_scaling(y)[0], .02)
        panel = np.random.default_rng(7).normal(size=(6, 16))
        full = rank_drift(panel)
        panel[:, -1] = 100
        np.testing.assert_array_equal(rank_drift(panel), full)

    def test_single_large_price_move_has_positive_jump_share(self):
        sample = np.ones((24, 2))
        sample[4, 1] = 1.05
        self.assertAlmostEqual(jump_rows(sample)[0, -1], 1.0)
