import unittest

import numpy as np

from joint_forecasts import continuation_distribution, convolve_emissions, reconcile, touch_bins, weighted_projection


class JointForecastTests(unittest.TestCase):
    def test_first_touch_is_assigned_to_its_hour_group(self):
        p = np.zeros((4, 24))
        p[0, [7, 16]] = [-2, 2]
        p[1, 8] = 2
        p[2, 16] = -2
        np.testing.assert_array_equal(touch_bins(p, np.ones(4)), [1, 4, 5, 0])

    def test_full_rank_projection_restores_query(self):
        x = np.array([[1., -1.], [1., 2.]])
        np.testing.assert_allclose(weighted_projection(x, x, np.eye(2)+.5, 2), x)

    def test_emission_mixture_keeps_mass_and_duplicate_jumps(self):
        moves = [np.tile([-1, 1, 1], (4, 1))]*2
        tape, start = convolve_emissions(0, [np.eye(4)]*2, moves)
        self.assertEqual(start, -2)
        np.testing.assert_allclose(tape, [1/9, 0, 4/9, 0, 4/9])

    def test_reconciliation_preserves_structural_zeros_and_hits_margins(self):
        classes = np.array([0, 1, 2, 3, 5, 7])
        noon, late = np.array([.63]), np.array([.22])
        p = reconcile(np.full((1, len(classes)), 1/len(classes)), classes, (noon, late))
        for bit, expected in ((2, noon), (1, late)):
            np.testing.assert_allclose(p[:, (classes & bit) != 0].sum(1), expected)
        np.testing.assert_allclose(p.sum(1), 1.)

    def test_continuation_splits_remaining_mass(self):
        p = continuation_distribution(np.array([[.2, .5, 0., 1.]]))
        np.testing.assert_allclose(p, [[.2, .4, 0., .4, 0.]])
