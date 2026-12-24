import unittest
import numpy as np

from evidence_study.preserve import eligible,protected,direction


class Retention(unittest.TestCase):
    def test_strict_append(self):
        p={'text':'City annual report','context':{},'evidence':['first','second']}
        full=dict(p,evidence=p['evidence']+['third'])
        self.assertTrue(eligible(p,full))
        for changed in (p,dict(full,text='other'),dict(full,context={'claim_date':'2014-01-01'}),
                        dict(full,evidence=['second','first','third']),dict(full,evidence=['first'])):
            self.assertFalse(eligible(p,changed))

    def test_restore_only_missing_joint(self):
        x=np.arange(66,dtype=float).reshape(6,11)
        x[:,10]=[0,1,0,1,1,0]
        x[x[:,10]==1,4:6]=0
        target=x[3:].copy()
        target[0,[4,5,10]]=x[0,[4,5,10]]
        new,cross=protected(dict(scores=x.copy()),np.arange(3),np.arange(3,6))
        self.assertEqual(cross.tolist(),[True,False,False])
        np.testing.assert_array_equal(new['scores'],target)
        with self.assertRaises(ValueError):
            protected(dict(scores=x.copy()),np.arange(3,6),np.arange(3))

    def test_both_panels_have_to_improve(self):
        def block(strict,n=2):
            return dict(affected=n,comparisons={'full':dict(
                before=dict(correct=10,strict=1,missed=2),after=dict(correct=11,strict=strict,missed=1))})
        self.assertTrue(direction(block(0),block(0)))
        self.assertFalse(direction(block(0),block(1)))
        self.assertFalse(direction(block(1),block(0)))
        self.assertIsNone(direction(block(0),block(0,0)))


if __name__=='__main__':
    unittest.main()
