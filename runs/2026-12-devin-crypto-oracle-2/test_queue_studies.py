import unittest

import numpy as np

from campaign import FEE
from queue_studies import asymmetric_scale, covariance_weights, stressed_wealth


class QueueStudyTests(unittest.TestCase):
    def test_slippage_charges_entry_and_exit_not_each_long_day(self):
        self.assertAlmostEqual(stressed_wealth([True, True], np.zeros(2), .005),
                               ((1-FEE)*(1-.005))**2-1)

    def test_volatility_uses_only_strictly_earlier_returns(self):
        up = asymmetric_scale([.1, .2])
        down = asymmetric_scale([-.1, .2])
        self.assertEqual(up[0], down[0])
        self.assertGreater(down[1], up[1])
        np.testing.assert_array_equal(up, asymmetric_scale([.1, -.2]))

    def test_covariance_rotation_keeps_simplex_and_prefers_good_expert(self):
        y = np.array([False, False, True, True])
        w = covariance_weights(np.column_stack((y, 1-y, np.full(4, .5))), y)
        self.assertAlmostEqual(w.sum(), 1.)
        self.assertTrue((w >= 0).all())
        self.assertGreater(w[0], .9)
