import unittest

import numpy as np

from new_archives import FIRST, change, converted_premium, lagged_panel


class NewArchiveTests(unittest.TestCase):
    def test_triangle_cancels_quote_change(self):
        btc = np.array([25_000., 26_000.])
        quote = np.array([.98, 1.01])
        np.testing.assert_allclose(converted_premium(btc/quote, quote, btc), 0, atol=1e-12)

    def test_extra_lag_leaves_two_rows_between_index_and_target(self):
        px = np.arange(16)
        np.testing.assert_array_equal(lagged_panel(px), np.arange(FIRST-2, len(px)-2))
        np.testing.assert_array_equal(lagged_panel(change(px, 7)), np.full(len(px)-FIRST, 7))
