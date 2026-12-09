import unittest

import numpy as np

from new_directions import dynamic_probability, fit_expectile, network_inputs, segmented_paths, session_ranks


class NewDirectionsTests(unittest.TestCase):
    def test_session_ranks_do_not_depend_on_later_rows(self):
        x = np.array([[1., 3.], [2., 2.], [3., 1.], [0., 4.]])
        full = session_ranks(x, window=2)
        np.testing.assert_allclose(full[:3], session_ranks(x[:3], window=2))
        np.testing.assert_allclose(full[2], [5/6, 1/6])

    def test_both_clock_grids_preserve_total_log_change(self):
        bars = np.array([[[1., 2., 1., 0.], [2., 4., 3., 0.]]])
        a, b = (segmented_paths(bars, mode, 2)[0] for mode in (False, True))
        np.testing.assert_allclose(a.sum(), np.log(4))
        np.testing.assert_allclose(a.sum(), b.sum())
        self.assertGreater(b[0], a[0])

    def test_online_prediction_changes_only_after_label_arrives(self):
        test = np.ones((2, 1))
        args = (np.zeros(1), np.ones(1), test)
        a, b = dynamic_probability(*args, [True, True]), dynamic_probability(*args, [False, True])
        self.assertEqual(a[0], b[0])
        self.assertGreater(a[1], b[1])

    def test_expectile_sides_straddle_the_mean(self):
        x, y, query = np.ones((3, 1)), np.array([0., 1., 3.]), np.ones((1, 1))
        low, mid, high = (fit_expectile(x, y, a, query)[0] for a in (.2, .5, .8))
        self.assertAlmostEqual(mid, y.mean())
        self.assertLess(low, mid)
        self.assertLess(mid, high)

    def test_correlation_graph_excludes_future_returns(self):
        moves = np.random.default_rng(22).normal(size=(32, 4))*.01
        closes = np.exp(np.cumsum(moves, axis=0))
        full = network_inputs(closes)
        np.testing.assert_allclose(full[:30], network_inputs(closes[:30]))
        self.assertTrue(np.all(full[28:, 1] > 0))
