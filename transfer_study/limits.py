"""Observed flows and a label-oracle upper bound. Does not create another prediction."""
from collections import Counter
from statistics import NormalDist
import math
import csv

from direct_study.common import T,F,U,REPORT as PREVIOUS,put,read,require,sha
from transfer_study.base import REPORT


def wilson(k,n):
    require(n>0 and 0<=k<=n,'Invalid proportion')
    z = NormalDist().inv_cdf(.975)
    p = k/n
    center = (p+z*z/(2*n))/(1+z*z/n)
    radius = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
    return [0. if k==0 else center-radius,1. if k==n else center+radius]


def bound(rows,method):
    y,d,v = [[r[k] for r in rows] for k in ('truth','D',method)]
    require(set(y)=={T,F} and set(d+v)<={T,F,U,None,'INVALID'},'Only binary references here')
    tp = sum(a==b==T for a,b in zip(y,d))
    limit = y.count(F)+tp
    need = 4*len(y)//5+1
    transitions = Counter()
    for g,b,o in zip(y,d,v):
        role = 'correct' if g==T else 'strict'
        origin = 'false' if b==F else 'deferred'
        if b!=T and o==T:
            transitions[origin+'_to_true_'+role] += 1
        if b==T and o!=T:
            transitions['withdrawn_'+role] += 1
    for label,role in [(T,'correct'),(F,'strict')]:
        delta = sum((int(b==T)-int(a==T)) for g,a,b in zip(y,d,v) if g==label)
        expected = sum(transitions[k+'_to_true_'+role] for k in ['false','deferred'])-transitions['withdrawn_'+role]
        require(expected==delta,'Flow mismatch')
    n_correct = sum(g==o for g,o in zip(y,v))
    require(n_correct<=limit+transitions['false_to_true_correct']+transitions['deferred_to_true_correct'],
            'Exceeded oracle bound')
    strict = sum(g==F and o==T for g,o in zip(y,v))
    return dict(n=len(y),false_total=y.count(F),true_preserved_at_best=tp,no_new_true_ceiling=limit,
                accuracy_wilson=wilson(n_correct,len(y)),strict_wilson=wilson(strict,y.count(F)),
                goal=need,must_confirm_new_true=max(need-limit,0),actual_correct=n_correct,
                flow={k:transitions[k] for k in ('false_to_true_correct','false_to_true_strict',
                      'deferred_to_true_correct','deferred_to_true_strict','withdrawn_correct','withdrawn_strict')})


def analysis():
    with (PREVIOUS/'pairs.csv').open(encoding='utf-8-sig',newline='') as f:
        original = list(csv.DictReader(f))
    new = [r for r in read(REPORT/'decisions.json') if r['panel']=='time']
    first = {k:bound([r for r in original if r['panel']==k],'candidate') for k in ('av','liar','quantemp')}
    return dict(previous_sha=sha(PREVIOUS/'pairs.csv'),time_sha=sha(REPORT/'decisions.json'),original=first,
                time={m:bound(new,m) for m in ('D','C','S')})


if __name__=='__main__':
    data = analysis()
    print(put(REPORT/'bounds.json',data),data['time'])
