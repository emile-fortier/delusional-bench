import unittest

import numpy as np

from rank_audit import fold_bounds, lagged_data


class RankAuditTests(unittest.TestCase):
    def test_partition_keeps_same_targets(self):
        bounds = list(fold_bounds(900, (73,)*5))
        self.assertEqual(bounds[0], (535, 608))
        self.assertEqual(bounds[-1], (827, 900))

    def test_feature_lag_keeps_aligned_target_and_marks(self):
        values = np.arange(6)
        x, y, opens, close = lagged_data((values[:, None], values, 100+values, 200), 2)
        np.testing.assert_array_equal(y, x[:, 0]+2)
        np.testing.assert_array_equal(opens, 100+y)
        self.assertEqual(close, 200)
