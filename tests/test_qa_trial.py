"""Synthetic QA signals, file boundaries, pairing, grouping and reader review validation."""
import unittest
from unittest.mock import patch
import numpy as np

from direct_study.common import F,T,U
from direct_study.learner import train
from qa_study.outcomes import events,report,verify_rows
from qa_study.review import parse
from qa_study.rules import features
from qa_study.score import link
from qa_study.trial import predictions
from transfer_study.signals import Matrix


def ledger(name=None):
    rows = []
    for i in range(279):
        y = T if i<67 else F
        answer = dict(relation='support' if y==T else 'refute',cue=False) if i<30 or 67<=i<97 else None
        row = dict(case=f'{i:016x}',D=U,C=y,D_label_lp=None,truth=y,c_score=1. if y==T else -1.,
                   evidence_n=1,split='dev' if i in (0,67) else 'train',sources=[i//3],
                   speaker=None,panel='main' if i<134 else 'extra',deferred=0,reading=answer,
                   costs=dict(D=dict(tokens=10,calls=1,seconds=.05),C=dict(tokens=50,calls=4,seconds=.4)))
        if name:
            row.update(H=y,h_score=row['c_score'])
            row['costs']['H'] = dict(row['costs']['C']) if name=='W' else dict(tokens=75,calls=6,seconds=.9)
        rows.append(row)
    return rows


class TestTrial(unittest.TestCase):
    def test_single_frozen_choice(self):
        m = Matrix([dict(id=str(i)) for i in range(6)])
        sign = [1.,-1.]*3
        y = [T,F]*3
        m.values['D'] = [dict(pred=U,label_lp=None) for _ in y]
        m.values['NLI'] = [dict(scores=[0.]*7,deferred=0) for _ in y]
        for sig in ('Q4','R4'):
            m.values[sig] = [dict(scores=[s,0.]) for s in sign]
            m.hidden[sig] = np.array([[s,s*2] for s in sign])
        for values in m.values.values():
            for v in values:
                v.update(seconds=.1,tokens=66,calls=1)
        full = m.blocks('old')
        empty = dict(Q4=-m.hidden['Q4'],R4=-m.hidden['R4'],scores=np.zeros((6,4)))
        base = train(full,['av']*6,y)
        gap = train(features(full,empty,'E'),['av']*6,y)
        ref = dict(plan=dict(decision=dict(policy='fallback',lower=-.05,upper=.20)),model=base)
        for name in (None,'W','E','WE','CE'):
            model = {k:base if k=='W' else gap for k in name or '' if k!='C'}
            extra = [dict(seconds=.25,tokens=60,calls=2) for _ in y] if 'E' in model else None
            cfg = dict(winner=name,model=model)
            rows = predictions(m,cfg,empty if extra else None,extra,ref)
            self.assertEqual([r['C'] for r in rows],y)
            if name:
                self.assertEqual([r['H'] for r in rows],y)
                self.assertEqual(rows[0]['costs']['H']['calls'],6 if extra else 4)
            else:
                self.assertNotIn('H',rows[0])
        with self.assertRaises(ValueError):
            predictions(m,cfg,None,None,ref)

    def test_components(self):
        z = events([dict(sources=g) for g in [[1],[3,2],[4],[2,1]]])
        self.assertEqual(z[0],z[1])
        self.assertEqual(z[0],z[3])
        self.assertNotEqual(z[0],z[2])

    def test_all_denominators(self):
        rows = ledger('W')
        data = report(rows,'W')
        self.assertEqual(data['main']['C_vs_D']['pair']['wins'],134)
        self.assertEqual(data['main']['H_vs_C']['pair']['wins'],0)
        self.assertEqual(data['review']['n'],60)
        self.assertEqual(data['review']['agreement']['matches'],60)
        self.assertFalse(data['numeric']['C'])
        self.assertEqual(data['all_negative']['H_vs_D']['pair']['risk_changes']['missed']['removed'],212)
        self.assertNotIn('correct',data['extra']['H_vs_D']['after'])
        self.assertEqual(len(verify_rows(ledger(),None)['extra']),145)
        self.assertEqual(len(verify_rows(ledger('CE'),'CE')['main']),134)

    def test_reject_drift(self):
        for key,value in [('c_score',-2.),('reading',None),('speaker','text'),('raw','content'),
                          ('case','not anonymous'),('sources',['abc']),('truth',F),('D',T)]:
            rows = ledger()
            rows[0][key] = value
            with self.assertRaises(ValueError):
                verify_rows(rows,None)
        with self.assertRaises(ValueError):
            verify_rows(ledger('E'),'W')
        with self.assertRaises(ValueError):
            verify_rows(ledger('W'),'WE')

    def test_citations(self):
        rows = [dict(id='J001',evidence=[1,2,3])]
        ok = 'J001\tR\t1,3\t0\tThey disagree.'
        self.assertEqual(parse([ok],rows)['J001']['evidence'],['1','3'])
        for pattern in ('1,1','0','4','-',''):
            with self.assertRaises(ValueError):
                parse([ok.replace('1,3',pattern)],rows)
        with self.assertRaises(ValueError):
            parse([ok,ok],rows)

    def test_no_key_access_before_reader(self):
        with patch('qa_study.score.sealed',return_value='prediction'), \
                patch('qa_study.score.freeze',side_effect=ValueError('not read')), \
                patch('qa_study.score.read') as reader:
            with self.assertRaisesRegex(ValueError,'not read'):
                link()
            reader.assert_not_called()
