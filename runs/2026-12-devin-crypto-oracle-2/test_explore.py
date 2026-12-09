import unittest

import numpy as np

from explore import rank_network, sign_probabilities, tree_bank


class ExploreTests(unittest.TestCase):
    def test_symbolic_bank_distinct_and_reproducible(self):
        trees = tree_bank(3, 30)
        self.assertEqual(trees, tree_bank(3, 30))
        self.assertEqual(len(set(trees)), 30)

    def test_rank_network_does_not_use_today_or_future_target(self):
        y = np.random.default_rng(7).normal(size=(3, 120))
        expected = rank_network(y)
        y[:, 100:] = 100
        np.testing.assert_array_equal(expected[:101], rank_network(y)[:101])

    def test_markov_frequencies_update_after_forecast(self):
        y = np.ones(30)
        calls = sign_probabilities(y)
        y[10:] = -1
        np.testing.assert_array_equal(calls[:11], sign_probabilities(y)[:11])
        self.assertEqual(calls[0], 0.5)
        self.assertGreater(calls[-1], calls[0])
