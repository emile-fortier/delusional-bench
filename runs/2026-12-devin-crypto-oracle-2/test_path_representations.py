import unittest

import numpy as np

from path_representations import first_touches, markov_distribution, normalized_paths


class PathRepresentationTests(unittest.TestCase):
    def test_first_touch_does_not_use_the_terminal_side(self):
        x = np.array([[-2., 3.], [2., -3.], [.1, -.1]])
        np.testing.assert_array_equal(first_touches(x, np.ones(3)), [1, 2, 0])

    def test_markov_convolution_preserves_mass_and_accumulates_moves(self):
        matrix = np.eye(4)
        lattice, origin = markov_distribution(1, [matrix, matrix], [np.array([-2, -1, 1, 2])]*2)
        self.assertAlmostEqual(lattice.sum(), 1.)
        self.assertEqual(lattice.argmax()+origin, -2)

    def test_activity_transport_is_invariant_to_positive_path_scale(self):
        x = np.array([[0., -1., 2., 1.], [0., 0., 0., 0.]])
        a, b = normalized_paths(x)
        c, d = normalized_paths(2*x)
        np.testing.assert_allclose(a, c)
        np.testing.assert_allclose(b, d)
