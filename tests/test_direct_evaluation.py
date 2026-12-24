"""Acceptance and sealed-stage tests with fabricated signals, independent of local weights."""
import importlib.util
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from direct_study.common import T, F, U, object_sha, put

NUMPY = importlib.util.find_spec('numpy') is not None
if NUMPY:
    import numpy as np
    from direct_study.contest import (FIRST, LARGER, assess, calls, infer, learn, pick, recipes)
    from direct_study.features import Bank
    from direct_study.finalize import key_for
    from direct_study.metrics import bound, compare, negative_pair
    from direct_study.entailment import features, pairs
    from direct_study.common import QUESTION


@unittest.skipUnless(NUMPY,'numerical tests require NumPy')
class ScoringTest(unittest.TestCase):
    def test_negative_only(self):
        v = compare([F]*4,[F,U,T,F],[F,F,U,F],[1,2,3,3])
        self.assertNotIn('correct',v['D'])
        self.assertNotIn('accuracy',v['pair']['delta_ci95'])
        self.assertNotIn('fp',v['candidate'])
        self.assertEqual(v['pair']['groups'],3)
        self.assertEqual(v['candidate']['strict'],0)
        self.assertEqual(v['candidate']['missed'],1)
        self.assertEqual(v['pair']['risk_changes']['strict']['removed'],1)
        self.assertTrue(v['pair']['risk_changes']['strict']['net_upper95_iid']>0)
        self.assertFalse(v['all_numerical'])

    def test_no_swapping_no_bound_proof(self):
        old = [T]*95+[F]*5+[F]*95+[T]*5
        v = compare([T]*100+[F]*100,old,old)
        self.assertTrue(v['checks']['strict_not_higher'])
        self.assertFalse(v['checks']['strict_uncertainty'])
        self.assertFalse(v['checks']['positive_lower_bound'])
        self.assertAlmostEqual(bound(0,0,100),1-.025**.01)
        self.assertLess(bound(0,60,100),0.)
        with self.assertRaises(ValueError):
            bound(2,3,4)

    def test_abstention_is_an_error(self):
        v = compare([T,T,F,F],[U,T,T,U],[F,T,F,U])
        self.assertEqual(v['D']['correct'],1)
        self.assertEqual(v['candidate']['correct'],2)
        self.assertEqual(v['pair']['losses'],0)
        self.assertEqual(v['pair']['wins'],1)
        self.assertEqual(v['pair']['risk_changes']['fp']['new'],1)
        self.assertEqual(v['pair']['risk_changes']['strict']['removed'],1)
        self.assertEqual(v['pair']['risk_changes']['missed']['removed'],1)
        self.assertFalse(v['checks']['false_positive_le25'])

    def test_pointwise_claim_falsified_by_positive_switch(self):
        with self.assertRaises(ValueError):
            compare([T,F],[U,F],[T,F],only_false=True)
        self.assertTrue(compare([T,F],[T,U],[T,F],only_false=True)['checks']['strict_uncertainty'])

    def test_paired_shifts_cancel(self):
        a = [T]*10 + [F,T,U,F]
        b = [T]*10 + [T,U,F,F]
        c = compare([T]*10+[F]*4,a,b)['pair']
        for name in ('strict','missed'):
            self.assertEqual([c['risk_changes'][name][k] for k in ('net','new','removed')],[0,1,1])
        self.assertEqual(c['mcnemar_p_iid'],1.)

    def test_overlong_nli(self):
        row = dict(text='The museum is closed.',
                   evidence=[dict(question=QUESTION,answer='It is closed.')])
        self.assertEqual(pairs(row),[('It is closed.',row['text'])])
        unavailable = dict(model_forward_executed=False,elapsed_seconds=0.)
        one = dict(model_forward_executed=True,elapsed_seconds=.1,label_names=['entailment','neutral','contradiction'],
                   uncalibrated_class_probabilities=[.1,.2,.7],input_token_count=33)
        rec = features([unavailable,one])
        self.assertTrue(rec['missing_joint'])
        self.assertFalse(rec['unavailable'])
        self.assertEqual(rec['deferred'],1)
        self.assertEqual(rec['maximum'],[.1,.7,.2])
        self.assertTrue(features([unavailable])['unavailable'])

    def test_needs_both_predictions(self):
        with TemporaryDirectory() as tmp,patch('direct_study.finalize.BASE',Path(tmp)):
            folder = Path(tmp)
            rows = [dict(id='a',text='blue')]
            c = put(folder/'choice.json',dict(method='a'))
            key = [dict(id='a',verdict=T,panel='av',input_sha256=object_sha(rows[0]))]
            key_hash = put(folder/'bridge.answers.json',key)
            put(folder/'manifest.json',dict(stages=dict(bridge=dict(
                n=1,order=object_sha(['a']),answers=key_hash,strata={'av':{T:1}}))))
            h = put(folder/'bridge.predictions.json',rows)
            other = put(folder/'independent.predictions.json',[])
            put(folder/'predictions.lock.json',dict(choice=c,predictions=dict(bridge=h,independent=other)))
            self.assertEqual(key_for('bridge',rows,folder,folder),key)
            with self.assertRaises(ValueError):
                key_for('bridge',[dict(id='a',text='yellow')],folder,folder)
            (folder/'independent.predictions.json').write_text('[1]',encoding='utf8')
            with self.assertRaises(ValueError):
                key_for('bridge',rows,folder,folder)
            with self.assertRaises(ValueError):
                key_for('reserve',rows,folder,folder)


@unittest.skipUnless(NUMPY,'numerical tests require NumPy')
class PipelineTest(unittest.TestCase):
    def test_candidate_fit_and_order(self):
        bank = object.__new__(Bank)
        bank.ids = [str(i) for i in range(40)]
        bank.signals = list(FIRST)
        bank.hidden = {}
        bank.values = {}
        y = [T,F]*20
        panels = ['av']*20+['liar']*20
        for j,s in enumerate(FIRST):
            bank.values[s] = [dict(pred=U if s=='D' else g,one=U,
                                   scores=[1. if g==T else -1., .1*i],calls=1,seconds=.1+j,
                                   generated=0,tokens=10,peak_bytes=1)
                              for i,g in enumerate(y)]
            if s not in ('D','NLI'):
                bank.hidden[s] = np.array([[1.,float(g==T)] for g in y])
        fit = learn(bank,recipes(FIRST),panels,y)
        reg = fit['registry']
        values = {k:infer(bank,v,fit['models'].get(v.get('estimator'))) for k,v in reg.items()}
        self.assertEqual(len(values),78)
        table = assess(bank,reg,values,panels,y)
        winner = pick(table)
        self.assertIsNotNone(winner)
        self.assertEqual(values[winner],y)
        self.assertEqual(len(calls(reg[winner])),1)
        self.assertEqual(table[winner]['av']['correct'],20)


if __name__ == '__main__':
    unittest.main()
