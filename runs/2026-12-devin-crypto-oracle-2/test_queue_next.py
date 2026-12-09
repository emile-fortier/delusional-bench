import unittest

import numpy as np

from queue_next import interpolated_sign, state_rates


class QueueNextTests(unittest.TestCase):
    def test_quantile_interpolation_rearranges_crossing_and_bounds_tails(self):
        quantiles = np.array([[2., -2., 0.], [-3., -2., -1.], [1., 2., 3.]])
        np.testing.assert_allclose(interpolated_sign(quantiles), [.5, .25, .75])

    def test_empty_child_state_falls_back_to_parent(self):
        rates = state_rates(np.array([0, 0]), np.array([1, 1]), np.array([0, 1]),
                            np.array([.5, .28]))
        self.assertGreater(rates[0], .5)
        self.assertAlmostEqual(rates[1], .28)
