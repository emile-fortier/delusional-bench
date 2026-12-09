import itertools
import unittest

import numpy as np

from campaign import strategy
from identification import pair_differences, suffix_probs, wealth_bounds


class IdentificationTests(unittest.TestCase):
    def test_suffix_forecast_ignores_current_and_future_labels(self):
        signs = np.array([1, 0, 1, 0, 0, 1], dtype=bool)
        altered = signs.copy()
        altered[3:] ^= True
        np.testing.assert_array_equal(suffix_probs(signs)[:4], suffix_probs(altered)[:4])

    def test_relative_bounds_are_sharp_at_corners_with_shared_initial_mark(self):
        bounds = [[90, 110], [113, 123], [121, 125]]
        calls = np.array([True, False, True])
        close = 135
        corners = []
        for prices in itertools.product(*bounds):
            holding = close/prices[0]
            active = 1+strategy(calls, prices, close)
            corners.append([active-1, holding-1, active/holding-1])
        np.testing.assert_allclose(wealth_bounds(calls, bounds, close),
                                   np.stack((np.min(corners, 0), np.max(corners, 0)), axis=1))

    def test_pairing_drops_same_sign_and_incomplete_pairs(self):
        x = np.arange(7)[:, None]
        d, label = pair_differences(x, np.array([1, 1, 0, 1, 1, 0, 0], dtype=bool))
        np.testing.assert_array_equal(d, [[-1], [-1]])
        np.testing.assert_array_equal(label, [False, True])
