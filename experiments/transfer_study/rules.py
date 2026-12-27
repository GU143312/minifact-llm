"""Prespecified transformations of scores. No ids, answer keys or domain information at inference."""
import math

import numpy as np

from accuracy_study.design import counts
from direct_study.common import F, T, U, require
from direct_study.contest import eligible, target

PLANS = {'old':('Q4','R4'), 'direction':('P','X'), 'joint':('Q4','R4','P','X')}
RULES = ('ordinary','raise','gap','oneway')
REFERENCE = ('D','C','two_questions','old/ordinary')
PANELS = ('av','liar')
CAP = {'strict':.08,'missed':.13,'fp':.23}


def consumed(group,rule):
    readers = list(PLANS[group])
    if rule in ('raise','gap'):
        readers = list(dict.fromkeys(readers+['P','X']))
    return ['D','NLI',*readers]


def two_questions(p,x):
    require(len(p)==len(x)>0 and set(p)|set(x)<={T,F,U}, 'Unknown question verdict')
    return [T if (a,b)==(T,F) else F if (a,b)==(F,T) else U for a,b in zip(p,x)]


def decide(z,d,p,x,rule,lo,hi):
    z = np.asarray(z,dtype=np.float64)
    require(rule in RULES and math.isfinite(lo) and math.isfinite(hi) and lo<=hi and
            len(d)==len(p)==len(x)==len(z)>0 and z.ndim==1 and np.isfinite(z).all() and
            set(d)<={T,F,U,None} and set(p)|set(x)<={T,F,U},'Invalid decision inputs')
    out = []
    for s,b,a,c in zip(z,d,p,x):
        if rule=='ordinary':
            v = F if s<=lo else T if s>hi else b
        elif rule=='oneway':
            v = F if s<=lo else b
        else:
            favorable = a==T and c==F
            increment = (15 if b==F else 0 if b==T else 10)+(0 if favorable else 10)
            threshold = round(hi+increment/100,12)
            v = F if s<=lo else T if s>threshold else F if b==F else U
            if rule=='gap':
                if a==c==F and abs(s)<.60:
                    v = U
                if v==T and b!=T and not favorable and s<=.60:
                    v = F if b==F else U
        out.append(v)
    return out


def thresholds(rule):
    for l in range(-8,9):
        for h in ([12] if rule=='oneway' else range(max(-4,l),13)):
            yield l/20,h/20


def objective(trial,reference):
    excess,over,acc,strict = [],[],[],[]
    for source in PANELS:
        cur,prev = trial[source],reference[source]
        for k,limit in CAP.items():
            den = prev['supported' if k=='fp' else 'refuted']
            excess.append(max(0,(cur[k]-prev[k])/den))
            over.append(max(0,cur[k]/den-limit))
        acc.append(cur['correct']/cur['n'])
        strict.append(cur['strict']/cur['refuted'])
    return tuple(round(v,12) for v in (max(excess),sum(excess),max(over),sum(over),
                                        -min(acc),-sum(acc)/len(acc),sum(strict)/len(strict)))


def table(panels,truth,pred):
    require(set(panels)==set(PANELS) and len(panels)==len(truth)==len(pred),'Unknown panel or misaligned rows')
    result = {}
    for name in PANELS:
        idx = [i for i,p in enumerate(panels) if p==name]
        result[name] = counts([truth[i] for i in idx],[pred[i] for i in idx])
    return result


def calibrate(rule,z,d,p,x,panels,truth):
    reference = table(panels,truth,d)
    best = None
    for lo,hi in thresholds(rule):
        result = table(panels,truth,decide(z,d,p,x,rule,lo,hi))
        rank = (objective(result,reference),lo,hi)
        if best is None or rank<best[0]:
            best = (rank,result)
    (key,lo,hi),summary = best
    return dict(rule=rule,lo=lo,hi=hi),dict(rank=list(key),oof=summary)


def choose(stats):
    require(set(stats)=={'D','C','two_questions'}|{g+'/'+r for g in PLANS for r in RULES},
            'Incomplete comparison')
    d,c = stats['D'],stats['C']
    qualified = sorted(k for k,v in stats.items() if k not in REFERENCE and eligible(v,d))

    def ranking(name):
        s = stats[name]
        rate = [s[a]['correct']/s[a]['n'] for a in PANELS]
        return (-sum(target(s[a],d[a]) for a in PANELS),
                -sum(s[a]['correct']>=c[a]['correct'] and s[a]['strict']<=c[a]['strict']
                     and s[a]['missed']<=c[a]['missed'] for a in PANELS),
                -sum(s[a]['strict']<c[a]['strict'] and s[a]['correct']>=c[a]['correct'] for a in PANELS),
                -min(rate),-sum(rate),sum(s[a]['strict']/s[a]['refuted'] for a in PANELS),name)

    order = sorted(qualified,key=ranking)
    return dict(winner=order[0] if order else None,qualified=order)
