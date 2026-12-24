"""Compare the disjoint reads, retrospective assumptions and the report, without article text."""
from collections import Counter
from copy import deepcopy
import unittest

from direct_study.common import read,F,T,U
from evidence_study import opportunity as audit


class MaterialCeilingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.added = read(audit.CASES)
        cls.news, cls.former, cls.original = (read(f) for f in audit.INPUTS)
        cls.main = {r['case']:(r['truth'],r['results']['C']) for r in cls.news if r['panel']=='main'}
        cls.merged = {x['case']:x for x in cls.former+cls.added}
        cls.a, cls.b = (set(r['case'] for r in data) for data in (cls.former,cls.added))
        cls.expected = read(audit.TOTALS)

    def test_coverage(self):
        self.assertEqual((len(self.a),len(self.b),len(self.a & self.b)),(202,32,0))
        missed = {i for i,(y,p) in self.main.items() if y!=p}
        undecided = {i for i,(_,p) in self.main.items() if p==U}
        self.assertEqual((len(missed),len(undecided),len(undecided & self.a)),(142,33,1))
        self.assertEqual(undecided-self.a,self.b)
        self.assertFalse(missed-set(self.merged))
        self.assertEqual(self.expected['total']['missing'],0)
        self.assertEqual(self.expected['human'],0)
        self.assertEqual(self.expected['new_samples'],0)

    def test_disjoint_bounds(self):
        quantities = {r['case'] for r in self.original if r['point'] in {'N','U','Y'}}
        wrong = {k for k,(y,p) in self.main.items() if y!=p}
        candidates = {k for k in wrong if self.merged[k]['target']=='O'
                      and self.merged[k]['relation']=={T:'S',F:'R'}[self.main[k][0]]}
        self.assertEqual(len(candidates),69)
        self.assertEqual(len(candidates & quantities),15)
        self.assertEqual(len((candidates | quantities) & wrong),90)
        self.assertEqual(sum(not self.merged[i]['clipped'] for i in candidates),45)
        same = Counter(self.merged[k]['relation'] if self.merged[k]['relation'] in {'I','A'} else
                       'aligned' if k in candidates else 'disagree' for k in wrong if self.merged[k]['target']=='O')
        self.assertEqual(same,dict(I=50,A=8,aligned=69,disagree=6))
        for key,taken in [('raw',set()),('quantity',quantities),('same_target',candidates),
                          ('union',quantities | candidates)]:
            counts = Counter(self.main[k] for k in wrong-taken)
            self.assertEqual(self.expected['assumptions'][key],dict(correct=400-counts.total(),
                strict=counts[F,T],missed=counts[F,T]+counts[F,U],fp=counts[T,F],true_abstained=counts[T,U]))
        self.assertEqual(audit.summary(self.added,self.news,self.former,self.original),self.expected)

    def test_no_duplicate_or_invalid_rating(self):
        for k,v in [('case',self.added[1]['case']),('target','?'),('relation',None),('passage_count',6)]:
            copy = deepcopy(self.added)
            copy[0][k] = v
            with self.assertRaises(ValueError):
                audit.summary(copy,self.news,self.former,self.original)

    def test_cannot_read_report_with_missing_row(self):
        with self.assertRaises(ValueError):
            audit.summary(self.added[:-1],self.news,self.former,self.original)


if __name__=='__main__':
    unittest.main()
