"""Public comparison, with programme coverage and fallback outcomes kept separate."""
from collections import Counter
import re

from direct_study.common import F,T,U,require
from evidence_study.series_data import MIXED

RULES = ('legacy','explicit')
SYSTEMS = ('D','C','legacy','explicit')


def outcome(x,t):
    return x[t] if t in ('D','C') or x[t] in (T,F) else x['D']


def totals(rows,k):
    values = [(r['truth'],outcome(r,k)) for r in rows]
    n = Counter(a for a,b in values)
    return dict(n=len(values),truths=n[T],falsehoods=n[F],unknown=n[U],
                n_binary=n[T]+n[F],correct=sum(a==b for a,b in values),
                correct_binary=sum(a==b and a!=U for a,b in values),
                true_accepted=values.count((T,T)),fp=values.count((T,F)),strict=values.count((F,T)),
                missed=n[F]-values.count((F,F)),unknown_to_true=values.count((U,T)),
                unknown_to_false=values.count((U,F)),unknown_correct=values.count((U,U)),
                invalid=sum(b is None for a,b in values))


def movement(rows,key):
    c = Counter()
    for r in rows:
        y,d,z = r['truth'],r['D'],outcome(r,key)
        if d==z:
            continue
        c['changed'] += 1
        c['gain'] += z==y
        c['loss'] += d==y
        c['gain_binary'] += y!=U and z==y
        c['loss_binary'] += y!=U and d==y
        for name,used,test in [('fp',y==T,lambda x:x==F),('strict',y==F,lambda x:x==T),
                               ('missed',y==F,lambda x:x!=F)]:
            c['new_'+name] += used and test(z) and not test(d)
            c['removed_'+name] += used and not test(z) and test(d)
    return {k:c[k] for k in ('changed','gain','loss','gain_binary','loss_binary','new_fp','removed_fp',
                             'new_strict','removed_strict','new_missed','removed_missed')}


def coverage(rows,k):
    used = [r for r in rows if r[k] in (T,F)]
    return dict(routed=sum(r[k] is not None for r in rows),
                undetermined=sum(r[k]==U for r in rows),binary=len(used),
                correct=sum(r[k]==r['truth'] for r in used),
                by_verdict={v:dict(Counter(r['truth'] for r in used if r[k]==v)) for v in (T,F)},
                reasons=dict(Counter(r[k+'_reason'] for r in rows)))


def report(rows):
    v = [r for r in rows if r['truth']!=MIXED]
    return dict(n=len(rows),scored=len(v),observations=sum(bool(r['points']) for r in v),
                references=dict(Counter(r['truth'] for r in rows)),
                counts={k:totals(v,k) for k in SYSTEMS},
                change={k:movement(v,k) for k in SYSTEMS if k!='D'},
                rules={k:coverage(v,k) for k in RULES},deferred=sum(bool(r['skips']) for r in v))


def summary(rows,previous):
    require(len(rows)==len({r['case'] for r in rows})==580 and len(previous)==280,'Changed evaluation size')
    prior = {r['case']:r for r in previous}
    for r in rows:
        require(set(r)=={'case','kind','truth','D','C','points','skips','legacy','explicit','legacy_reason',
                         'explicit_reason','series'} and re.fullmatch('[a-f0-9]{18}',r['case'])
                and r['kind'] in ('replay','transformed') and r['truth'] in (T,F,U,MIXED)
                and all(r[k] in (T,F,U,None) for k in SYSTEMS)
                and all(type(r[k]) is int and r[k]>=0 for k in ('points','series','skips'))
                and all(re.fullmatch('[a-z_]+',r[k+'_reason']) for k in RULES),'Bad case record')
        if r['kind']=='replay':
            p = prior[r['case']]
            require((r['truth'],r['points'],r['series'],r['skips'],r['D'],r['C'],r['legacy'],r['legacy_reason'])==
                    (p['truth'],p['n_points'],p['series_count'],p['deferred_nli_pairs'][0],p['results']['D'],
                     p['results']['C'],p['results']['calc'],p['reason']),'Historical result changed')
        else:
            require(r['series']<=3 and r['case'] not in prior,'Retrieval drift')
    old = [r for r in rows if r['kind']=='replay']
    primary = [r for r in old if prior[r['case']]['selection']=='independent']
    fresh = [r for r in rows if r['kind']=='transformed']
    require((len(old),len(primary),len(fresh))==(280,218,300),'Different subgroup')
    return dict(source='TSVer v2',promoted=False,independent_news_added=0,
                regression=report(primary),all_original=report(old),transformed=report(fresh))
