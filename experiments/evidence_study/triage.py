"""Cross-tabulate the two kinds of news error by the original independent reading field.

The join is descriptive. A focus is one primary verification question per item.
Do not count changed inputs or different adjudications as additional articles.
"""
from argparse import ArgumentParser
from collections import Counter

from direct_study.common import F,T,U,read,require
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC

METRICS = PUBLIC/'triage_metrics.json'
LABELS = {T:'T',F:'F',U:'U',None:'invalid'}
POINTS = ('N','U','Y')


def index(name,n):
    data = read(PUBLIC/(name+'_cases.json'))
    records = {r['case']:r for r in data}
    require(len(data)==len(records)==n,'Wrong case frame for '+name)
    return records


def frame():
    previous = index('diagnostic',1094)
    current = {k:r for k,r in index('news',700).items() if r['panel']=='main'}
    points = index('reading',400)
    extended = index('supplement',700)
    parts = index('piece',766)
    require(set(current)==set(points) and not set(previous)&set(points)
            and set(current)<=set(extended),'News panels do not align')
    out = {}
    for group,src in [('old',previous),('new',current)]:
        for k,source in src.items():
            methods = source if group=='old' else source['results']
            d,c,truth = methods['D'],methods['C'],source['truth']
            if (truth,c) not in ((T,F),(F,T)):
                continue
            part = parts[k]
            r,focus = ((source['relation'],source['focus']) if group=='old'
                       else (points[k]['before'],points[k]['point']))
            require(part['truth']==truth and part['relation']==r and r in {'S','R','I','A'}
                    and focus in {'N','U','Y','G','Q','C','L','E','D'}
                    and part['results']['C']['raw']==c and part['results']['D']['raw']==d,
                    'Original reading or model changed')
            item = dict(group=group,truth=truth,d=d,c=c,relation=r,focus=focus,pieces=part['results']['C'])
            if group=='new':
                extra = extended[k]
                require(extra['panel']=='main' and extra['truth']==truth and extra['outputs']['C']['raw']==c,
                        'Supplement mismatches original')
                item.update(extended=extra['outputs']['C']['full'],available=extra['n']>0,after=points[k]['after'])
            out[k] = item
    return out


def labels(values):
    counts = Counter(values)
    require(set(counts)<=set(LABELS),'Unrecognized prediction')
    return {label:counts[k] for k,label in LABELS.items()}


def summary(rows,group,truth):
    aligned = 'S' if truth==T else 'R'
    evidence = Counter(r['relation'] for r in rows)
    agreed = [r for r in rows if r['relation']==aligned]
    base = labels(r['d'] for r in rows)
    require(sum(evidence.values())==len(rows) and set(evidence)<=set('SRIA')
            and all(r['truth']==truth and r['group']==group and r['c']==(F if truth==T else T) for r in rows),
            'Invalid denominator')
    out = dict(n=len(rows),relation={k:evidence[k] for k in 'SRIA'},D=base,
               aligned=len(agreed),d_correct=sum(r['d']==truth for r in rows),
               same_both=sum(r['d']==r['c'] for r in rows),
               aligned_d_correct=sum(r['d']==truth for r in agreed),
               aligned_cited_correct=sum(r['pieces']['cited']==truth for r in agreed),
               swap=labels(r['pieces']['swap'] for r in rows),empty=labels(r['pieces']['empty'] for r in rows))
    if group=='new':
        out['supplement'] = dict(available=sum(r['available'] for r in rows),
            outcomes=labels(r['extended'] for r in rows),correct=sum(r['extended']==truth for r in rows),
            aligned=sum(r['after']==aligned for r in rows),
            aligned_correct=sum(r['extended']==truth and r['after']==aligned for r in rows))
    return out


def assemble():
    data = frame()
    output = {}
    for group,expected in [('old',(101,60)),('new',(79,30))]:
        results = {}
        for label,truth,n in zip(('rejected','approved'),(T,F),expected):
            rows = [r for r in data.values() if r['group']==group and r['truth']==truth]
            require(len(rows)==n,'Wrong error count')
            sets = {'all':rows,'numeric':[r for r in rows if r['focus'] in POINTS],
                    'other':[r for r in rows if r['focus'] not in POINTS]}
            sets.update({k:[r for r in rows if r['focus']==k] for k in POINTS})
            results[label] = {k:summary(v,group,truth) for k,v in sets.items()}
        output[group] = results
    return dict(kind='retrospective_already_scored',human=0,groups=output)


def run(create=False):
    return same(METRICS,assemble(),create)


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['build','public'])
    print(run(p.parse_args().mode=='build'))
