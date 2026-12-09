import unittest

import numpy as np

from fresh import normal_scores, path_areas, simulate_signs


class FreshTests(unittest.TestCase):
    def test_normal_scores_handle_ties_and_extrapolation(self):
        train = np.array([[1.], [1.], [3.], [5.]])
        quantiles = normal_scores(train, np.array([[0.], [1.], [1.], [3.], [9.]]))[:, 0]
        self.assertTrue(np.isfinite(quantiles).all())
        self.assertEqual(quantiles[1], quantiles[2])
        self.assertTrue(np.all(np.diff(quantiles[[0, 1, 3, 4]]) > 0))

    def test_ordered_area_reverses_with_order(self):
        path = np.array([[[1., 0.], [0., 1.]], [[0., 1.], [1., 0.]]])
        np.testing.assert_allclose(path_areas(path)[:, 0], [1, -1])

    def test_markov_draws_feed_back_the_simulated_state(self):
        np.testing.assert_array_equal(simulate_signs(False, [.8, .2], [.5]*4),
                                      [True, False, True, False])
