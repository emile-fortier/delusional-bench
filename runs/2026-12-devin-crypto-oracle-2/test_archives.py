import unittest
from datetime import date

import numpy as np

from archives import carry_files, daily_curve, metric_files, trade_flow
from dev import END, EPOCH


class ArchiveTests(unittest.TestCase):
    def test_carry_uses_two_unexpired_contracts_in_maturity_order(self):
        day = date(2024, 3, 23)
        prices = {date(2024, 3, 29): 10, date(2024, 6, 28): 100,
                  date(2024, 9, 27): 110}
        near, slope, exists, both = daily_curve(prices, 100, day)
        self.assertEqual((near, exists, both), (0, 1, 1))
        self.assertGreater(slope, 0)

    def test_archive_periods_end_before_holdout(self):
        self.assertTrue(all(day < END and day.weekday() == 0 for day, _, _ in metric_files()))
        self.assertTrue(all(stem.split("-1d-")[1] < END.isoformat() for _, _, stem in carry_files()))

    def test_full_trade_buckets_split_at_trade_granularity(self):
        day = date(2024, 10, 15)
        stamp = (day-EPOCH).days * 86_400_000
        rows = [[str(i), "1", str(q), "0", "0", str(stamp+i), side]
                for i, q, side in [(1, 4, "false"), (2, 4, "true"), (3, 2, "false")]]
        bins, count, vpin, trades = trade_flow(rows, day, 5)
        np.testing.assert_array_equal(bins.sum(0), [10, 6])
        self.assertEqual((count, vpin, trades), (2, 0.4, 3))
