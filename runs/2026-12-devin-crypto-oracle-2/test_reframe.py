import unittest

import numpy as np

from reframe import alignment_features, horizon_training


class ReframeTests(unittest.TestCase):
    def test_training_targets_end_before_validation(self):
        values = np.array([1, 2, 3, 4, 1000, 2000])
        np.testing.assert_array_equal(horizon_training(values, 4, 3), [6, 9])
        np.testing.assert_array_equal(horizon_training(values, 4, 1), [1, 2, 3, 4])

    def test_time_alignment_cannot_use_the_target_day(self):
        opened = np.arange(100, 172)
        volume = np.arange(100, 172)
        hourly = np.column_stack((opened, opened + 0.5, volume, volume * 0.5))
        for lag in (8, 16):
            rows = alignment_features(hourly, lag)
            np.testing.assert_allclose(rows[1], alignment_features(hourly[:48], lag)[1])
            self.assertAlmostEqual(rows[1, 3], np.log(147.5 / opened[48 - lag]))
