"""Pairwise comparisons with explicit class denominators. A negative panel has no accuracy."""
from collections import Counter, defaultdict
import math

from accuracy_study.design import counts
from accuracy_study.statistics import binomial_upper, change_flags, paired
from direct_study.common import T, F, U, require
from direct_study.contest import relative, target


def bound(new, removed, total):
    """Bonferroni upper bound for the difference of two paired marginal risks."""
    require(0 <= new <= total and 0 <= removed <= total-new and total > 0, 'Inconsistent risk changes')
    return binomial_upper(new,total,.025) + binomial_upper(total-removed,total,.025) - 1.


def risk_only(prediction):
    require(set(prediction) <= {T,F,U,None}, 'Unknown verdict')
    return dict(n=len(prediction), refuted=len(prediction), strict=prediction.count(T),
                missed=len(prediction)-prediction.count(F), abstain=prediction.count(U),
                invalid=prediction.count(None), decided=prediction.count(F)+prediction.count(T))


def negative_delta(d, c, groups, reps):
    import numpy as np
    units = defaultdict(list)
    for i, group in enumerate(groups):
        before = change_flags(F, d[i])
        after = change_flags(F, c[i])
        units[group].append([after[j]-before[j] for j in (1,2)]+[1])
    a = np.asarray([np.sum(items,axis=0) for items in units.values()])
    rng = np.random.default_rng(42)
    n = len(a)
    res = rng.multinomial(n,np.full(n,1/n),size=reps) @ a
    ci = {}
    for i,name in enumerate(('strict','missed')):
        val = np.sort(res[:,i] / res[:,2])
        ci[name] = [float(val[int(reps*.025)]),float(val[math.ceil(reps*.975)-1])]
    return ci


def negative_pair(d, c, groups, reps=10000):
    n = len(d)
    interval = negative_delta(d,c,groups,reps)
    independent = interval if len(set(groups)) == n else negative_delta(d,c,range(n),reps)
    risk = {}
    for j,k in enumerate(('strict','missed'),1):
        change = Counter(change_flags(F,b)[j]-change_flags(F,a)[j] for a,b in zip(d,c))
        risk[k] = dict(new=change[1],removed=change[-1],net=change[1]-change[-1],n=n,
                       new_risk_upper95_iid=binomial_upper(change[1],n))
    return dict(risk_changes=risk,groups=len(set(groups)),change_count=sum(a!=b for a,b in zip(d,c)),
                delta_ci95=interval,delta_ci95_per_row=independent)


def gates(a, d, pair):
    accuracy = 'correct' in a
    risks = pair['risk_changes']
    result = {}
    if accuracy:
        result.update(accuracy_gt80=a['correct']*5 > a['n']*4,
                      improvement_ge5=20*(a['correct']-d['correct']) >= a['n'],
                      positive_lower_bound=pair['delta_ci95']['accuracy'][0] > 0,
                      false_positive_le25=4*a['fp'] <= a['supported'])
    result.update(strict_le10=10*a['strict'] <= a['refuted'],
                  missed_le15=20*a['missed'] <= 3*a['refuted'])
    result.update({k+'_not_higher':v['net']<=0 for k,v in risks.items()})
    result.update({k+'_uncertainty':risks[k]['nonincrease_supported'] for k in ('strict','missed')})
    return result


def compare(truth, d, c, groups=None, *, only_false=False):
    n = len(truth)
    groups = list(range(n)) if groups is None else groups
    require(n == len(d) == len(c) == len(groups) and set(truth) in ({F},{T,F}), 'Unpaired comparison')
    if only_false:
        require(all(a == b or b == F for a,b in zip(d,c)), 'Claimed protection was violated')
    if T in truth:
        paired_stats = paired(truth,d,c,groups)
        old, new = [counts(truth,x) for x in (d,c)]
        minimum = 4*n//5+1
        paired_stats.update(minimum_correct=minimum, shortfall=max(0,minimum-new['correct']),
                            additional_for_5pp=max(0,math.ceil(n/20) - (new['correct']-old['correct'])))
    else:
        old, new = [risk_only(v) for v in (d,c)]
        paired_stats = negative_pair(d,c,groups)
    for k,r in paired_stats['risk_changes'].items():
        require(r['net'] == new[k]-old[k], 'Risk arithmetic mismatch')
        upper = bound(r['new'],r['removed'],r['n'])
        guaranteed = only_false and k in ('strict','missed')
        r.update(net_upper95_iid=upper, pointwise_guarantee=guaranteed,
                 nonincrease_supported=guaranteed or
                 (upper <= 0 and paired_stats['delta_ci95'][k][1] <= 0))
    gate = gates(new,old,paired_stats)
    return dict(D=old,candidate=new,pair=paired_stats,checks=gate,all_numerical=all(gate.values()))


def subgroup_summary(keys, d, c, field):
    result = {}
    for value in sorted({r[field] for r in keys}):
        idx = [i for i,x in enumerate(keys) if x[field] == value]
        goal = [keys[i]['verdict'] for i in idx]
        a,b = [ [v[i] for i in idx] for v in (d,c)]
        def score(pred):
            if set(goal) == {T,F}:
                return counts(goal,pred)
            return dict(n=len(pred), supported=goal.count(T), refuted=goal.count(F),
                        correct=sum(x==y for x,y in zip(goal,pred)))
        result[value] = dict(D=score(a), candidate=score(b))
    return result
