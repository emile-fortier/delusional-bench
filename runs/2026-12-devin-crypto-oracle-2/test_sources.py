import unittest
from datetime import date

import numpy as np

from dev import END
from sources import index_feature, options_files, premium_features, us_files


class SourceTests(unittest.TestCase):
    def test_download_periods_do_not_include_holdout(self):
        self.assertTrue(all(day < END and day.weekday() == 0 for day, _, _ in options_files()))
        self.assertTrue(all(date.fromisoformat(stamp if len(stamp) == 10 else stamp+"-01") < END
                            for stamp, _, _ in us_files()))

    def test_weekly_values_are_not_backfilled(self):
        result = index_feature({1: 30, 3: 60}, 5)
        np.testing.assert_allclose(result[:, 0], np.log([1, 30, 30, 60, 60]))
        np.testing.assert_allclose(result[:, 1], np.log([1, 1, 1, 2, 2]))
        self.assertEqual(result[4, 2], 1)

    def test_stale_venue_prices_do_not_create_fresh_premia(self):
        result = premium_features([110, 0, 120], [100, 60, 100], [True, False, True])
        self.assertAlmostEqual(result[1, 0], result[0, 0])
        self.assertEqual(result[1, 3], 0)
        self.assertAlmostEqual(result[2, 2], np.log(120/110))
