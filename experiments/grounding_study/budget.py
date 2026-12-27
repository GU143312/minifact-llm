"""Sensitivity of the missed-negative budget to mandatory abstention in a sampled panel."""
import argparse
from collections import Counter
from functools import lru_cache
from math import comb
from .core import RUN,OUT,sha,bind,require,read,stamp,save
from .witness import SOURCES,registration,ROOT

FAMILY=8
DENOMINATOR=20*FAMILY
N=200
BUDGET=30
SCENES=('lex','focus','pair','pool')


@lru_cache(maxsize=None)
def upper_tail(n,draws,marked,seen):
    """Return an exact integer numerator and denominator for sampling without replacement."""
    require(0<=draws<=n and 0<=seen<=draws and 0<=marked<=n,'Incompatible counts')
    total=comb(n,draws)
    numerator=sum(comb(marked,k)*comb(n-marked,draws-k)
                  for k in range(seen,min(draws,marked)+1))
    return numerator,total


@lru_cache(maxsize=None)
def lower(n,draws,seen,denominator):
    require(denominator>=1 and 0<=seen<=draws<=n,'Bad confidence ratio')
    lo,hi=0,n
    while lo<hi:
        mid=(lo+hi)//2
        top,bottom=upper_tail(n,draws,mid,seen)
        if top*denominator>=bottom:
            hi=mid
        else:
            lo=mid+1
    return lo


def sensitivity(n,draws,seen,budget,denominator):
    minimum=lower(n,draws,seen,denominator)
    undo=0
    while lower(n,draws,seen-undo,denominator)>budget:
        undo+=1
    return dict(draws=draws,unknown=seen,lower=minimum,exceeds=minimum>budget,
                flips_to_inconclusive=undo,observed_over=max(0,seen-budget))


def analyse(rows,panel,name):
    samples=[r for r in rows if r['group']==name and r['panel']==panel and r['truth']=='R']
    require(0<len(samples)<=N,'Empty class')
    report={}
    for view in SCENES:
        def label(r):
            return r['pool'] if view=='pool' else r['views'][view]['whole']
        raw=[label(r) for r in samples]
        require(set(raw)<=set('SRUA'),'Unexpected reading')
        info=dict(n=len(raw),counts=dict(Counter(raw)))
        if view in ('focus','pool'):
            info['interval']=sensitivity(N,len(raw),raw.count('U'),BUDGET,DENOMINATOR)
        if view!='pool':
            insufficient=[r for r in samples if label(r)=='U']
            info['when_unknown']={m:dict(Counter(r['views'][view]['votes'][m] for r in insufficient))
                                  for m in ('D','C','N','A','X')}
        report[view]=info
    return report


def plan(write):
    file=ROOT/'budget.lock.json'
    if write and not file.exists():
        require(not (RUN/'reading/J/ratings.lock.json').exists() and
                not (RUN/'predictions/article.json').exists(),'Late registration')
    return stamp(file,dict(witness=registration(False),code=bind(['grounding_study/budget.py']),
        text=sha(OUT/'BUDGET.md'),n=N,limit=BUDGET,family=FAMILY),write)


def produce(write):
    contract=plan(False)
    file=ROOT/'comparison.json'
    require(sha(file)==read(file.with_suffix('.lock.json'))['records'],'Reading drift')
    rows=read(file)['rows']
    reports={k:{p:analyse(rows,p,k) for p in ('balanced','risk')} for k in SOURCES}
    finite=[r['interval'] for g in reports.values() for sub in g.values() for r in sub.values()
            if 'interval' in r]
    require(len(finite)==FAMILY,'Unexpected multiplicity')
    digest=save(ROOT/'budget.json',dict(results=reports,family=FAMILY,n=N,limit=BUDGET),write)
    print([(q['unknown'],q['draws'],q['lower']) for q in finite],flush=True)
    return stamp(ROOT/'budget-results.lock.json',dict(study=contract,payload=digest,
                 source=sha(file)),write)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('verb',choices=('plan','check','seal','verify'))
    k=parser.parse_args().verb
    print(plan(k=='plan') if k in ('plan','check') else produce(k=='seal'))
