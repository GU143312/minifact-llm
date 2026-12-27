"""Describe only decisions that were actually made. No new thresholds or simulated outcomes."""
import argparse
from collections import Counter
from datetime import datetime

from direct_study.common import F,T,U,put,read,require,sha
from qa_study.base import REPORT

LEDGER = REPORT/'decisions.json'


def source(row,k):
    z = row[k.lower()+'_score']
    if -.05<z<=.20:
        require(row[k]==row['D'],'Unexpected fallback')
        return 'direct'
    require((z<=-.05 and row[k]==F) or (z>.20 and row[k]==T),'Unexpected score decision')
    return 'classifier'


def describe(rows):
    methods = {}
    for k in ('C','H'):
        by = {}
        for way in ('direct','classifier'):
            group = [r for r in rows if source(r,k)==way]
            effect = {}
            for truth in (T,F):
                g = [r for r in group if r['truth']==truth]
                if not g:
                    continue
                effect[truth] = dict(n=len(g),correct=sum(r[k]==truth for r in g),
                                     abstain=sum(r[k]==U for r in g),
                                     answers=Counter(r[k] or 'INVALID' for r in g))
            by[way] = effect
        methods[k] = by
    new = [dict(case=r['case'],D=r['D'],C=r['C'],H=r['H'],origin_C=source(r,'C'),origin_H=source(r,'H'))
           for r in rows if r['truth']==F and r['C']!=T and r['H']==T]
    missed = [r for r in rows if r['truth']==T and r['C']!=T]
    reading = Counter(r['reading']['relation'] if r['reading'] else 'unread' for r in missed)
    return dict(n=len(rows),methods=methods,new_false_approvals=new,missed_supported_reading=reading)


def actual():
    results = read(REPORT/'results.json')
    rows = read(LEDGER)
    require(results['method']=='W' and results['primary']=='C_vs_D','Wrong comparison')
    groups = {}
    for key in ('main','extra'):
        sub = [r for r in rows if r['panel']==key]
        detail = describe(sub)
        formal = results['scores'][key]
        for k,paths in detail['methods'].items():
            ref = formal[k+'_vs_D']['after']
            require(sum(x['n'] for v in paths.values() for x in v.values())==ref['n']==len(sub) and
                    sum(v.get(F,{}).get('answers',{}).get(T,0) for v in paths.values())==ref['strict'],
                    'Paths inconsistent with results')
        require(len(detail['new_false_approvals'])==formal['H_vs_C']['pair']['risk_changes']['strict']['new'],
                'Approval discrepancy')
        groups[key] = detail
    return dict(ledger=sha(LEDGER),selection=False,exploratory=True,groups=groups)


def check(write=False):
    value = actual()
    p = REPORT/'routes.json'
    if write:
        put(p,value)
    require(value==read(p),'Route summary drift')
    require(datetime.fromisoformat(read(REPORT/'results.json')['utc'])<
            datetime.fromisoformat(read(REPORT/'fallback_plan.json')['utc']),
            'Report must distinguish the later development analysis from the formal evaluation')


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=['write','replay'])
    check(p.parse_args().mode=='write')
    print('Confirmed origin of C and H judgments')
