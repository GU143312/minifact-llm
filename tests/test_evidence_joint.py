import unittest

import numpy as np

from direct_study.common import F,T,U
from evidence_study.joint import INDEX,analysis,differences,errors,modified


class JointControl(unittest.TestCase):
    def test_only_joint_moves(self):
        original = np.arange(44).reshape(4,11)
        data = dict(scores=original.copy(),hidden=np.array([[1],[2],[3],[4]]))
        result = modified(data,np.array([0,1]),np.array([2,3]),[False,True])
        expected = original[:2].copy()
        expected[1,list(INDEX)]=original[3,list(INDEX)]
        np.testing.assert_array_equal(result['scores'],expected)
        np.testing.assert_array_equal(data['scores'],original)
        np.testing.assert_array_equal(result['hidden'],[[1],[2]])

    def test_no_crossing(self):
        data = dict(scores=np.zeros((1,11)))
        x = np.array([0])
        np.testing.assert_array_equal(modified(data,x,x,[False])['scores'],data['scores'])
        self.assertEqual(analysis([])['net']['fp'],0)

    def test_joint_by_other_interaction(self):
        r=differences({'00':[0],'01':[0],'10':[0],'11':[1]})
        self.assertEqual(r,{'net':[1],'missing':[.5],'other':[.5]})

    def test_opposite_movements_are_preserved(self):
        rows=[dict(truth=y,flags=[errors(y,p) for p in preds])
              for y,preds in [(F,[F,T,F,T]),(F,[T,F,T,F]),(T,[T,T,U,U])]]
        item=analysis(rows)
        self.assertEqual(item['restore_minus_augmented']['increased']['strict'],1)
        self.assertEqual(item['restore_minus_augmented']['decreased']['strict'],1)
        self.assertEqual(item['net']['strict'],0)
        self.assertEqual(item['net']['binary'],-1)
        self.assertEqual(item['other']['binary'],-1)


if __name__=='__main__':
    unittest.main()
