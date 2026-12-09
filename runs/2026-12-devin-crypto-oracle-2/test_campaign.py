import unittest

import numpy as np

from campaign import FOLDS, FEE, splits, strategy, walk_forward
from market import END, EPOCH, complete_bars, parse_bar


class CampaignTests(unittest.TestCase):
    def test_walk_forward_training_excludes_current_fold(self):
        observed = []
        values = np.arange(1000)

        def fit(x, y, future):
            self.assertEqual(x[-1] + 1, future[0])
            self.assertEqual(x[-1], y[-1])
            observed.append((len(x), len(future)))
            return future

        self.assertEqual(list(walk_forward(fit, values, values)), list(values[-365:]))
        self.assertEqual([count for _, count in observed], list(FOLDS))

    def test_strategy_entry_and_exit_fees(self):
        self.assertAlmostEqual(strategy([True, True], [100, 110], 120), 1.2 * (1-FEE)**2 - 1)

    def test_auxiliary_rejects_holdout(self):
        stamp = (END - EPOCH).days * 86_400_000_000
        with self.assertRaisesRegex(ValueError, "outside the development window"):
            parse_bar([stamp, 1, 1, 1, 1, 0, stamp + 86_400_000_000 - 1, 1, 1, 1, 1],
                      86400, True)

    def test_shortened_bar_must_still_close_inside_grid(self):
        stamp = (END - EPOCH).days * 86_400_000 - 3_600_000
        row = [stamp, 1, 1, 1, 1, 0, stamp + 2_300_000, 1, 1, 1, 1]
        parse_bar(row, 3600, False)
        row[6] = stamp + 3_600_000
        with self.assertRaisesRegex(ValueError, "UTC grid"):
            parse_bar(row, 3600, False)

    def test_final_development_window_length(self):
        self.assertEqual(list(splits(1000)), [(635, 757), (757, 879), (879, 1000)])

    def test_missing_hour_uses_only_previous_close(self):
        actual = complete_bars({0: (100, 103, 30, 12), 2: (110, 120, 50, 40)}, 3, 3600)
        self.assertEqual(list(actual[1]), [103, 103, 0, 0])


if __name__ == "__main__":
    unittest.main()
