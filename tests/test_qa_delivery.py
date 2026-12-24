"""Local inference, portable summaries and browser escaping with fabricated data only."""
import base64
import unittest

import numpy as np

from direct_study.common import F,T,U
from direct_study.learner import train
from direct_study.readings import controls
from qa_study.dashboard import pack,render
from qa_study.local_files import page
from qa_study.outcomes import comparison
from qa_study.predict import expand,matrices,respond
from qa_study.release import csv_rows
from qa_study.rules import features


class QualityDelivery(unittest.TestCase):
    def test_empty_signal_in_cli(self):
        samples = [dict(id=f'q-{i}',evidence=[dict(question='q',answer='a')]) for i in range(6)]
        truth = [T,F]*3
        prior = [{'id':r['id'],'verdict':U} for r in samples]
        nli = [dict(id=r['id'],scores=[0.]*7,deferred=0) for r in samples]
        results = []
        expanded = expand(samples,True)
        self.assertTrue(all(not r['evidence'] for r in expanded[6:]))
        self.assertTrue(all(r['evidence'] for r in samples))
        for i,r in enumerate(expanded):
            amp = (-1 if i%2 else 1)*(1 if i<6 else -1)
            vector = base64.b64encode(np.array([amp,-amp],dtype='<f4')).decode()
            data = dict(vector=vector,scores=[amp,0.])
            results.append(dict(id=r['id'],Q4=data,R4=data))
        full = matrices(results[:6],2,nli)
        gap = features(full,matrices(results[6:],2),'E')
        original,delta = [train(x,['qa']*6,truth) for x in [full,gap]]
        old = dict(model=original)
        feeds = dict(newer=results,baseline=prior,NLI=nli)
        cfg = dict(winner='CE',model=dict(E=delta))
        values = respond(samples,feeds,old,cfg)
        self.assertEqual([v['C'] for v in values],truth)
        self.assertEqual([v['H'] for v in values],truth)
        feeds['newer'] = results[:6]
        with self.assertRaises(ValueError):
            respond(samples,feeds,old,cfg)
        current = respond(samples,feeds,old,dict(winner=None,model={}))
        self.assertNotIn('H',current[0])

    def test_no_markup_from_input(self):
        sample = dict(controls()[0],text='</script><script>dangerous()</script>',id='J001',batch=0)
        html = page([sample],'A')
        self.assertNotIn(sample['text'].encode(),html)
        self.assertIn('新闻问答'.encode(),html)
        self.assertNotIn(b'LIAR-PLUS',html)
        self.assertNotIn(sample['text'].encode(),render(dict(s=sample['text'])))

    def test_panel_arithmetic(self):
        rows = [dict(case=f'{i:016x}',truth=t,D=U,C=p,sources=[i],speaker=None,
                     panel='main',split='train',evidence_n=1)
                for i,(t,p) in enumerate([(T,T),(T,F),(F,T),(F,F)])]
        scores = dict(C_vs_D=comparison(rows,'D','C'))
        group = pack('qa',rows,scores)
        self.assertEqual(group['comparisons']['C_vs_D']['new']['strict'],1)
        values = csv_rows(rows,None)
        self.assertEqual([v['C_strict_new'] for v in values],[0,0,1,0])
        rows[2]['C'] = F
        with self.assertRaisesRegex(ValueError,'risk'):
            pack('qa',rows,scores)
