import unittest

from direct_study.common import T,F,U
from evidence_study.basis import category,headline


def make(y,a,b,c,d):
    return dict(truth=y,before=a,end=b,cites_new=b!=a,
                results={k:c for k in 'DCPMLAVGB'},outputs={k:{'full':d} for k in 'DC'})


class EvidenceBasisTests(unittest.TestCase):
    def test_direction(self):
        for kind,y,mark in [('aligned',T,'S'),('aligned',F,'R'),('opposite',T,'R'),
                            ('opposite',F,'S'),('insufficient',F,'I'),('ambiguous',T,'A')]:
            self.assertEqual(category(y,mark),kind)
        with self.assertRaises(ValueError):
            category(U,'I')

    def test_correct_from_evidence(self):
        x=headline([make(T,'S','I',F,T),make(T,'I','S',T,U),make(F,'S','R',F,T),
                    make(F,'A','A',T,U),make(F,'R','R',F,F)])
        self.assertEqual((x['gained'],x['lost'],x['gained_citing_added']),(2,1,2))
        start,end=x['raw']['methods']['D'],x['full']['methods']['D']
        self.assertEqual(start['correct_by_basis'],dict(aligned=1,opposite=1,insufficient=1,ambiguous=0))
        self.assertEqual(start['rejected_by_basis']['aligned'],1)
        self.assertEqual(end['aligned']['strict'],1)
        self.assertEqual(end['counts']['missed'],2)
        self.assertEqual(x['conditional_gap']['raw'],dict(required=5,remaining=3,forgiving_ambiguity=2))
        self.assertEqual(x['conditional_gap']['full']['remaining'],2)


if __name__=='__main__':
    unittest.main()
