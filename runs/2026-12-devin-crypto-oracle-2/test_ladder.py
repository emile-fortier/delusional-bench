import unittest

import numpy as np
from scipy.stats import t

from ladder import mask_flow, split_t_cdf, volatility_era


class LadderTests(unittest.TestCase):
    def test_mask_hides_only_last_two_flow_pairs(self):
        values = np.arange(80).reshape(1, 80)
        known, hidden = mask_flow(values)
        np.testing.assert_array_equal(hidden, [[68, 69, 78, 79]])
        self.assertFalse(np.isin(hidden, known).any())

    def test_split_t_matches_symmetric_distribution_and_mass(self):
        points = np.array([-2., 0., 2.])
        np.testing.assert_allclose(split_t_cdf(points, 1, 1), t.cdf(points, 6))
        self.assertAlmostEqual(float(split_t_cdf(0, 1, 3)), .25)

    def test_volatility_trigger_requires_three_days(self):
        self.assertEqual(len(volatility_era(np.zeros(130))), 0)
        self.assertEqual(volatility_era(np.r_[np.zeros(90), np.ones(32)])[0], 121)
