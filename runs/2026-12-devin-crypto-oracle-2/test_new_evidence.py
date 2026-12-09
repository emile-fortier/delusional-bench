import itertools
import unittest

import numpy as np

from campaign import strategy
from evidence_bounds import block_distribution, exposure_terms, gap_bounds
from mineable_breadth import breadth
from structured_daily import categorical_predict, concordant_columns, design_rows, max_tree


class EvidenceTests(unittest.TestCase):
    def test_sharp_bounds_with_exact_positive_count(self):
        a = np.array([True, True, False, False, True])
        b = np.array([False, False, True, False, True])
        for k in range(len(a)+1):
            values = []
            for truth in itertools.combinations(range(len(a)), k):
                y = np.isin(np.arange(len(a)), truth)
                values.append((a==y).sum()-(b==y).sum())
            self.assertEqual(gap_bounds(a, b, k), (min(values), max(values)))

    def test_correlated_blocks_preserve_mean(self):
        m = block_distribution(11, .6, .1)
        self.assertAlmostEqual(m.sum(), 1.)
        self.assertAlmostEqual(m @ np.arange(12), 6.6)

    def test_exposure_reduces_to_existing_binary_strategy(self):
        p = np.array([1., 0., 1.])
        o = np.array([1., 1.1, 1.2])
        g, c, t = exposure_terms(p, o, 1.5)
        self.assertEqual(t, 4.)
        self.assertAlmostEqual(np.expm1((g+c).sum()), strategy(p, o, 1.5))

    def test_breadth_separates_price_signs_and_aggregated_flow(self):
        panel = np.ones((8, 2, 4))
        panel[:, :, 2] = [10., 30.]
        panel[:, :, 3] = [0., 30.]
        panel[7, :, 1] = [2., .5]
        np.testing.assert_allclose(breadth(panel)[7], [.5, np.log(4.), .5])

    def test_greedy_design_matches_direct_determinants(self):
        z = np.array([[1., 1.], [1., -1.], [1., 3.], [1., 0.]])
        expected = []
        for _ in range(3):
            def criterion(i):
                rows = z[expected+[i]]
                return np.linalg.det(np.eye(2)+rows.T @ rows)
            expected.append(max((i for i in range(len(z)) if i not in expected), key=criterion))
        np.testing.assert_array_equal(design_rows(z, 3), expected)

    def test_concordance_ignores_two_vs_two_signs(self):
        y = np.tile([-1., 1.], 4)
        x = np.column_stack((y, y*np.repeat([1, 1, -1, -1], 2)))
        np.testing.assert_array_equal(concordant_columns(x, y), [0])

    def test_tree_links_every_child_and_classifies_supported_categories(self):
        np.testing.assert_array_equal(max_tree(np.array([[0, 2, 3], [2, 0, 1], [3, 1, 0]])), [-1, 0, 0])
        x = np.repeat([[0, 0], [2, 2]], 10, axis=0)
        p = categorical_predict(x, x[:, 0]>0, np.array([[0, 0], [2, 2]]))
        self.assertTrue((p[:, 0]<.5).all())
        self.assertTrue((p[:, 1]>.5).all())
