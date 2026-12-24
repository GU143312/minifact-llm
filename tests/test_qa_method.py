"""Verify the empty-list intervention and prespecified controls without loading a model."""
import base64
from copy import deepcopy
import json
import unittest

import numpy as np

from direct_study.readings import TOKENS,controls,prompt
from qa_study.empty import assembled,sequence,without_reference
from qa_study.rules import (CANDIDATES,CORE,F,T,U,ablated,choose,combine,dev_metrics,
                            features,prediction)


def data():
    return [dict(stage=panel,truth=T if i%2 else F,D=U,C=(1. if i%2 else -1.),W=(1. if i%2 else -1.),
                 E=(-1. if i%2 else 1.),B=0.) for panel,n in [('oof',200),('dev',56)] for i in range(n)]


class ReferenceEffect(unittest.TestCase):
    def test_content_only(self):
        sample = controls()
        original = deepcopy(sample)
        for k,key in [('Q4','evidence'),('R4','reference')]:
            same = prompt(sample[0],k)
            body = json.loads(same[1]['content'])
            self.assertTrue(body[key])
            body[key] = []
            blank = without_reference(sample[0],k)
            self.assertEqual(json.loads(blank[1]['content']),body)
            self.assertEqual(blank[0],same[0])
            self.assertEqual(blank,without_reference(sample[1],k))
            changed = {**sample[0],'text':'New claim.'}
            self.assertNotEqual(blank,without_reference(changed,k))
        self.assertEqual(sample,original)
        with self.assertRaises(ValueError):
            sequence(sample)
        with self.assertRaises(ValueError):
            sequence([dict(id='case')]*2)

    def test_features_keep_unmodified_nli(self):
        vec = np.array([1.,2.,-1.],dtype='<f4')
        row = dict(lp=dict(zip(TOKENS,[-1.,-4.,-7.])),hidden_f32=base64.b64encode(vec).decode())
        missing = assembled({k:[row] for k in CORE},dim=3)
        full = dict(scores=np.ones((1,11)),Q4=vec[None,:].copy(),R4=-vec[None,:])
        before = deepcopy(full)
        gap = features(full,missing,'E')
        np.testing.assert_array_equal(gap['Q4'],np.zeros((1,3)))
        np.testing.assert_array_equal(gap['R4'],-2*vec[None,:])
        np.testing.assert_array_equal(gap['scores'],np.array([[-2.,7.,-2.,7.]+[1.]*7]))
        np.testing.assert_array_equal(full['scores'],before['scores'])
        self.assertIs(features(full,missing,'B'),missing)
        self.assertIs(features(full,missing,'W'),full)
        with self.assertRaises(ValueError):
            features(full,None,'E')

    def test_mix_and_thresholds(self):
        z = dict(W=[.2,-.05,.21],E=[.4,-.03,.21],C=[0.,.2,.18],B=[.1,0.,-1.])
        d = [F,T,U]
        self.assertEqual(prediction('W',z,d),[F,F,T])
        self.assertEqual(prediction('B',z,d),[T,U,F])
        self.assertEqual(prediction('WE',z,d),[T,T,T])
        self.assertEqual(prediction('CE',z,d),[F,T,U])
        self.assertFalse(ablated('W'))
        self.assertTrue(ablated('CE'))
        with self.assertRaises(ValueError):
            combine('CE',dict(C=z['C']))
        with self.assertRaises(ValueError):
            combine('E',dict(E=[float('nan')]))

    def test_screen(self):
        scores = dev_metrics(data())
        self.assertEqual(scores['oof']['W']['correct'],200)
        self.assertEqual(scores['dev']['B']['abstain'],56)
        self.assertEqual(choose(scores),dict(winner='W',qualified=['W']))
        for method in CANDIDATES:
            scores['dev'][method] = dict(scores['dev']['W'],strict=1)
        self.assertEqual(choose(scores),dict(winner=None,qualified=[]))
        with self.assertRaises(ValueError):
            dev_metrics(data()[:-1])
        bad = data()
        bad[0]['tag'] = 'not allowed'
        with self.assertRaises(ValueError):
            dev_metrics(bad)
