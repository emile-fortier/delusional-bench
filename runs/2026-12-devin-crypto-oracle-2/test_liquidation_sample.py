import unittest
from datetime import date

from dev import END, EPOCH
from liquidation_sample import capture, snapshots


class LiquidationTests(unittest.TestCase):
    def test_only_free_pre_holdout_month_start_is_scheduled(self):
        dates = [day for day, _ in snapshots()]
        self.assertEqual(len(dates), 24)
        self.assertTrue(all(day.day == 1 and day < END for day in dates))

    def test_delayed_events_outside_the_daily_capture_are_excluded(self):
        day = date(2024, 1, 1)
        start = (day - EPOCH).days * 86_400_000_000
        event = {"exchange": "binance-futures", "symbol": "BTCUSDT", "timestamp": str(start),
                 "local_timestamp": str(start + 1), "price": "100", "amount": "2", "side": "sell"}
        count, _, imbalance = capture([event, dict(event, local_timestamp=str(start+86_400_000_000))], day)
        self.assertEqual((count, imbalance), (1, -1.0))
