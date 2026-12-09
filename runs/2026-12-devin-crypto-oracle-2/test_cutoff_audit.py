import unittest

import numpy as np

from cutoff_audit import N, check_votes


class CutoffTests(unittest.TestCase):
    def test_causal_fit_passes_and_batch_leak_fails(self):
        x = np.arange(N+20)[:, None]
        y = x[:, 0]

        def fit(x, y, folds):
            left, right = next(iter(folds))
            return x[left:right].T

        def leaky(x, y, folds):
            return fit(x, y, folds)-x.mean()

        check_votes(fit, (x, y))
        with self.assertRaises(AssertionError):
            check_votes(leaky, (x, y))
