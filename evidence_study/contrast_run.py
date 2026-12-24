"""Paired counterfactual controls, not a natural-language benchmark."""
from argparse import ArgumentParser
from collections import Counter,defaultdict

import numpy as np

from direct_study.boundary import stamp
from direct_study.common import F,T,U,object_sha,read,require,sha
from evidence_study import annual_trial as trial
from evidence_study.annual import Query,evaluate,exact_claim,packet,unpack
from evidence_study.arithmetic import number
from evidence_study.base import PUBLIC,RUN
from evidence_study.contrasts import KINDS,SIZE,data,digest

FILES = ['evidence_study/contrast_run.py','evidence_study/contrasts.py']
STAGE = 'contrast'
DIR = RUN/STAGE
CASES = PUBLIC/'contrast_cases.json'
SUMMARY = PUBLIC/'contrast_metrics.json'


def equal_request(a,b):
    return (a.keys()==b.keys() and
            all((number(a[k])==number(b[k]) if k in ('tolerance','value') else a[k]==b[k]) for k in b))


def checks(doc,ref):
    require(object_sha(doc)==ref['packet'],'Broken synthetic pairing')
    data_rows = unpack(doc)
    given = Query(**ref['query'])
    planned = evaluate(given,data_rows)
    actual = exact_claim(doc)
    shuffled = packet(doc['id'],doc['text'],doc['context']['claim_date'],list(reversed(data_rows)),
                      [doc['evidence'][-1]['answer']])
    changed = exact_claim(shuffled)
    return dict(oracle_query=planned['verdict'],stable=(actual['verdict'],actual['reason'],actual.get('query'))
                ==(changed['verdict'],changed['reason'],changed.get('query')),
                query_matches=actual['routed'] and equal_request(actual['query'],ref['query']))


def development():
    docs,refs = data('contrast_dev')
    by = {q['id']:q for q in refs}
    results = []
    for doc in docs:
        ref = by[doc['id']]
        outcome = exact_claim(doc)
        results.append(dict(group=ref['group'],truth=ref['truth'],prediction=outcome['verdict'],
                            **checks(doc,ref)))
    return dict(n=len(docs),correct=sum(r['truth']==r['prediction'] for r in results),
                oracle=sum(r['truth']==r['oracle_query'] for r in results),
                stable=sum(r['stable'] for r in results),query=sum(r['query_matches'] for r in results),
                cases=object_sha(results))


def prepare(create=False):
    spec = trial.register(STAGE,FILES,dict(dev=development(),types=list(KINDS),triples=SIZE[STAGE]),create)
    docs,refs = data(STAGE)
    trial.same(DIR/'key.json',refs,create)
    return trial.prepare(STAGE,spec,docs,exact_claim,create)


def predict(create=False):
    return trial.predict(STAGE,prepare(),create)


def export(records):
    docs,refs = data(STAGE)
    by = {d['id']:d for d in docs}
    targets = {k['id']:k for k in refs}
    require(len(by)==len(records)==len({p['id'] for p in records}),'Synthetic prediction count')
    rows = []
    for p in records:
        sid = p['id']
        r,k = by[sid],targets[sid]
        require(k['packet']==p['packet'] and exact_claim(r)['verdict']==p['results']['calc'],
                'Synthetic source changed')
        rows.append(dict(case=digest('public',sid)[:18],triplet=k['triplet'],group=k['group'],
                         truth=k['truth'],**checks(r,k),**{n:v for n,v in p.items() if n not in ('id','packet')}))
    return rows


def joint(rows,arm):
    scores = trial.counts(rows,arm)
    together = defaultdict(dict)
    for r in rows:
        together[r['triplet']][r['truth']] = r['results'][arm]
    def passed(*labels):
        return sum(all(x[k]==k for k in labels) for x in together.values())
    return dict(**scores,triplets=len(together),all_three=passed(T,F,U),binary_pair=passed(T,F),
                sufficiency_pair=passed(T,U),invariant_response=sum(len(set(x.values()))==1 for x in together.values()))


def by_arm(rows):
    return {name:joint(rows,name) for name in trial.RESULTS}


def changes(rows,old,new):
    """Resample entire three-observation groups, keeping the twelve family weights fixed."""
    rng = np.random.default_rng(42)
    draws = np.zeros(10000)
    for name in KINDS:
        grouping = Counter()
        for r in rows:
            if r['group']==name:
                hit = lambda k:int(r['results'][k]==r['truth'])
                grouping[r['triplet']] += hit(new)-hit(old)
        draw = np.array(list(grouping.values()))
        require(len(draw)==SIZE[STAGE],'Partial triplet')
        draws += rng.choice(draw,size=(10000,len(draw))).sum(axis=1)
    return {**trial.shifts(rows,old,new),'delta_ci95':np.quantile(draws/len(rows),[.025,.975],
                                                                 method='inverted_cdf').tolist()}


def summary(rows):
    require(len(rows)==len({r['case'] for r in rows})==3*len(KINDS)*SIZE[STAGE]
            and Counter((r['group'],r['truth']) for r in rows)==
            {(k,y):SIZE[STAGE] for k in KINDS for y in (T,F,U)},'Changed denominator')
    for tid in {r['triplet'] for r in rows}:
        group = [r for r in rows if r['triplet']==tid]
        require(len(group)==len({r['truth'] for r in group})==3 and len({r['group'] for r in group})==1,
                'Triplet integrity failure')
    for r in rows:
        trial.verify_arm(r['results'])
    detail = {}
    for kind in KINDS:
        sample = [r for r in rows if r['group']==kind]
        performance = by_arm(sample)
        n = len(sample)
        auto = performance['calc']
        oracle = sum(r['truth']==r['oracle_query'] for r in sample)
        detail[kind] = dict(counts=performance,oracle_query_correct=oracle,correct_bindings=
                            sum(r['query_matches'] for r in sample),consistent_reordering=sum(r['stable'] for r in sample),
                            meets_spec=oracle==n and auto['all_three']>=9 and not auto['nei_approved'] and
                            all(r['stable'] for r in sample))
    comparisons = {b:changes(rows,a,b) for a,b in [('D','D_math'),('C','C_math'),('D','direct_calc'),
                                                   ('D','refute_only'),('D','calc')]}
    return dict(scope='controlled_synthetic_only',examples=len(rows),development=development(),
                solver_meets_spec=all(v['meets_spec'] for v in detail.values()),
                counts=by_arm(rows),computed_with_query=sum(r['truth']==r['oracle_query'] for r in rows),
                correct_bindings=sum(r['query_matches'] for r in rows),stable=sum(r['stable'] for r in rows),
                by_type=detail,measurement_changes=comparisons)


def release(create=False):
    seal = predict()
    records = export(read(DIR/'predictions.json'))
    trial.same(CASES,records,create)
    trial.same(SUMMARY,summary(records),create)
    return stamp(DIR/'score.lock.json',dict(predictions=seal,key=sha(DIR/'key.json'),
                                             public=sha(CASES),summary=sha(SUMMARY)),create)


def replay_public():
    records = read(CASES)
    docs,refs = data(STAGE)
    by = {digest('public',r['id'])[:18]:r for r in docs}
    ref = {k['id']:k for k in refs}
    for x in records:
        r = by[x['case']]
        k = ref[r['id']]
        verified = checks(r,k)
        require(x['truth']==k['truth'] and x['triplet']==k['triplet'] and x['group']==k['group']
                and all(x[t]==v for t,v in verified.items()) and x['results']['calc']==exact_claim(r)['verdict']
                and x['results']['face']==trial.bare(r),'Recreated conditions differ')
    return trial.same(SUMMARY,summary(records))


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=['dev','ready','predict','release','verify','public'])
    mode = cli.parse_args().mode
    if mode=='dev':
        print(development())
    elif mode=='public':
        print(replay_public())
    elif mode=='verify':
        print(release())
    else:
        print({'ready':prepare,'predict':predict,'release':release}[mode](True))
