import unittest

import numpy as np

from adaptive import adaptive_mix, fractional_history


class AdaptiveTests(unittest.TestCase):
    def test_expert_update_only_after_prediction(self):
        experts = np.tile([0.9, 0.1], (3, 1))
        calls = adaptive_mix(experts, [True, True, False])
        np.testing.assert_allclose(calls[:2], adaptive_mix(experts[:2], [True, False]))
        self.assertAlmostEqual(calls[0], 0.5)
        self.assertGreater(calls[2], calls[1])

    def test_fractional_filter_has_only_trailing_data(self):
        values = np.arange(120, dtype=float)
        result = fractional_history(values, 0.35)
        np.testing.assert_allclose(result[:90], fractional_history(values[:90], 0.35))
        np.testing.assert_allclose(fractional_history(values, 1), np.r_[0, np.diff(values)])
