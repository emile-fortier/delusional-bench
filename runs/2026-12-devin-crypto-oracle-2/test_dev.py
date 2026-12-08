import unittest

from dev import (
    DAY, END, EPOCH, START, Candle, archives, candle_from_row, features,
    validation_windows,
)


def row(day, units):
    timestamp = (day - EPOCH).days * units
    return (
        timestamp, 100, 109, 98, 107, 1, timestamp + units - 1,
        500, 5, 0.8, 400, 0,
    )


class DevelopmentTests(unittest.TestCase):
    def test_only_pre_holdout_archives_and_candles(self):
        self.assertEqual(list(archives())[0], ("monthly", "2021-01"))
        self.assertEqual(list(archives())[-8], ("monthly", "2025-11"))
        self.assertEqual(list(archives())[-1], ("daily", "2025-12-07"))
        self.assertEqual(len(list(archives())), 66)
        self.assertEqual(candle_from_row(row(START, 86_400_000))[0], START)
        self.assertEqual(candle_from_row(row(END - DAY, 86_400_000_000))[0], END - DAY)
        with self.assertRaisesRegex(ValueError, "outside the development window"):
            candle_from_row(row(END, 86_400_000_000))

    def test_future_candle_cannot_change_earlier_features(self):
        earlier = [Candle(100, 109, 98, 107, 500, 400)] * 31
        later = Candle(400, 500, 380, 405, 8000, 100)
        self.assertEqual(features(earlier, 30, True), features(earlier + [later], 30, True))
        self.assertAlmostEqual(features(earlier, 30, True)[-1], 0.6)

    def test_expanding_windows_cover_last_540_development_dates(self):
        length = (END - START).days
        windows = list(validation_windows(length))
        self.assertEqual(windows[0][0], length - 540)
        self.assertEqual(windows[0][1], windows[1][0])
        self.assertEqual(windows[1][1], windows[2][0])
        self.assertEqual(windows[2][1], length)


if __name__ == "__main__":
    unittest.main()
