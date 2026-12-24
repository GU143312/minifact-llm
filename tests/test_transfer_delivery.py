"""Deterministic storage, anonymous reconstruction and offline predictor tests."""
import base64
import csv
import json
from pathlib import Path
import tempfile
import unittest
import numpy as np

from direct_study.common import F,T,U,object_sha
from direct_study.features import margins
from direct_study.learner import train
from direct_study.readings import TOKENS
from transfer_study.dashboard import render
from transfer_study.local_files import local_archive
from transfer_study.mismatch import summarize
from transfer_study.predict import score
from transfer_study.release import compact,safe,public_csv,csv_check,write_once


class LocalResponse(unittest.TestCase):
    def test_inference_path(self):
        ids = ['ab','cd','ef','gh']
        rows = [dict(id=k) for k in ids]
        vals = [[-.2,-3.,-7.],[-4.,-.2,-6.],[-.3,-3.,-8.],[-4.,-.25,-5.]]
        goal = [T,F,T,F]
        lp = [dict(zip(TOKENS,v)) for v in vals]
        vectors = np.asarray([[1.,-.5],[-1.,.5],[1.,.1],[-1.,-.1]],dtype='<f4')
        output = dict(baseline=[dict(id=s,verdict=U) for s in ids],
                      NLI=[dict(id=s,scores=[0.]*7,deferred=0) for s in ids],newer=[])
        for i,sid in enumerate(ids):
            r = dict(id=sid)
            for key in ['Q4','R4','P','X']:
                val = lp[i]
                if key=='X':
                    val = dict(TRUE=val['FALSE'],FALSE=val['TRUE'],UNKNOWN=val['UNKNOWN'])
                r[key] = dict(lp=val,hidden_f32=base64.b64encode(vectors[i]).decode())
            output['newer'].append(r)

        def model(a,b):
            dense = np.asarray([margins(r[a]['lp'])+margins(r[b]['lp'])+[0.]*7 for r in output['newer']])
            return train({'scores':dense,a:vectors.astype(float),b:vectors.astype(float)},['panel']*4,goal)

        old = dict(plan=dict(decision=dict(policy='fallback',lower=-.05,upper=.20)),model=model('Q4','R4'))
        chosen = dict(needs=['P','X','D','NLI'],group='direction',decision=dict(rule='raise',lo=0.,hi=.1),
                      model=model('P','X'))
        answers = score(rows,output,old,chosen,dim=2)
        self.assertEqual([r['previous'] for r in answers],goal)
        self.assertEqual([r['challenger'] for r in answers],goal)
        self.assertEqual([r['conflict_question'] for r in answers],[F,T,F,T])
        output['baseline'].reverse()
        with self.assertRaises(ValueError):
            score(rows,output,old,chosen,dim=2)

    def test_swaps(self):
        counts = summarize(['a','b','d','e'],dict(a='b',b='a',d='e',e='d'),
                           ['liar']*2+['av']*2,[T,F,F,T],dict(S=[U,T,F,None]))
        self.assertEqual(counts['S']['liar']['follow_donor'],1)
        self.assertEqual(counts['S']['av']['follow_source'],1)
        self.assertEqual(counts['S']['av']['invalid'],1)
        self.assertEqual(counts['S']['liar']['unknown'],1)

    def test_public_format(self):
        r = dict(case='beadbeadbeadbead',event='a'*16,panel='time',truth=T,D=F,C=T,S=T,
                 year=2022,speaker=4,medium='other',kind='news',reading=dict(relation='support',cue=False),
                 c_score=.9,s_score=.9,directional={},D_label_lp=-.1,deferred=0,
                 costs={s:dict(seconds=.1,tokens=50,calls=1) for s in ['D','C','S']})
        safe(r)
        with self.assertRaises(ValueError):
            safe(dict(r,reading=dict(relation='support',cue=False,notes='private')))
        with self.assertRaises(ValueError):
            safe(dict(r,context={}))
        with self.assertRaises(ValueError):
            safe(dict(r,speaker='Not anonymous'))
        self.assertEqual(object_sha([r]),object_sha(json.loads(compact([r]))))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = root/'x.csv'
            values = public_csv([r])
            with f.open('w',encoding='utf8',newline='') as stream:
                w = csv.DictWriter(stream,fieldnames=list(values[0]))
                w.writeheader()
                w.writerows(values)
            csv_check(f,values)
            altered = public_csv([dict(r,S=F)])
            with self.assertRaises(ValueError):
                csv_check(f,altered)
            write_once(root/'cases.json',compact([r]))
            with self.assertRaises(ValueError):
                write_once(root/'cases.json',b'new')
            path = root/'test.zip'
            local_archive(path,{'info.txt':b'demo'})
            with self.assertRaises(ValueError):
                local_archive(path,{'info.txt':b'changed'})
        scores = {k:{} for k in ('time','risk','reversal','absence','resources','by_change')}
        text = render([dict(r,case='</script><img>')],scores)
        self.assertNotIn(b'</script><img>',text)
