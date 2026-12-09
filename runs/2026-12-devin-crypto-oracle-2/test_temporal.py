import unittest

import numpy as np
from scipy.optimize import check_grad

from temporal import MODELS, objective, windows


class TemporalTests(unittest.TestCase):
    def test_sequence_windows_never_use_future_tokens(self):
        rows = np.arange(20).reshape(10, 2)
        np.testing.assert_array_equal(windows(rows)[:7], windows(rows[:7]))
        np.testing.assert_array_equal(windows(rows)[8, -1], rows[8])

    def test_both_network_gradients(self):
        rng = np.random.default_rng(36)
        x, y = rng.normal(size=(3, 6, 2)), np.array([True, False, True])
        for name, (fn, builder) in MODELS.items():
            with self.subTest(model=name):
                shapes = builder(2)
                theta = rng.normal(scale=.1, size=sum(np.prod(s) for s in shapes))
                self.assertLess(check_grad(lambda p: objective(p, fn, shapes, x, y)[0],
                                           lambda p: objective(p, fn, shapes, x, y)[1], theta), 1e-5)
