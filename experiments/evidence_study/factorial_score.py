"""A fixed, paired 2×2×2 exploration. Do not choose a configuration based on these results."""
from collections import Counter,defaultdict

import numpy as np

from direct_study.common import F,T,U,require
from evidence_study.aids import BLOCKS,MASKS
from evidence_study.annual_trial import counts,shifts
from evidence_study.series_score import binary,tri_ci,components,MIXED


def cells(row,reader):
    pred = row['votes'][reader]
    y = row['truth']
    outcomes = []
    for m in MASKS:
        v = pred[m]
        outcomes.append([int(y==v),int(y==v and y!=U),int(y==F and v==T),
                         int(y==F and v!=F),int(y==T and v==F)])
    return np.array(outcomes)


def differences(data,factor):
    on = [m for m in MASKS if factor in m]
    off = [m.replace(factor,'') or '0' for m in on]
    paired = [data[:,MASKS.index(b),:]-data[:,MASKS.index(a),:] for a,b in zip(off,on)]
    return sum(paired),paired[-1]


def effect(matrix,groups,den,factor):
    """Mean within-record change across the four settings of the two other blocks."""
    numerator,single = differences(matrix,factor)
    denom = den.sum(axis=0)
    units = defaultdict(list)
    for i,code in enumerate(groups):
        units[code].append(i)
    bundles = np.column_stack([numerator,den])
    strata = np.stack([bundles[ids].sum(axis=0) for ids in units.values()])
    n = len(units)
    rng = np.random.default_rng(42)
    sample = rng.multinomial(n,np.full(n,1/n),size=10000) @ strata
    valid = (sample[:,5:]>0).all(axis=1)
    portion = sample[valid,:5]/(4*sample[valid,5:])
    require(valid.sum()>=9000,'Too many resamples without a denominator')
    results = {}
    for j,k in enumerate(('tri','binary','strict','missed','fp')):
        results[k] = dict(denominator=int(denom[j]),mean=float(numerator[:,j].sum()/(4*denom[j])),
                          at_full=float(single[:,j].sum()/denom[j]),
                          ci95=np.quantile(portion[:,j],[.025,.975],method='inverted_cdf').tolist())
    return dict(results=results,clusters=n,valid_draws=int(valid.sum()))


def study(part,reader):
    usable = [r for r in part if r['truth']!=MIXED]
    cases = [{**r,'results':r['votes'][reader]} for r in usable]
    matrix = np.stack([cells(r,reader) for r in usable])
    den = np.array([[1,r['truth']!=U,r['truth']==F,r['truth']==F,r['truth']==T] for r in usable])
    groups = components(usable)
    changes = {m:shifts(cases,'0',m) for m in MASKS}
    return dict(n=len(usable),outcomes={m:counts(cases,m) for m in MASKS},
                added={k:sum(k in r['active'] for r in usable) for k in BLOCKS},
                full_vs_raw=dict(binary=binary(cases,'0','YUN'),tri=tri_ci(cases,'0','YUN')),
                changes=changes,contrasts={k:effect(matrix,groups,den,k) for k in BLOCKS},
                n_deferred={m:sum(r['deferred'][m]>0 for r in usable) for m in MASKS})


def merge(basis,results):
    by = {r['case']:r for r in basis}
    require(len(by)==len(results)==len({r['case'] for r in results})==280,'Reused cases changed')
    joined = []
    for r in results:
        ref = by[r['case']]
        require(set(r)=={'case','active','votes','deferred'} and set(r['votes'])=={'D','C'} and
                set(r['deferred'])==set(MASKS) and all(type(i) is int and i>=0 for i in r['deferred'].values())
                and r['active']==''.join(k for k in BLOCKS if k in r['active']),'Invalid data field')
        for name,votes in r['votes'].items():
            require(set(votes)==set(MASKS) and votes['0']==ref['results'][name] and
                    set(votes.values())<={T,F,U,None},'Original reader changed')
            for m in MASKS:
                equivalent = ''.join(b for b in BLOCKS if b in m and b in r['active']) or '0'
                require(votes[m]==votes[equivalent] and r['deferred'][m]==r['deferred'][equivalent],
                        'Identical evidence cannot have two answers')
        joined.append({**ref,**r})
    return joined


def report(basis,results):
    rows = merge(basis,results)
    subset = [r for r in rows if r['selection']=='independent']
    require(len(subset)==218,'Different deduplication decisions')
    return dict(secondary=True,scope='paired re-use of the annual cohort',promoted=False,
                inputs=sum((1<<len(r['active']))-1 for r in rows),
                active=dict(Counter(r['active'] or 'none' for r in rows)),
                independent={k:study(subset,k) for k in ('D','C')},
                full={k:study(rows,k) for k in ('D','C')})
