"""Independent re-count from a de-identified ledger. Matched controls always use the pair as unit."""
from collections import Counter,defaultdict
import math

import numpy as np

from accuracy_study.statistics import paired_bootstrap
from direct_study.common import T,F,U,require
from direct_study.metrics import compare,negative_delta
from direct_study.learner import decide as old_decide
from transfer_study.rules import decide

METHODS = ('D','C','S')
PAIRS = (('D','S'),('D','C'),('C','S'))
REV = ('numeric','other')


def split_actions(rows,old,new):
    v = Counter()
    for r in rows:
        y,a,b = r['truth'],r[old],r[new]
        v['rescued_deferred'] += int(a in (U,None) and b==y)
        v['rescued_incorrect'] += int(a in (F,T) and a!=y and b==y)
        v['deferred_to_incorrect'] += int(a in (U,None) and b in (T,F) and b!=y)
        v['lost_deferred'] += int(a==y and b in (U,None))
        v['lost_incorrect'] += int(a==y and b in (T,F) and b!=y)
        v['strict_from_deferred'] += int(y==F and a in (U,None) and b==T)
        v['strict_from_caught'] += int(y==F and a==F and b==T)
        v['strict_unchanged'] += int(y==F and a==b==T)
    return dict(v)


def news_group(rows,protect):
    y = [r['truth'] for r in rows]
    full = T in y
    require(set(y)==({T,F} if full else {F}), 'Not a binary news task')
    calls = {s:[r[s] for r in rows] for s in METHODS}
    out = {}
    for a,b in PAIRS:
        one = protect and a=='D' and b=='S'
        result = compare(y,calls[a],calls[b],only_false=one)
        pair = result['pair']
        changes = split_actions(rows,a,b)
        require(changes['strict_from_caught']+changes['strict_from_deferred']==
                pair['risk_changes']['strict']['new'],'Wrong new false approval count')
        if full:
            require(changes['rescued_deferred']+changes['rescued_incorrect']==pair['wins'] and
                    changes['lost_deferred']+changes['lost_incorrect']==pair['losses'],'Wrong transitions')
        alt = {}
        for style in (('event','speaker') if full else ('speaker',)):
            groups = [r[style] for r in rows]
            ci = (paired_bootstrap(y,calls[a],calls[b],groups) if full
                  else negative_delta(calls[a],calls[b],groups,10000))
            alt[style] = dict(n_groups=len(set(groups)),largest=max(Counter(groups).values()),ci=ci)
        flags = {k:one or (pair['risk_changes'][k]['nonincrease_supported'] and
                            all(item['ci'][k][1]<=0 for item in alt.values())) for k in ['strict','missed']}
        item = dict(before=result['D'],after=result['candidate'],pair=pair,action_changes=changes,
                    sensitivity=alt,robust_nonincrease=flags)
        if a=='D':
            item.update(checks=result['checks'],all_numbers=bool(result['all_numerical'] and all(flags.values())))
        out[b+'_vs_'+a] = item
    return out


def describe(rows):
    out = {}
    y = [r['truth'] for r in rows]
    for s in METHODS:
        pred = [r[s] for r in rows]
        out[s] = dict(n=len(y),refuted=y.count(F),supported=y.count(T),
                      strict=sum(g==F and p==T for g,p in zip(y,pred)),
                      missed=sum(g==F and p!=F for g,p in zip(y,pred)),
                      undecided=pred.count(U)+pred.count(None))
        if T in y:
            out[s].update(correct=sum(g==p for g,p in zip(y,pred)),fp=sum(g==T and p==F for g,p in zip(y,pred)))
    return out


def subgroup(rows,field):
    return {str(k):describe([r for r in rows if r[field]==k]) for k in sorted({r[field] for r in rows})}


def paired_records(rows,other):
    require(other in (F,U),'Unknown change direction')
    grouped = defaultdict(list)
    for r in rows:
        grouped[r['event']].append(r)
    pairs = []
    for event in sorted(grouped):
        items = grouped[event]
        require(len(items)==2 and {r['truth'] for r in items}=={T,other} and
                len({r['kind'] for r in items})==1,'Missing side of an evidence pair')
        pairs.append(tuple(next(r for r in items if r['truth']==y) for y in (T,other)))
    return pairs


def paired_ci(effect,strata,reps=10000):
    require(len(effect)==len(strata)>0,'Bad paired units')
    rng = np.random.default_rng(42)
    delta = np.zeros(reps,dtype=np.int64)
    for k in sorted(set(strata)):
        values = np.array([v for v,s in zip(effect,strata) if s==k],dtype=np.int64)
        size = len(values)
        delta += rng.multinomial(size,np.full(size,1/size),size=reps) @ values
    delta.sort()
    return [float(delta[i]/len(effect)) for i in [int(.025*reps),math.ceil(.975*reps)-1]]


def paired_view(rows,other):
    pairs = paired_records(rows,other)
    result = dict(n=len(pairs),right_label=other,methods={},comparisons={})
    success = {}
    for m in METHODS:
        l = [a[m] for a,_ in pairs]
        r = [b[m] for _,b in pairs]
        require(set(l+r)<={T,F,U,None},'Invalid answer')
        success[m] = [int(x==T and y==other) for x,y in zip(l,r)]
        result['methods'][m] = dict(both=sum(success[m]),support_correct=l.count(T),
                                    support_false=l.count(F),support_unknown=l.count(U),support_invalid=l.count(None),
                                    changed_correct=r.count(other),changed_true=r.count(T),changed_false=r.count(F),
                                    changed_unknown=r.count(U),changed_invalid=r.count(None),
                                    same_true=sum(x==y==T for x,y in zip(l,r)),
                                    opposite_both=sum(x==other and y==T for x,y in zip(l,r)))
    for a,b in PAIRS:
        effect = [j-i for i,j in zip(success[a],success[b])]
        ci = paired_ci(effect,[x['kind'] for x,_ in pairs])
        result['comparisons'][b+'_vs_'+a] = dict(wins=effect.count(1),losses=effect.count(-1),
                                                delta=sum(effect)/len(effect),ci95=ci)
    return result


def resource(rows):
    result = {}
    for m in METHODS:
        calls = [r['costs'][m] for r in rows]
        result[m] = dict(calls=sum(v['calls'] for v in calls),tokens=sum(v['tokens'] for v in calls),
                         seconds=math.fsum(v['seconds'] for v in calls))
    values = [r['D_label_lp'] for r in rows if r['D'] in (T,F)]
    return dict(costs=result,n=len(rows),binary_n=len(values),
                D_binary_mean_lp=math.fsum(values)/len(values) if values else None,
                NLI_deferred=sum(r['deferred'] for r in rows))


def review(rows):
    control = defaultdict(Counter)
    for r in rows:
        if not r['reading']:
            continue
        check = r['reading']
        g = control[r['panel']]
        g['n'] += 1
        g[check['relation']] += 1
        g['cue'] += int(check['cue'])
        v = dict(support=T,refute=F,insufficient=U,ambiguous=None)[check['relation']]
        key = ('aligned' if v==r['truth'] else 'unresolved' if v in (None,U)
               else 'determinate_disagreement')
        g[key] += 1
        for m in METHODS:
            g[m+'_ref_match_'+key] += int(r[m]==r['truth'])
            g[m+'_abstain_'+key] += int(r[m]==U)
            g[m+'_insufficient_approved'] += int(v==U and r[m]==T)
    require({k:v['n'] for k,v in control.items()}==dict(time=60,reversal=20,absence=20),'Wrong review n')
    return dict(control)


def decisions(rows,selection):
    d = [r['D'] for r in rows]
    c = old_decide([r['c_score'] for r in rows],d,'fallback',-.05,.2)
    signals = [s for s in ['P','X'] if s in selection['needs']]
    require(all(set(r['directional'])==set(signals) for r in rows),'Missing auxiliary question')
    p,x = [[r['directional'].get(k,U) for r in rows] for k in ('P','X')]
    new = decide([r['s_score'] for r in rows],d,p,x,**selection['decision'])
    require(c==[r['C'] for r in rows] and new==[r['S'] for r in rows],'Wrong rule or predictions')


def report(rows,selection):
    require(len(rows)==len(set(r['case'] for r in rows))==1380,'Wrong anonymous ledger')
    decisions(rows,selection)
    panels = {k:[r for r in rows if r['panel']==k] for k in ('time','risk','reversal','absence')}
    main,risk,turn,missing = panels.values()
    require([len(v) for v in panels.values()]==[380,400,400,200] and
            Counter(r['truth'] for r in main)=={T:190,F:190} and all(r['truth']==F for r in risk)
            and Counter(r['kind'] for r in turn)=={'numeric':200,'other':200}
            and all(r['kind']=='missing' for r in missing),'Strata mismatch')
    require(all(r['speaker'] is not None and r['year'] in range(2017,2024) for r in main+risk)
            and Counter(r['medium'] for r in risk)=={'media':200,'other':200},'Bad publication strata')
    matches = paired_records(main,F)
    require(all(a['year']==b['year'] and a['medium']==b['medium'] for a,b in matches),'Broken matching')
    one = selection['decision']['rule']=='oneway'
    return dict(time=news_group(main,one),risk=news_group(risk,one),reversal=paired_view(turn,F),
                absence=paired_view(missing,U),time_year=subgroup(main,'year'),time_cue=subgroup(main,'medium'),
                risk_cue=subgroup(risk,'medium'),by_change={k:paired_view([r for r in turn if r['kind']==k],F)
                                                           for k in REV},
                review=review(rows),resources={k:resource(v) for k,v in panels.items()})
