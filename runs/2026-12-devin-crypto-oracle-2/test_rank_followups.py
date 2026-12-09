import unittest

import numpy as np

from rank_followups import flow_design


class RankFollowupTests(unittest.TestCase):
    def test_flow_deviations_share_the_same_main_score(self):
        matrix = flow_design(np.array([2., 2.]), np.array([False, True]))
        np.testing.assert_allclose(matrix, [[2., -.2, -.4], [2., .2, .4]])
