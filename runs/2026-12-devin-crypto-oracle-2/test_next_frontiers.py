import unittest

import numpy as np
from scipy.optimize import check_grad

from next_frontiers import conditional_ranks, half_reversals, monotone_loss, monotone_values, spectral_target


class FrontierTests(unittest.TestCase):
    def test_conditional_rank_excludes_future_and_other_variance_bins(self):
        variance = np.arange(12., dtype=float)[:, None]
        returns = variance.copy()
        returns[10] = 8.5
        full = conditional_ranks(returns, variance, window=10)
        np.testing.assert_allclose(full[:11], conditional_ranks(returns[:11], variance[:11], window=10))
        self.assertAlmostEqual(full[10, 0], .5)

    def test_monotone_surfaces_and_objective_gradient(self):
        rng = np.random.default_rng(47)
        z = rng.normal(size=(10, 3))
        params = rng.normal(size=(3, 3))
        y = rng.normal(size=len(z))
        self.assertTrue(np.all(np.diff(monotone_values(z, params)[0], axis=1) >= 0))
        self.assertLess(check_grad(lambda p: monotone_loss(p, z, y)[0],
                                   lambda p: monotone_loss(p, z, y)[1], params.ravel()), 1e-4)

    def test_flat_path_has_no_reversal(self):
        base, durations = half_reversals(np.ones((24, 4)))
        np.testing.assert_allclose(base, 0.)
        np.testing.assert_allclose(durations, 0.)

    def test_spectral_proxy_is_odd_and_bounded(self):
        x = np.linspace(0, 10, 100)
        mapped = spectral_target(x)
        np.testing.assert_allclose(mapped, -spectral_target(-x))
        self.assertTrue(np.all((mapped >= 0) & (mapped <= 1)))
