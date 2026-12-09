import unittest

import numpy as np

from nested_bank import NAMES, cyclic_paths, pick, ridge_sweep


class NestedBankTests(unittest.TestCase):
    def test_spectral_ridge_matches_direct_solve(self):
        rng = np.random.default_rng(17)
        x, y, z = rng.normal(size=(30, 4)), rng.normal(size=(30, 6)), rng.normal(size=(3, 4))
        xm, ym = x.mean(0), y.mean(0)
        a = x-xm
        expected = (z-xm) @ np.linalg.solve(a.T @ a + .3*len(x)*np.eye(4), a.T @ (y-ym))+ym
        np.testing.assert_allclose(ridge_sweep(x, z, y, [.3])[0], expected)

    def test_selector_prefers_best_worst_fold_then_total(self):
        hits = np.array([[10, 12, 12], [40, 13, 13], [40, 13, 14]])[:, :, None]
        np.testing.assert_array_equal(pick(hits), [2])
        self.assertEqual(len(set(NAMES)), 4096)

    def test_shift_aligns_labels_and_execution_returns(self):
        np.testing.assert_array_equal(cyclic_paths([1, 2, 3], [0, 1]), [[1, 3], [2, 1], [3, 2]])
