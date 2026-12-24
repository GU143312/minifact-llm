"""Oracle bound and class-conditional changes."""
import unittest
from itertools import product
from transfer_study.limits import F,T,U,bound,wilson


class Restriction(unittest.TestCase):
    def test_oracle_exhaustive(self):
        y = [F,T,T,F]
        for d in product((F,T,U),repeat=4):
            limit = None
            best = 0
            for s in product((F,T,U),repeat=4):
                if any(b==T and a!=T for a,b in zip(d,s)):
                    continue
                rows = [dict(truth=g,D=a,S=b) for g,a,b in zip(y,d,s)]
                result = bound(rows,'S')
                limit = result['no_new_true_ceiling']
                self.assertLessEqual(result['actual_correct'],limit)
                best = max(best,result['actual_correct'])
            self.assertEqual(best,limit)

    def test_approval(self):
        v = bound([dict(truth=T,D=F,S=T),dict(truth=F,D=U,S=T),dict(truth=F,D=T,S=F)],'S')
        self.assertEqual(v['flow']['false_to_true_correct'],1)
        self.assertEqual(v['flow']['deferred_to_true_strict'],1)
        self.assertEqual(v['flow']['withdrawn_strict'],1)
        self.assertEqual(v['goal'],3)
        self.assertEqual(v['must_confirm_new_true'],1)
        with self.assertRaises(ValueError):
            bound([dict(truth=U,D=T,S=F)],'S')

    def test_intervals(self):
        self.assertEqual(wilson(0,10)[0],0.)
        self.assertEqual(wilson(10,10)[1],1.)
        self.assertAlmostEqual(wilson(0,10)[1],1.-wilson(10,10)[0])
        self.assertLess(wilson(318,380)[0],.8)
        self.assertGreater(wilson(318,380)[1],.8)
