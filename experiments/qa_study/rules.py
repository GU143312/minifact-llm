"""The candidate estimators use the same cut points and the original D as C."""
from collections import Counter
import math
import numpy as np

from accuracy_study.design import counts
from direct_study.common import F,T,U,require
from direct_study.contest import relative,target
from direct_study.learner import decide

CANDIDATES = ('W','E','WE','CE')
NAMES = ('D','C','B',*CANDIDATES)
CORE = ('Q4','R4')
PANELS = ('oof','dev')


def ablated(name):
    require(name in (None,'C',*CANDIDATES),'Unsupported method')
    return name in ('E','WE','CE')


def features(full,empty=None,kind='W'):
    """Full matrices use Q4 + R4 + joint NLI. Empty matrices omit the 7 NLI columns."""
    require(kind in ('B','W','E') and (kind=='W' or empty is not None),'Missing corresponding views')
    dims = {m:full[m].shape for m in CORE}
    require(len(set(dims.values()))==1 and full['scores'].shape==(dims['Q4'][0],11),'Bad source shape')
    if kind=='W':
        return full
    require(empty['scores'].shape==(dims['Q4'][0],4) and all(empty[k].shape==dims[k] for k in CORE),
            'Misaligned no-evidence array')
    if kind=='B':
        return empty
    dense = full['scores'].copy()
    dense[:,:4] -= empty['scores']
    return {'scores':dense,**{k:full[k]-empty[k] for k in CORE}}


def combine(name,values):
    require(name in ('C','B',*CANDIDATES) and all(k in values for k in name),'Missing fitted head')
    parts = [np.asarray(values[k],dtype=np.float64) for k in name]
    require(all(v.ndim==1 and len(v)==len(parts[0])>0 and np.isfinite(v).all() for v in parts),
            'Bad mixture dimensions')
    return sum(parts)/len(parts)


def prediction(name,scores,d):
    z = combine(name,scores)
    require(len(z)==len(d),'Prediction count changed')
    if name=='B':
        return [T if x>0 else F if x<0 else U for x in z]
    return decide(z,d,'fallback',-.05,.20)


def choose(metrics):
    require(set(metrics)==set(PANELS) and all(set(v)==set(NAMES) for v in metrics.values()),
            'Incomplete developer comparison')
    eligible = [m for m in CANDIDATES if all(relative(v[m],v['D']) for v in metrics.values())]

    def rank(name):
        goals,better,acc,strict = 0,0,[],[]
        for v in metrics.values():
            h,c = v[name],v['C']
            goals += int(target(h,v['D']))
            better += int(h['correct']>=c['correct'] and h['strict']<=c['strict'] and h['missed']<=c['missed'])
            acc.append(h['correct']/h['n'])
            strict.append(h['strict']/h['refuted'])
        return (-goals,-better,-min(acc),-sum(acc),sum(strict),int(ablated(name)),name)

    ordered = sorted(eligible,key=rank)
    return dict(winner=ordered[0] if ordered else None,qualified=ordered)


def dev_metrics(cases):
    result = {}
    require(len(cases)==256 and all(set(r)=={'stage','truth','D','C','W','E','B'} and r['truth'] in (T,F)
            and r['D'] in (T,F,U,None) and all(type(r[k]) is float and math.isfinite(r[k]) for k in 'CWEB')
            for r in cases),'Bad developer fields')
    for panel,n in [('oof',200),('dev',56)]:
        rows = [r for r in cases if r['stage']==panel]
        y = [r['truth'] for r in rows]
        require(Counter(y)=={T:n//2,F:n//2},'Training split drift')
        d = [r['D'] for r in rows]
        z = {m:[r[m] for r in rows] for m in 'CWEB'}
        result[panel] = {m:counts(y,d if m=='D' else prediction(m,z,d)) for m in NAMES}
    return result
