"""Recompute all QA statistics from a small anonymous table, without model weights."""
from collections import Counter
from itertools import combinations
import math
import re

from accuracy_study.statistics import paired_bootstrap
from direct_study.common import F,T,U,require
from direct_study.learner import decide
from direct_study.metrics import compare,negative_delta
from qa_study.rules import ablated
from transfer_study.limits import wilson
from transfer_study.outcomes import split_actions


def methods(name):
    ablated(name)
    return ('D','C','H') if name else ('D','C')


def events(rows):
    parent = list(range(len(rows)))
    prior = {}

    def root(i):
        while parent[i]!=i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i,row in enumerate(rows):
        for key in row['sources']:
            parent[root(i)] = root(prior.setdefault(key,i))
    return [root(i) for i in range(len(rows))]


def comparison(rows,a,b):
    y,d,p = [[r[k] for r in rows] for k in ['truth',a,b]]
    joint = events(rows)
    grouped = [r['speaker'] if r['speaker'] is not None else r['case'] for r in rows]
    v = compare(y,d,p,joint)
    paired = v['pair']
    ci = paired_bootstrap(y,d,p,grouped) if T in y else negative_delta(d,p,grouped,10000)
    checks = {}
    for k in ('strict','missed'):
        checks[k] = (paired['risk_changes'][k]['nonincrease_supported'] and
                     paired['delta_ci95_per_row'][k][1]<=0 and ci[k][1]<=0)
    changes = split_actions(rows,a,b)
    require(changes['strict_from_caught']+changes['strict_from_deferred']==
            paired['risk_changes']['strict']['new'],'Approval count mismatch')
    if T in y:
        require(changes['rescued_incorrect']+changes['rescued_deferred']==paired['wins']
                and changes['lost_incorrect']+changes['lost_deferred']==paired['losses'],'Transition error')
    sensitivity = dict(speaker_groups=len(set(grouped)),largest_speaker=max(Counter(grouped).values()),
                       largest_event=max(Counter(joint).values()),speaker_ci=ci)
    out = dict(before=v['D'],after=v['candidate'],pair=paired,actions=changes,
               sensitivity=sensitivity,robust_nonincrease=checks)
    if a=='D':
        out.update(checks=v['checks'],all_numbers=v['all_numerical'] and all(checks.values()))
    return out


def review(rows,which):
    seen = [r for r in rows if r['reading'] is not None]
    labels = dict(support=T,refute=F,insufficient=U,ambiguous=None)
    counts,match,model = Counter(),Counter(),{m:Counter() for m in which}
    for r in seen:
        check = r['reading']
        require(set(check)=={'relation','cue'} and check['relation'] in labels
                and type(check['cue']) is bool,'Bad reading')
        rel = check['relation']
        v = labels[rel]
        counts[rel] += 1
        counts['cue'] += int(check['cue'])
        finding = ('unresolved' if v in (U,None) else 'matches' if v==r['truth'] else 'disagrees')
        match[finding] += 1
        for k,m in model.items():
            m['correct_'+finding] += int(r[k]==r['truth'])
            m['abstain_'+finding] += int(r[k]==U)
            m['approve_insufficient'] += int(v==U and r[k]==T)
            m['flag_insufficient'] += int(v==U and r[k]==F)
            m['same_as_determinate_reading'] += int(v in (T,F) and r[k]==v)
    return dict(n=len(seen),relations=counts,agreement=match,model=model)


def measure(rows,which):
    result = {}
    for name in which:
        pred = [r[name] for r in rows]
        y = [r['truth'] for r in rows]
        costs = [r['costs'][name] for r in rows]
        seconds = math.fsum(c['seconds'] for c in costs)
        item = dict(seconds=seconds,seconds_per_input=seconds/len(rows),
                    calls=sum(c['calls'] for c in costs),tokens=sum(c['tokens'] for c in costs),
                    strict_wilson=wilson(sum(a==F and b==T for a,b in zip(y,pred)),y.count(F)))
        if T in y:
            item['accuracy_wilson'] = wilson(sum(a==b for a,b in zip(y,pred)),len(y))
        result[name] = item
    lp = [r['D_label_lp'] for r in rows if r['D'] in (T,F)]
    return dict(n=len(rows),costs=result,D_binary_n=len(lp),
                D_binary_lp=math.fsum(lp)/len(lp) if lp else None,
                NLI_deferred=sum(r['deferred'] for r in rows))


def verify_rows(rows,name):
    which = methods(name)
    require(len(rows)==len(set(r['case'] for r in rows))==279,'Missing or repeated news')
    fields = set('case panel split truth sources speaker evidence_n reading D C c_score D_label_lp deferred costs'.split())
    if name:
        fields.update(['H','h_score'])
    for r in rows:
        require(set(r)==fields and re.fullmatch('[a-f0-9]{16}',r['case']) and
                r['panel'] in ('main','extra') and r['split'] in ('train','dev') and
                r['truth'] in (T,F) and all(r[k] in (T,F,U,None) for k in which) and
                (r['speaker'] is None or type(r['speaker']) is int and r['speaker']>=0)
                and all(type(x) is int and x>=0 for x in r['sources']) and
                0<len(set(r['sources']))==len(r['sources'])<=r['evidence_n']<=8,'Non-anonymous or invalid row')
        require((r['D_label_lp'] is None and r['D'] in (None,U)) or
                (type(r['D_label_lp']) in (float,int) and math.isfinite(r['D_label_lp']) and r['D_label_lp']<=1e-4),
                'Invalid label log probability')
        require(set(r['costs'])==set(which) and type(r['deferred']) is int and r['deferred']>=0,
                'Invalid resource fields')
        for k in which:
            cost = r['costs'][k]
            require(set(cost)=={'calls','tokens','seconds'} and cost['tokens']>0 and
                    math.isfinite(cost['seconds']) and cost['seconds']>0 and cost['calls']>0,'Bad measurement')
        require(r['costs']['D']['calls']==1 and r['costs']['C']['calls']>=3,'Missing model call')
        if name:
            inc = 2 if ablated(name) else 0
            require(r['costs']['H']['calls']==r['costs']['C']['calls']+inc and
                    all((r['costs']['H'][key]>r['costs']['C'][key] if inc else
                         r['costs']['H'][key]==r['costs']['C'][key]) for key in ('tokens','seconds')),
                    'Reader count does not agree with rule')
    for k in which[1:]:
        z = [r[k.lower()+'_score'] for r in rows]
        require(decide(z,[r['D'] for r in rows],'fallback',-.05,.20)==[r[k] for r in rows],
                'Recorded final decisions do not follow the locked rule')
    main = [r for r in rows if r['panel']=='main']
    extra = [r for r in rows if r['panel']=='extra']
    require(Counter(r['truth'] for r in main)=={T:67,F:67} and
            Counter(r['truth'] for r in main if r['split']=='dev')=={T:1,F:1}
            and len(extra)==145 and all(r['truth']==F and r['reading'] is None for r in extra)
            and Counter(r['truth'] for r in main if r['reading'] is not None)=={T:30,F:30},
            'QA split or review drift')
    return dict(main=main,extra=extra,all_negative=[r for r in rows if r['truth']==F])


def report(rows,name):
    groups = verify_rows(rows,name)
    which = methods(name)
    scores,resources = {},{}
    for key,panel in groups.items():
        scores[key] = {b+'_vs_'+a:comparison(panel,a,b) for a,b in combinations(which,2)}
        resources[key] = measure(panel,which)
    for k in which[1:]:
        for risk in ('strict','missed'):
            counts = [scores[g][k+'_vs_D']['after'][risk] for g in ('main','extra','all_negative')]
            require(sum(counts[:2])==counts[-1],'Double counted negative examples')
    passed = {k:all(g[k+'_vs_D']['all_numbers'] for g in scores.values()) for k in which[1:]}
    return dict(**scores,review=review(rows,which),resources=resources,numeric=passed)
