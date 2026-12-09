import itertools
import unittest

import numpy as np
from sklearn.linear_model import Ridge

from decision_geometry import restricted_max, ridge_deletions, segment_mass, tilted_distribution
from market_structure import carried_funding, multiplier_bounds


class DecisionGeometryTests(unittest.TestCase):
    def test_latency_results_equal_exhaustive_schedules(self):
        c = np.array([[3., 4., 7.], [2., -3., 1.], [-3., 2., 0.]])
        values = restricted_max(c, 2)
        for i, value in enumerate(values):
            feasible = [c[np.arange(len(c)), schedule].sum()
                        for schedule in itertools.product(range(3), repeat=len(c))
                        if np.count_nonzero(np.diff(schedule)) <= i]
            self.assertEqual(value, max(feasible))

    def test_deletions_equal_direct_ridge_fits(self):
        rng = np.random.default_rng(161)
        x, y, q = rng.normal(size=(9, 3)), rng.normal(size=9), rng.normal(size=(4, 3))
        full, changed = ridge_deletions(x, y, q, 2.)
        np.testing.assert_allclose(full, Ridge(alpha=2.).fit(x, y).predict(q))
        for j in range(len(x)):
            keep = np.arange(len(x)) != j
            np.testing.assert_allclose(changed[:, j], Ridge(alpha=2.).fit(x[keep], y[keep]).predict(q))

    def test_independent_symmetric_segments_have_symmetric_mass(self):
        values = np.array([[-.001, .001], [.001, -.001]])
        mass, support = segment_mass(values)
        np.testing.assert_allclose(support, np.arange(-2, 3)*.001)
        np.testing.assert_allclose(mass, [.25, 0., .5, 0., .25])

    def test_matching_tilt_leaves_prior_unchanged(self):
        p, mismatch = tilted_distribution(np.array([-1., 1.]), np.log([.25, .75]), np.array([.5, 1.]))
        np.testing.assert_allclose(p, [.25, .75])
        self.assertAlmostEqual(mismatch, 0.)

    def test_lagged_funding_carry_does_not_pull_future_observations_backward(self):
        carry, age = carried_funding([.012, np.nan, .02, np.nan])
        np.testing.assert_allclose(carry, [.012, .012, .02, .02])
        np.testing.assert_array_equal(age, [0, 1, 0, 1])

    def test_inverse_multiplier_interval_from_vwap_bound(self):
        np.testing.assert_allclose(multiplier_bounds(25_000., 50_000., [5.], [.02]), [[100., 200.]])
