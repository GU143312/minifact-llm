"""Small synthetic checks only. Never touch the private release or require a GPU."""
import unittest
from unittest.mock import patch
from pathlib import Path
from tempfile import TemporaryDirectory
import base64
import importlib.util

from direct_study.boundary import access, stamp
from direct_study.common import F, T, U, check_packet
from direct_study.external import clean, cue, narrative, retrieve, statement_reason
from direct_study.overlap import Index, terms
from direct_study.prepare import balanced, package, sample_for_review, verify_disjoint
from direct_study.readings import controls, prompt
from next_eval.backend import JUDGE
from accuracy_study.design import counts

NUMPY = importlib.util.find_spec('numpy') is not None
if NUMPY:
    import numpy as np
    from direct_study.contest import FIRST, LARGER, calls, eligible, pick, recipes, target
    from direct_study.features import direct, margins
    from direct_study.learner import (GRID, POLICIES, calibrate, decide, grid_counts, out_of_fold, predict,
                                      stratify, train, weights)
    from direct_study.readings import decode_vector


class CohortTest(unittest.TestCase):
    def test_cues_and_markup(self):
        for phrase in ('That is FALSE', 'True.', 'The assertion was accurate', 'we rated that',
                       'mostly wrong', 'Fact check', 'https://example.org', 'The claim is correct',
                       '<div>news</div>', 'his statement is inaccurate', 'Pinocchios'):
            self.assertTrue(cue(phrase),phrase)
        self.assertFalse(cue('They arrived on May 5, two weeks after the election.'))
        self.assertEqual(clean(' "a ""blue"" car" '),'a "blue" car')
        self.assertIsNotNone(statement_reason('That day'))

    def test_dedup(self):
        i = Index()
        text = 'The Baltic coast counted 240 owls during the spring survey.'
        answer = 'In spring forestry experts counted local owl populations across several coastal survey plots.'
        i.add(text,'one',[answer])
        self.assertEqual(i.reason(text.upper()),'same_claim')
        self.assertEqual(i.reason('Entirely different topic','one'),'same_article')
        self.assertEqual(i.reason('240 owls were counted on the Baltic coast in spring.'),'similar_claim')
        self.assertEqual(i.reason('Different claim','','x'.split()+[answer]),'shared_passage')
        self.assertIsNone(i.reason('A new railway opened in eastern Nepal in 1980.'))

    def test_retrieval(self):
        query = 'The summer forest count reached 430 owls'
        p = 'Researchers surveyed the forest last summer and reported a count of 430 owls in nesting sites along the river.'
        q = 'The latest forest report provides estimates of owls and hawks by region based on the local census.'
        r = 'The verdict was false. '+p
        out = retrieve(query,[p,q,p,r])
        self.assertEqual({text for _,text in out},{p,q})
        self.assertEqual(retrieve(query,[]),[])

    def test_packet_separation(self):
        rows = [narrative(str(k),'source',y, 'A bus arrives at noon.', ['The bus arrives at noon.'],
                          'forbidden-link',extra_key='hidden') for k,y in enumerate((T,F,T,F))]
        chosen,remaining = balanced(rows,2)
        self.assertEqual(len(remaining),2)
        inputs, key, meta = package({'group':chosen})
        self.assertEqual(set(r['id'] for r in inputs), set(r['id'] for r in key))
        self.assertEqual(meta['n'],2)
        for r in inputs:
            check_packet(r)
            self.assertTrue(set(r).isdisjoint({'verdict','url','source_code','panel','label'}))
            self.assertNotIn('forbidden-link',str(prompt(r,'Q4')))
            self.assertEqual(prompt(r,'Q4')[0]['content'],JUDGE)
            self.assertEqual(prompt(r,'Q4'),prompt(r,'Q7'))
            with self.assertRaises(ValueError):
                check_packet(dict(r,verdict=T))
        with self.assertRaises(ValueError):
            verify_disjoint(dict(fit={'a':chosen},dev={},bridge={},independent={'a':chosen},reserve={}))

    def test_blind_draw(self):
        key = [dict(id=f'{k}-{label}-{i}',panel=k,verdict=label) for k in ('liar','av_risk','quantemp')
               for label in (T,F) for i in range(41)]
        draw = sample_for_review(key)
        self.assertEqual(len(set(draw)),100)
        self.assertEqual(draw,sample_for_review(key[::-1]))
        self.assertEqual(sum(x.startswith('liar-') for x in draw),60)

    def test_boundaries(self):
        with TemporaryDirectory() as wd:
            p = Path(wd)
            with patch('direct_study.boundary.BASE',p), patch('direct_study.boundary.check_cohort'):
                for stage in ('reserve','bridge','independent'):
                    with self.assertRaises(ValueError):
                        access(stage,'D')
            digest = stamp(p/'example.json',{'a':[1]},True)
            self.assertEqual(stamp(p/'example.json',{'a':[1]}),digest)
            with self.assertRaises(ValueError):
                stamp(p/'example.json',{'a':[2]},True)


@unittest.skipUnless(NUMPY,'analysis environment required')
class DecisionTest(unittest.TestCase):
    def setUp(self):
        self.goal = ([T,F]*5+[F,T]*5)*2
        self.d = [T,F,U,None]*10
        self.scores = np.linspace(-1.2,1.2,40)
        self.panels = ['av']*20+['liar']*20
        self.ids = [str(i) for i in range(40)]

    def test_grid_and_edges(self):
        for policy in POLICIES:
            stats = grid_counts(self.scores,self.d,self.goal,policy)
            for i in (0,17,31,39,62):
                for j in (i,62):
                    pred = decide(self.scores,self.d,policy,GRID[i],GRID[j])
                    actual = counts(self.goal,pred)
                    self.assertTrue(all(stats[k][i,j] == actual[k] for k in stats))
            fitted = calibrate(self.scores,self.d,self.panels,self.goal,policy)
            self.assertLessEqual(fitted['lower'],fitted['upper'])
        self.assertEqual(decide([0.,.5,.51],[T,T,T],'abstain',0,.5),[F,U,T])

    def test_pointwise_protection(self):
        for i in range(0,len(GRID),3):
            x = decide(self.scores,self.d,'only_false',GRID[i],1e6)
            self.assertTrue(all(a == b or b == F for a,b in zip(self.d,x)))
            y = decide(self.scores,self.d,'protect',GRID[i],GRID[i])
            self.assertTrue(all(a!=F or b==F for a,b in zip(self.d,y)))
        with self.assertRaises(ValueError):
            decide([float('nan')],[T],'protect',-1,1)

    def test_features(self):
        lp = dict(TRUE=-1., FALSE=-1., UNKNOWN=-5.)
        self.assertEqual(direct(lp),U)
        self.assertEqual(margins(lp),[0.,-4.])
        raw = base64.b64encode(np.array([1.,2.],dtype='<f4').tobytes())
        self.assertEqual(decode_vector(raw,2).tolist(),[1.,2.])
        with self.assertRaises(ValueError):
            decode_vector(raw,3)

    def test_external_fit(self):
        z = np.asarray([1. if v==T else -1. for v in self.goal])
        for width in (1,64):
            x = {'b': np.tile(z[:,None], (1,width))}
            oof,folds,m = out_of_fold(x,self.ids,self.panels,self.goal)
            self.assertTrue((np.sign(oof)==z).all())
            self.assertEqual(set(folds.tolist()),set(range(5)))
            self.assertTrue((np.sign(predict(x,m))==z).all())
            single = predict({'b':x['b'][:1]},m)
            self.assertEqual(single[0],predict(x,m)[0])
            with self.assertRaises(ValueError):
                predict({'c':x['b']},m)

    def test_policy_selection(self):
        base = dict(correct=70,n=100,strict=6,missed=19,fp=6,supported=50,refuted=50,seconds=1.)
        better = dict(base,correct=81,strict=5,missed=7)
        self.assertTrue(target(better,base))
        self.assertFalse(target(dict(better,correct=80),base))
        a = dict(av=base,liar=base)
        b = dict(av=better,liar=better)
        c = dict(av=better,liar=dict(better,fp=7))
        self.assertTrue(eligible(b,a))
        self.assertFalse(eligible(c,a))
        self.assertIsNone(pick(dict(D=a,C=c)))
        self.assertEqual(pick(dict(D=a,C=c,B=b)),'B')
        self.assertTrue(set(recipes(FIRST))<=set(recipes(LARGER)))
        self.assertEqual(calls({'direct':'D1'}),['D'])


if __name__ == '__main__':
    unittest.main()
