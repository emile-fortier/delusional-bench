import itertools
import unittest

import numpy as np

from transport_objectives import fee_frontier, relabel_probability, rolling_design


class TransportObjectiveTests(unittest.TestCase):
    def test_rolling_features_precede_the_label(self):
        bar = np.tile([1., 1., 2., .5], (200, 1))
        ticks, original, before = rolling_design(bar)
        bar[169, 1] = 1.25
        bar[169, 2] = 100.
        self.assertEqual(ticks[0], 169)
        after_ticks, modified, after = rolling_design(bar)
        np.testing.assert_array_equal(ticks, after_ticks)
        np.testing.assert_array_equal(original[0], modified[0])
        np.testing.assert_allclose(original[0, 5:7], [-.5, np.log1p(48)])
        self.assertNotEqual(after[1], before[1])

    def test_transition_matrix_preserves_exact_proxy_with_smoothing(self):
        flags = np.array([False, False, True, True])
        np.testing.assert_allclose(relabel_probability(np.array([0., .5, 1.]), flags, flags),
                                   [1/6, .5, 5/6])

    def test_frontier_matches_exhaustive_hindsight_search(self):
        labels = np.array([True, False, False, True])
        marks = np.array([.125, -.09, .23, -.08])
        out = np.full(len(labels)+1, -np.inf)
        for tape in itertools.product((0, 1), repeat=len(labels)):
            hits = np.count_nonzero(tape == labels)
            trades = np.count_nonzero(np.diff([0, *tape, 0]))
            out[hits] = max(out[hits], tape @ marks+trades*np.log1p(-.01))
        np.testing.assert_allclose(fee_frontier(labels, marks, .01), out)
