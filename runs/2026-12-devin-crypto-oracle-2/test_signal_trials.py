import unittest

import numpy as np

from signal_trials import clipped_level, magnitude_classes, session_features


class SignalTrialTests(unittest.TestCase):
    def test_session_features_follow_first_and_last_marks(self):
        bars = np.array([[[100., 110., 20., 15.], [110., 120., 10., 0.]]])
        full, first = session_features(bars)[0], session_features(bars[:, :1])[0]
        self.assertAlmostEqual(full[0], np.log(1.2))
        self.assertAlmostEqual(full[2], 0)
        self.assertAlmostEqual(first[2], .5)

    def test_level_prediction_precedes_the_new_return_and_clips_update(self):
        result = clipped_level([5., 0.], [1., 1.])
        np.testing.assert_allclose(result, [[0., 0.], [.09, 5.]])

    def test_magnitude_labels_preserve_direction(self):
        np.testing.assert_array_equal(magnitude_classes(np.array([-3., -1., 1., 3.])), [1, 0, 2, 3])
