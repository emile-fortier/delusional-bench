import unittest

import numpy as np

from engine import circular_blocks, lagged, transform
from micro_breadth import breadth_inputs, volume_clock
from roll import roll_spread


class DeepTests(unittest.TestCase):
    def test_volume_clock_splits_and_combines_bars(self):
        np.testing.assert_allclose(volume_clock([7, 3], [7, -3], 5), [1, 0.2])

    def test_breadth_does_not_use_later_assets(self):
        prices = np.array([[2, 3], [3, 2], [4, 5]])
        np.testing.assert_allclose(breadth_inputs(prices)[-3:-1], breadth_inputs(prices[:2])[-2:])

    def test_search_lags_and_transform_have_no_future_data(self):
        x = np.arange(5.0).reshape(-1, 1)
        np.testing.assert_array_equal(lagged(x, (0, 2))[:, 1], [0, 0, 0, 1, 2])
        for name in ("standard", "winsor", "signed_sqrt", "rank"):
            np.testing.assert_allclose(
                transform(x[:2], x[:4], name), transform(x[:2], x, name)[:4],
            )

    def test_bootstrap_is_paired_in_contiguous_wrapping_blocks(self):
        indices = circular_blocks(9, 4, iterations=3)
        self.assertEqual(indices.shape, (3, 9))
        for start in (0, 4):
            np.testing.assert_array_equal(
                np.diff(indices[:, start:start+4], axis=1) % 9, np.ones((3, 3)),
            )

    def test_roll_negative_covariance_and_zero_bound(self):
        row_a = [100, 101, 100, 101, 100, 101]
        row_b = [100, 101, 103, 106, 110, 115]
        values = roll_spread(np.asarray([row_a, row_b]))
        self.assertGreater(values[0, 0], 0)
        self.assertEqual(values[1, 0], 0)


if __name__ == "__main__":
    unittest.main()
