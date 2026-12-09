import itertools
import unittest

import numpy as np

from campaign import strategy
from participation import activity_surprise
from timing_reframes import (TimeRBF, activity_inputs, inverse_directions, mark_revision_certificate,
                             monthly_members, residual_probability)


class TimingReframesTests(unittest.TestCase):
    def test_liquidity_basket_uses_previous_months_only(self):
        months = [1, 1, 2, 2, 3, 3]
        volume = np.array([[2., 1.], [2., 1.], [1., 20.], [1., 20.], [50., 1.], [50., 1.]])
        np.testing.assert_array_equal(monthly_members(volume, months, window=2, number=1).ravel(),
                                      [0, 0, 1, 1])

    def test_small_mark_revision_certificate_matches_exhaustive_search(self):
        grid = np.array([[100., 100.], [110., 90.], [95., 130.]])
        calls = [0, 1, 0]
        final = 110.
        _, witness, choices, net = mark_revision_certificate(calls, grid, final, fee=0.)
        successes = []
        for ix in itertools.product(range(2), repeat=3):
            marks = grid[np.arange(3), ix]
            if (1+strategy(calls, marks, final))*marks[0]/final > 1:
                successes.append(sum(ix))
        self.assertEqual(len(witness), min(successes))
        self.assertGreater(net, 0.)
        self.assertTrue(np.all(choices[witness] == 1))

    def test_equal_to_zero_residual_is_not_positive(self):
        p = residual_probability(np.zeros(3), np.array([-1., 0., 1.]), np.zeros(1))
        np.testing.assert_array_equal(p, [1.5/4])

    def test_activity_features_and_trailing_shock_match_constant_tape(self):
        panel = np.tile([4., 1., 2.], (10, 288, 1))
        np.testing.assert_allclose(activity_inputs(panel), 0, atol=1e-12)
        np.testing.assert_allclose(activity_surprise(np.ones(10)), 0, atol=1e-12)

    def test_gp_kernel_time_decay_does_not_change_diagonal(self):
        rows = np.array([[0., 0.], [0., 180.]])
        np.testing.assert_allclose(TimeRBF(180)(rows), [[1., np.exp(-1)], [np.exp(-1), 1.]])

    def test_inverse_direction_identifies_ordered_between_slice_variation(self):
        y = np.repeat(np.arange(6.), 2)
        x = np.column_stack((y, np.tile([-2., 2.], 6)))
        _, direction = inverse_directions(x, y)
        self.assertGreater(abs(direction[0, 0]), .1)
        self.assertAlmostEqual(direction[1, 0], 0.)
