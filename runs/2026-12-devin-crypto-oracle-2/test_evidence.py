import unittest
from datetime import datetime, timedelta, timezone

import numpy as np

from evidence import Release, as_of, surrogate_signs


class EvidenceTests(unittest.TestCase):
    def test_delayed_revisions_and_unverified_sources_are_not_visible(self):
        t = datetime(2024, 1, 1, tzinfo=timezone.utc)
        h = timedelta(hours=1)
        original = Release(t, t+h, 0, 2)
        revised = Release(t, t+2*h, 1, 3)
        records = [revised, original, Release(t+h, None, 0, 4)]
        self.assertEqual(as_of(records, t), {})
        self.assertEqual(as_of(records, t+h), {t: original})
        self.assertEqual(as_of(records, t+2*h), {t: revised})
        with self.assertRaises(ValueError):
            as_of([Release(t, t-h, 0, 2)], t)

    def test_block_null_preserves_weekday_totals_and_remainder(self):
        y = np.random.default_rng(7).normal(size=169)
        signs = surrogate_signs(y, count=5)
        np.testing.assert_array_equal(signs[0], np.where(y > 0, 1, -1))
        for row in signs[1:]:
            np.testing.assert_array_equal(row[:168].reshape(-1, 7).sum(0),
                                          signs[0, :168].reshape(-1, 7).sum(0))
            self.assertEqual(row[-1], signs[0, -1])
        self.assertTrue(np.any(signs[1] != signs[0]))
