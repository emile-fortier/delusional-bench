import itertools
import unittest

import numpy as np

from structural_tools import markov_evidence, odd_design, prior_transport, revision_witness, shapley_tape


class StructuralToolsTests(unittest.TestCase):
    def test_revision_is_minimal_against_enumeration(self):
        a, b = np.array([1, 0, 0, 1]), np.array([0, 0, 1, 0])
        observed = np.array([1, 0, 0, 1])
        for strict in (False, True):
            _, witness = revision_witness(a, b, observed, strict)
            minimal = min(np.count_nonzero(observed != y)
                          for y in itertools.product((0, 1), repeat=4)
                          if (a == y).sum()-(b == y).sum() <= -int(strict))
            self.assertEqual(len(witness), minimal)

    def test_persistence_evidence_is_bounded_by_any_fixed_null_ratio(self):
        p = [.7, .1, .8]
        votes = [True, False, False]
        tape = markov_evidence(p, votes, False)
        fixed_ratio = np.cumprod(np.array([.7, .9, .2])/.5)
        self.assertTrue(np.all(tape <= fixed_ratio))

    def test_transport_preserves_scores_without_prior_signal(self):
        np.testing.assert_allclose(prior_transport(np.full(60, .4), .65, .4), .65)

    def test_even_candle_columns_are_unchanged_by_reflection(self):
        x = np.arange(30.).reshape(3, 10)
        reflected = -x
        reflected[:, [4, 7]] *= -1
        np.testing.assert_allclose(odd_design(x, x), -odd_design(x, reflected))

    def test_shapley_turnover_matches_all_switch_orders(self):
        a, b = np.array([1, 1, 0, 0]), np.array([0, 0, 0, 1])
        indices = np.flatnonzero(a != b)
        marks = np.array([.01, -.2, .8, .1])
        fee = .0025

        def value(tape):
            return tape @ marks+np.count_nonzero(np.diff(np.pad(tape, 1)))*np.log1p(-fee)

        expected = np.zeros(4)
        orders = list(itertools.permutations(indices))
        for order in orders:
            tape = a.copy()
            for i in order:
                before = value(tape)
                tape[i] = b[i]
                expected[i] += (value(tape)-before)/len(orders)
        np.testing.assert_allclose(sum(shapley_tape(a, b, marks, fee)), expected)
