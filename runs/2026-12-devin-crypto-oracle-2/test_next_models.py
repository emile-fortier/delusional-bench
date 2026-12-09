import unittest
from datetime import date

import numpy as np

from next_models import asset_rows, calendar_features, restrict


class NextModelTests(unittest.TestCase):
    def test_panel_features_and_targets_align_without_looking_ahead(self):
        close = np.arange(10, 90, dtype=float)
        bitcoin = np.column_stack((close - 0.2, close, 2 * close, close))
        model_x, target = asset_rows(np.stack((bitcoin, bitcoin)))
        self.assertAlmostEqual(model_x[0, 0, 0], np.log(close[30] / close[29]))
        self.assertAlmostEqual(target[0, 0], np.log(close[31] / close[30]))
        altered = bitcoin.copy()
        altered[31:] *= 3
        np.testing.assert_allclose(asset_rows(altered[None])[0][0, 0], model_x[0, 0])

    def test_calendar_known_in_advance(self):
        values = calendar_features([date(2025, 1, 1), date(2025, 1, 31)])
        np.testing.assert_array_equal(values[:, 6:9], [[1, 0, 1], [0, 1, 0]])

    def test_restrict_keeps_prices_and_labels_aligned(self):
        indexes = np.arange(50)
        x, y, opens, close = restrict((indexes[:, None], indexes, indexes + 10, 99), 20)
        np.testing.assert_array_equal(x[:, 0], y)
        np.testing.assert_array_equal(y + 10, opens)
        self.assertEqual(close, 99)
