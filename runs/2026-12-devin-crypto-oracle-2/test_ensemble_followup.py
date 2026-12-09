import unittest

import numpy as np

from ensemble_followup import band_positions, era_weights, online_probabilities


class EnsembleFollowupTests(unittest.TestCase):
    def test_online_prediction_does_not_use_current_outcome(self):
        inner = np.linspace(.1, .9, 30).reshape(-1, 1)
        outer = np.array([[.49], [.5], [.51]])
        labels = inner[:, 0] > .5
        a = online_probabilities(inner, labels, outer, [True, True, False])
        b = online_probabilities(inner, labels, outer, [False, True, False])
        self.assertEqual(a[0], b[0])
        self.assertGreater(a[1], b[1])

    def test_band_keeps_previous_position_and_weight_halves(self):
        np.testing.assert_array_equal(band_positions([.5, .47, .52, .55, .5], .54, .48, initial=True),
                                      [True, False, False, True, True])
        np.testing.assert_allclose(era_weights(5, 2)[[0, 2, 4]], [.25, .5, 1])
