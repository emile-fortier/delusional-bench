import unittest

import numpy as np

from dev import START
from history import early_files, sign_information


class HistoryTests(unittest.TestCase):
    def test_history_ends_before_regular_archive(self):
        days = [day for day, _, _ in early_files()]
        self.assertEqual(len(days), 40)
        self.assertTrue(all(day < START and day.day == 1 for day in days))

    def test_conditional_sign_information_removes_common_history(self):
        hidden = np.tile([-1, -1, 1, 1], 200)
        alt = np.tile([-1, 1], 400)
        self.assertAlmostEqual(sign_information(alt, hidden, hidden, hidden), 0)
        self.assertGreater(sign_information(alt, hidden, hidden, alt), .95)
