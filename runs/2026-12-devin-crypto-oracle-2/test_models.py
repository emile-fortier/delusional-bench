import unittest

import numpy as np

from har import har_fit, har_rows
from models import probability_from_quantiles, reservoir, swept_hypotheses


class ModelTests(unittest.TestCase):
    def test_recurrent_state_cannot_use_future_rows(self):
        rows = np.array([[1.0], [3.0], [90.0]])
        weights = np.ones((1, 2))
        recurrent = np.eye(2) * 0.4
        np.testing.assert_allclose(
            reservoir(rows[:2], weights, recurrent),
            reservoir(rows, weights, recurrent)[:2],
        )

    def test_sweep_lags_are_causal(self):
        inputs = np.arange(80).reshape(8, 10)
        designs, lagged = swept_hypotheses(inputs)
        self.assertEqual(len(designs), 400)
        self.assertEqual(len(set(designs)), 400)
        np.testing.assert_array_equal(lagged[3][3:], inputs[:-3])
        np.testing.assert_array_equal(lagged[3][:3], np.zeros((3, 10)))

    def test_distribution_inverts_quantiles_for_direction(self):
        probabilities = probability_from_quantiles(np.array([
            [-5, -3, 0, 3, 5],
            [-3, -1, 1, 3, 5],
            [-5, -4, -3, 1, 5],
            [-3, 2, 1, 3, 5],
        ]))
        self.assertEqual(probabilities[0], 0.5)
        self.assertGreater(probabilities[1], 0.5)
        self.assertLess(probabilities[2], 0.5)
        self.assertGreater(probabilities[3], 0.5)

    def test_har_uses_trailing_observations_and_ols(self):
        variance = np.arange(1, 24, dtype=float)
        rows = har_rows(variance)
        np.testing.assert_allclose(rows[21], [22, 20, 11.5])
        np.testing.assert_allclose(rows[21], har_rows(variance[:-1])[21])
        x = np.arange(4).reshape(-1, 1)
        np.testing.assert_allclose(har_fit(x, 2 + 3*x[:, 0], [[4]]), [14])


if __name__ == "__main__":
    unittest.main()
