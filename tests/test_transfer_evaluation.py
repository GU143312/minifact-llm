"""Synthetic rows only. Covers abstentions, directional pairs, clocks and release content."""
from collections import Counter
import copy
import unittest
from unittest.mock import patch

from direct_study.common import T,F,U,QUESTION
from direct_study.external import narrative
from transfer_study.panels import package,sample
from transfer_study.outcomes import decisions,news_group,paired_ci,paired_view,report,split_actions
from transfer_study.review import parse,rows_for_review
from transfer_study.score import deidentify
from transfer_study.trial import sealed

SPEC = dict(needs=['D','NLI','P','X'],decision=dict(rule='raise',lo=0.,hi=.1))


def fake():
    parts = dict(time=[],risk=[],reversal=[],absence=[])

    def item(i,y,name,title,kind):
        which = 'media' if i%2 else 'other'
        r = narrative(title+y,'fixture',y,title,['material-'+y],medium=which,year=2020,
                      event=title,revision=title,kind=kind,change={},title=title)
        if name in ('time','risk'):
            r['context'] = dict(speaker='someone'+str(i%9),claim_date='2020-09-12')
            r['text'] += y
        parts[name].append(r)

    for n,k in [('time',190),('reversal',200),('absence',100),('risk',400)]:
        for i in range(k):
            for y in ([F] if n=='risk' else [T,U if n=='absence' else F]):
                item(i,y,n,n+str(i),'missing' if n=='absence' else ('other' if i<100 else 'numeric'))
    rows,keys = package(parts)
    by = {r['id']:r['verdict'] for r in keys}
    chosen = sample(keys)
    notes = {x:dict(relation='insufficient',cue=False,reason='private-reason') for x in chosen}
    pred = []
    for i,row in enumerate(rows):
        sid = row['id']
        d = [F,T,U][i%3]
        y = by[sid]
        v = F if y==F or i%12==0 else T
        k = -.91 if v==F else .91
        pred.append(dict(id=sid,D=d,C=v,S=v,directional=dict(P=T,X=F),s_score=k,c_score=k,D_label_lp=-.1,
                         costs={m:dict(tokens=32,calls=1,seconds=.2) for m in ('D','C','S')},deferred=0))
    return rows,keys,chosen,notes,pred


class TransferScore(unittest.TestCase):
    def test_missing_review_locked(self):
        with patch('transfer_study.trial.registration',return_value='sealed'), \
             patch('transfer_study.trial.read',return_value={'registration':'different'}):
            with self.assertRaises(Exception):
                sealed()

    def test_paired(self):
        def v(group,y,d,c,s):
            return dict(event=group,kind='numeric',truth=y,D=d,C=c,S=s)
        rows = [v(1,T,T,T,T),v(1,F,T,F,F),v(2,F,F,U,F),v(2,T,T,T,F)]
        summary = paired_view(rows,F)
        self.assertEqual(summary['methods']['C']['both'],1)
        self.assertEqual(summary['methods']['C']['changed_unknown'],1)
        self.assertEqual(summary['comparisons']['S_vs_D']['wins'],1)
        self.assertEqual(summary['comparisons']['S_vs_D']['losses'],1)
        with self.assertRaises(Exception):
            paired_view(rows[:-1],F)
        with self.assertRaises(Exception):
            paired_view(rows,U)
        self.assertEqual(paired_ci([1,1],['a','b'],200),[1.,1.])

    def test_deferral(self):
        rows = [dict(event=1,kind='missing',truth=T,D=T,C=U,S=T),
                dict(event=1,kind='missing',truth=U,D=None,C=U,S=U)]
        results = paired_view(rows,U)['methods']
        self.assertEqual([results[m]['both'] for m in ('D','C','S')],[0,0,1])
        self.assertEqual(results['D']['changed_invalid'],1)
        changed = split_actions([dict(D=u,S=v,truth=F) for u,v in
                                  [(U,T),(T,F),(F,T),(F,F),(F,None),(T,T)]],'D','S')
        self.assertEqual(changed['strict_unchanged'],1)
        self.assertEqual(changed['strict_from_deferred'],1)
        self.assertEqual(changed['strict_from_caught'],1)
        self.assertEqual(changed['lost_deferred'],1)

    def test_end_to_end(self):
        rows,keys,ids,notes,stored = fake()
        public = deidentify(rows,keys,stored,notes)
        for private in (rows[0]['id'],'private-reason','material-','someone','2020-09-12','fixture'):
            self.assertNotIn(private,str(public))
        result = report(public,SPEC)
        self.assertTrue('correct' not in result['risk']['C_vs_D']['after'])
        self.assertTrue('fp' not in result['risk']['S_vs_C']['after'])
        self.assertEqual(result['time']['S_vs_D']['sensitivity']['event']['n_groups'],190)
        self.assertEqual(result['time']['C_vs_D']['sensitivity']['speaker']['n_groups'],9)
        self.assertEqual(result['reversal']['n'],200)
        self.assertEqual(result['absence']['methods']['S']['both'],0)
        self.assertEqual(result['review']['time']['n'],60)
        self.assertEqual(result['resources']['risk']['costs']['C']['calls'],400)
        with self.assertRaises(Exception):
            deidentify(rows,keys,stored[::-1],notes)
        with self.assertRaises(Exception):
            deidentify(rows,keys,[dict(stored[0],leak='name'),*stored[1:]],notes)
        altered = copy.deepcopy(public)
        altered[0]['s_score'] *= -1
        with self.assertRaises(Exception):
            decisions(altered,SPEC)
        with self.assertRaises(Exception):
            report(public[1:],SPEC)
        altered = copy.deepcopy(public)
        next(k for k in altered if k['panel']=='time')['year']=2021
        with self.assertRaises(Exception):
            report(altered,SPEC)

    def test_review(self):
        rows,_,ids,_,_ = fake()
        items,mapping = rows_for_review(rows,ids)
        self.assertEqual(set(mapping.values()),set(ids))
        self.assertTrue(all(not k['evidence'][0]['question'] for k in items))
        self.assertEqual(Counter(r['batch'] for r in items),{0:60,1:40})
        lines = [k+'\tI\t-\t0\tneeds a date' for k in mapping]
        self.assertEqual(len(parse(lines,items)),100)
        for ex in [lines[:-1],lines+lines[:1],['M001\tS\t-\t0\tbad reference',*lines[1:]]]:
            with self.assertRaises(Exception):
                parse(ex,items)
