import unittest

import numpy as np

from campaign import FEE, strategy
from ensemble_audit import log_tape


class EnsembleAuditTests(unittest.TestCase):
    def test_log_tape_matches_campaign_strategy_and_counts_final_exit(self):
        opens = np.array([100., 105., 92., 99.])
        close = 110.
        position = np.array([True, False, True, True])
        tape, changes = log_tape(position, np.log(np.r_[opens[1:], close] / opens))
        self.assertEqual(changes, 4)
        self.assertAlmostEqual(np.expm1(tape.sum()), strategy(position, opens, close))
        self.assertAlmostEqual(tape[-1], np.log(close / opens[-1]) + np.log1p(-FEE))
