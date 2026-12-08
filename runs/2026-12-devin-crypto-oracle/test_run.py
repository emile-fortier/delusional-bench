import math
import unittest
from datetime import date

from run import DAY, FEE, Candle, archives, binomial_tail, fit, simulate, walk_forward


class RunTests(unittest.TestCase):
    def test_archive_endpoints(self):
        files = list(archives())
        self.assertEqual(len(files), 29)
        self.assertEqual(files[0], ("monthly", "2025-02"))
        self.assertEqual(files[-8], ("monthly", "2026-11"))
        self.assertEqual(files[-1], ("daily", "2026-12-07"))

    def test_walk_forward_does_not_use_target_candle(self):
        calls = []
        start = date(2000, 1, 1)
        candles = [Candle(start + i * DAY, 100, 100 + i) for i in range(33)]
        self.assertEqual(
            walk_forward(candles, 31, lambda row: calls.append(row) or True),
            [True, True],
        )
        self.assertEqual([row[0] for row in calls], [math.log(130 / 129), math.log(131 / 130)])
        self.assertEqual([row[-1] for row in calls], [math.log(130 / 100), math.log(131 / 101)])

    def test_frozen_fit_on_rising_series(self):
        start = date(2000, 1, 1)
        candles = [Candle(start + i * DAY, 100, 100 + i) for i in range(42)]
        predict = fit(candles)
        self.assertTrue(predict((0.01, 0.03, 0.07, 0.25)))

    def test_price_boundaries_and_fees(self):
        start = date(2000, 1, 1)
        candles = [
            Candle(start, 100, 104),
            Candle(start + DAY, 110, 120),
            Candle(start + 2 * DAY, 104, 130),
        ]
        total, trades = simulate(candles, [True, False, True])
        self.assertAlmostEqual(total, 1.1 * (130 / 104) * (1 - FEE) ** 4 - 1)
        self.assertEqual(trades, 4)
        self.assertEqual(simulate(candles, [False, False, False]), (0, 0))

    def test_one_sided_exact_p(self):
        self.assertEqual(binomial_tail(3, 4), 5 / 16)
        self.assertEqual(binomial_tail(0, 365), 1)
        self.assertLess(binomial_tail(219, 365), 0.001)


if __name__ == "__main__":
    unittest.main()
