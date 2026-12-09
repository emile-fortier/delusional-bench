import unittest

import numpy as np

from combiner import prediction_sets, split_ledgers


class CombinerTests(unittest.TestCase):
    def test_expert_ledgers_train_strictly_before_inner_and_outer_predictions(self):
        def expert(x, y, days):
            self.assertEqual(len(x), len(y))
            self.assertLess(x[-1, 0], days[0, 0])
            return np.full(len(days), x[-1, 0])

        x = np.arange(900).reshape(-1, 1)
        inner, outer = list(split_ledgers(x, x[:, 0], {"spy": expert}))[0]
        self.assertEqual(inner.shape, (270, 1))
        self.assertEqual(outer.shape, (122, 1))
        self.assertEqual((inner[-1, 0], outer[-1, 0]), (444, 534))

    def test_conformal_scores_handle_ties_and_predict_both_tails(self):
        reference = np.repeat([.1, .9], 10)
        y = reference > .5
        np.testing.assert_array_equal(prediction_sets(reference, y, [.1, .9]),
                                      [[True, False], [False, True]])
