import unittest

import numpy as np

from alt_models import analog, entropy, fit_hmm, forward, spectral_inputs
from futures import forward_marks, futures_files


class AlternateModelTests(unittest.TestCase):
    def test_spectral_and_entropy_are_trailing(self):
        series = np.arange(40, dtype=float)
        self.assertAlmostEqual(entropy(series), 0)
        np.testing.assert_allclose(spectral_inputs(series)[:-1], spectral_inputs(series[:-1]))

    def test_hmm_filter_does_not_smooth_over_future(self):
        rng = np.random.default_rng(2)
        series = np.r_[rng.normal(size=(20, 2)), rng.normal(4, 2, size=(20, 2))]
        parameters = fit_hmm(series[:30])
        states = np.exp(forward(series, *parameters)[0])
        np.testing.assert_allclose(states.sum(1), 1)
        np.testing.assert_allclose(states[:-1], np.exp(forward(series[:-1], *parameters)[0]))

    def test_analogs_exclude_recent_labels(self):
        train = np.arange(50, dtype=float).reshape(-1, 1)
        labels = np.ones(50)
        guess = analog(train, labels, [[48.0]], 15)
        labels[-7:] = -1
        np.testing.assert_allclose(guess, analog(train, labels, [[48.0]], 15))

    def test_funding_files_are_pre_holdout_and_missing_is_forward_only(self):
        files = list(futures_files())
        self.assertEqual(len(files), 53)
        self.assertEqual(files[-1][1], "BTCUSDT-1d-2025-12-07")
        self.assertTrue(all("2025-12" not in filename for path, filename in files if "fundingRate" in path))
        np.testing.assert_allclose(forward_marks(np.array([np.nan, 2.0, np.nan, 7.0])), [0, 2, 2, 7])
