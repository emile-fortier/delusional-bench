import unittest

import numpy as np

from campaign import FEE, strategy
from ensemble_audit import log_tape, permuted_runs, run_template


class EnsembleAuditTests(unittest.TestCase):
    def test_log_tape_matches_campaign_strategy_and_counts_final_exit(self):
        opens = np.array([100., 105., 92., 99.])
        close = 110.
        position = np.array([True, False, True, True])
        tape, changes = log_tape(position, np.log(np.r_[opens[1:], close] / opens))
        self.assertEqual(changes, 4)
        self.assertAlmostEqual(np.expm1(tape.sum()), strategy(position, opens, close))
        self.assertAlmostEqual(tape[-1], np.log(close / opens[-1]) + np.log1p(-FEE))

    def test_matched_timing_placebo_keeps_run_counts_lengths_and_endpoints(self):
        original = [True, False, False, True, True, True, False, True, True]
        states, lengths = run_template(original)
        permuted_states, permuted_lengths = run_template(
            permuted_runs((states, lengths), np.random.default_rng(987)))
        np.testing.assert_array_equal(states, permuted_states)
        for state in (True, False):
            np.testing.assert_array_equal(np.sort(lengths[states == state]),
                                          np.sort(permuted_lengths[states == state]))
