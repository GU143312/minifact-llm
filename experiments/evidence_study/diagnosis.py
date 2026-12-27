"""Join the sealed masked readings to the old paths. Keep complete cells separate from sampled controls."""
from argparse import ArgumentParser
from collections import Counter
import re

import numpy as np

from direct_study.boundary import bind, stamp
from direct_study.common import F, T, U, put, read, require, sha
from direct_study.learner import decide
from evidence_study.audit import CASES, FILES, LABELS, PUBLIC, SIZES, TAGS, complete, prepare

CASES_OUT = PUBLIC/'diagnostic_cases.json'
SUMMARY = PUBLIC/'diagnostic_counts.json'
SIGNED = CASES/'joined.lock.json'
REPS = 10000
SEED = 12142026


def path(z):
    return 'direct_f' if z <= -.05 else ('direct_t' if z > .2 else 'defer')


def take(rows, **terms):
    return [r for r in rows if all(r[k] == v for k,v in terms.items())]


def join():
    prepare()
    complete()
    private = read(CASES/'private.json')
    notes = read(CASES/'notes.json')
    idx = {sid: notes[k] for k,sid in private.items()}
    out = []
    for r in read(CASES/'history.json'):
        b = idx.get(r['id'], {})
        out.append(dict(case=r['case'], panel=r['panel'], truth=r['truth'], D=r['D'], C=r['C'],
                        score=r['score'], earlier=r['earlier'], relation=b.get('relation'), focus=b.get('focus')))
    return out


def subset(r):
    if r['truth']==T:
        return {T:'control', F:'false_alarm', U:'undecided'}[r['C']]
    return 'false_accepted' if r['C']==T else 'foil'


def full_counts(data):
    pos = take(data, truth=T)
    neg = take(data, truth=F)
    out = {}
    for k in ('D','C'):
        out[k] = dict(true_correct=len(take(pos,**{k:T})), true_rejected=len(take(pos,**{k:F})),
                      true_undecided=len(take(pos,**{k:U})), false_accepted=len(take(neg,**{k:T})),
                      false_undetected=sum(r[k]!=F for r in neg), false_correct=len(take(neg,**{k:F})))
    transitions = Counter((r['truth'],r['D'],r['C'],path(r['score'])) for r in data)
    out.update(n=len(data), positives=len(pos), negatives=len(neg),
               changed_correct_to_wrong=len(take(pos,D=T,C=F)),
               rescued=sum(r['C']==T and r['D']!=T for r in pos),
               transitions=[dict(reference=y,D=d,C=c,path=p,n=n) for (y,d,c,p),n in sorted(transitions.items())])
    return out


def counts(rows):
    return dict(n=len(rows), **{y:len(take(rows,relation=y)) for y in LABELS})


def table(rows):
    return dict(total=counts(rows), earlier_sample=counts(take(rows,earlier=True)),
                new_to_draw=counts(take(rows,earlier=False)),
                by_focus={k:counts(take(rows,focus=k)) for k in TAGS},
                numeric=counts([r for r in rows if r['focus'] in 'NUY']),
                by_D={k:counts(take(rows,D=k)) for k in (T,F,U)},
                by_path={p:counts([r for r in rows if path(r['score'])==p])
                         for p in ('direct_t','direct_f','defer')})


def support_gap(a,b):
    """Miss minus control in the 4 fixed strata. Binomial draws resample the binary reading."""
    rng = np.random.default_rng(SEED)
    acc = np.zeros(REPS,dtype=np.int64)
    total = sum(SIZES.values())
    estimate = 0
    strata = {}
    for group,n in SIZES.items():
        ca,cb = [counts(take(v,panel=group)) for v in (a,b)]
        require(ca['n']==cb['n']==n,'Need both arms at the original allocation')
        acc += rng.binomial(n,ca['S']/n,size=REPS) - rng.binomial(n,cb['S']/n,size=REPS)
        estimate += ca['S']-cb['S']
        strata[group] = (ca['S']-cb['S'])/n
    return dict(gap=estimate/total, ci95=np.quantile(acc/total,[.025,.975],method='inverted_cdf').tolist(),
                seed=SEED, repeats=REPS, unit='case within panel and outcome', by_panel=strata)


def calculate(rows):
    require(len(rows)==len({r['case'] for r in rows})==1094 and
            all(set(r)=={'case','panel','truth','D','C','earlier','score','relation','focus'} and
                re.fullmatch('[0-9a-f]{16}', r['case']) and type(r['earlier']) is bool and
                r['panel'] in SIZES and r['truth'] in (T,F) and r['D'] in (T,F,U) and r['C'] in (T,F,U) and
                ((r['relation'] is None and r['focus'] is None and subset(r) in ('control','foil'))
                 or (r['relation'] in tuple(LABELS) and r['focus'] in tuple(TAGS))) for r in rows),
            'Invalid anonymous records')
    require(decide([r['score'] for r in rows],[r['D'] for r in rows],'fallback',-.05,.2)
            == [r['C'] for r in rows], 'C mismatch')
    sampled = [r for r in rows if r['relation']]
    arms = {s:[r for r in sampled if subset(r)==s] for s in
            ['false_alarm','undecided','control','false_accepted','foil']}
    arms['loss'] = arms['false_alarm']+arms['undecided']
    panels = {}
    for p,n in SIZES.items():
        group = take(rows,panel=p)
        masked = take(sampled,panel=p)
        require(len(masked)==3*n and len(take(masked,truth=T))==2*n and
                len(take(group,truth=T))==len(take(group,truth=F))==
                {'liar':190,'time':190,'main':67,'quantemp':100}[p],'Study frame mismatch')
        panels[p] = dict(full=full_counts(group), masked={a:counts(take(v,panel=p)) for a,v in arms.items()})
    return dict(scope='post_hoc_masked_agent_only',human=0,full=full_counts(rows), n_masked=len(sampled),
                n_in_prior_draw=len(take(sampled,earlier=True)),by_panel=panels,
                arms={a:table(v) for a,v in arms.items()},supported_gap=support_gap(arms['loss'],arms['control']))


def run(mode):
    store = mode=='join'
    if mode!='public':
        values = join()
        if store:
            put(CASES_OUT,values)
        require(read(CASES_OUT)==values,'Masked export differs from private reading')
    result = calculate(read(CASES_OUT))
    if store:
        put(SUMMARY,result)
    require(read(SUMMARY)==result,'Diagnosis differs')
    if mode!='public':
        stamp(SIGNED,dict(dependencies=bind([*FILES,'evidence_study/diagnosis.py']),
                         sealed=sha(CASES/'notes.lock.json'), inputs=sha(CASES_OUT), summary=sha(SUMMARY)),store)
    return result['supported_gap']


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['join','replay','public'])
    print(run(p.parse_args().mode))
