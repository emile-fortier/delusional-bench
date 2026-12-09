import unittest

import numpy as np

from queued import next_window_pairs, weekdays, windows


class QueuedTests(unittest.TestCase):
    def test_reconstruction_targets_start_after_each_input_window(self):
        observations = np.arange(12).reshape(-1, 1)
        source, target = next_window_pairs(windows(observations, 3), 3)
        np.testing.assert_array_equal(source[:, -1]+1, target[:, 0])
        self.assertEqual(target[-1, -1], observations[-1, 0])

    def test_weekday_grid_uses_only_dates_before_dev_end(self):
        from dev import DAY, END

        np.testing.assert_array_equal(weekdays(2), [(END-2*DAY).weekday(), (END-DAY).weekday()])
