import unittest

import numpy as np

from paths import drift_states, hinge_features, path_signs


class PathTests(unittest.TestCase):
    def test_sign_path_uses_previous_state_and_previous_volatility(self):
        np.testing.assert_array_equal(path_signs(False, [False, False, True, True],
                                                [.8, .2, .2, .8], [.5]*4),
                                      [True, False, False, False])

    def test_filter_state_precedes_current_observation(self):
        a = drift_states([1., 0.])
        b = drift_states([-1., 0.])
        np.testing.assert_array_equal(a[0], b[0])
        self.assertTrue(np.all(a[1] > b[1]))

    def test_hinge_knots_are_training_quartiles(self):
        np.testing.assert_allclose(hinge_features(np.array([[0.], [4.]]), np.array([[2.]])),
                                   [[2., 1., 0., 0.]])
