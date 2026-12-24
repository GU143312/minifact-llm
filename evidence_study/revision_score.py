"""Score both sides, keeping no-answer and support/absence transitions separate."""
from collections import Counter,defaultdict
import math
import re

from direct_study.common import T,F,U,require
from evidence_study.countercheck import apply
from evidence_study.revision_data import PAIRS

ARMS = ('D','D_check','C','C_check','C_date','C_value','C_literal')
REPLAY = dict(history=1094,news=400,extra=300,development=200)


def answer(r,k):
    source = r[k[0]]
    if k in ('D','C'):
        return source
    proposal = (r['literal_miss'] if k=='C_literal' else
                r['veto'] and (k.endswith('check') or k=='C_'+r['kind']))
    return apply(source,proposal)


def validated(r):
    require(set(r)=={'case','panel','event','truth','C','D','kind','literal_miss','veto'} and
            re.fullmatch(r'[0-9a-f]{16,18}',r['case']) and
            r['truth'] in (T,F,U) and all(r[k] in (T,F,U,None) for k in ('D','C')) and
            r['kind'] in ('none','date','value') and type(r['literal_miss']) is bool and
            type(r['veto']) is bool and (r['kind']!='none' or not r['veto']),'Invalid numerical audit row')
    for k in ARMS:
        require(answer(r,k)==r[k[0]] or (r[k[0]],answer(r,k))==(T,F),'Not a one-sided check')


def totals(rows,k):
    p = [answer(v,k) for v in rows]
    y = [v['truth'] for v in rows]
    base = [v[k[0]] for v in rows]
    cells = Counter(zip(y,p))
    changed = Counter(t for t,r,b in zip(y,p,base,strict=True) if r!=b)
    stats = dict(n=len(y),supported=y.count(T),refuted=y.count(F),nei=y.count(U),
                strict=cells[F,T],missed=y.count(F)-cells[F,F],abstain=p.count(U),invalid=p.count(None),
                changed=sum(changed.values()),caught=changed[F],rejected=changed[T],nei_shift=changed[U])
    if set(y)!={F}:
        stats.update(correct=sum(a==b for a,b in zip(p,y)),true_ok=cells[T,T],fp=cells[T,F],
                     false_ok=cells[F,F],nei_ok=cells[U,U],nei_to_true=cells[U,T],nei_to_false=cells[U,F])
    return stats


def cluster(rows):
    lookup = defaultdict(list)
    for r in rows:
        pair = r['event']
        require(re.fullmatch(r'[0-9a-f]{18}',pair),'Missing pair')
        lookup[pair].append(r)
    for pair,values in lookup.items():
        part = values[0]['panel']
        require(len(values)==2 and values[1]['panel']==part and
                {r['truth'] for r in values}==({T,U} if part=='missing' else {T,F}),
                'Mismatched or incomplete pair')
    return [lookup[k] for k in sorted(lookup)]


def interval(delta):
    """Quantiles of the paired mean change, resampling intact pairs (by cell multiplicity)."""
    import numpy as np
    require(delta and set(delta)<={-2,-1,0,1,2},'Expected paired scores')
    counts = Counter(delta)
    values = sorted(counts)
    n = len(delta)
    rng = np.random.default_rng(42)
    draws = rng.multinomial(n,[counts[v]/n for v in values],size=10000)
    z = sorted(int(x) for x in draws@np.asarray(values,dtype='int64'))
    return [z[250],z[9750]]


def sign_test(positive,negative):
    n = positive+negative
    return min(1.,2*sum(math.comb(n,x) for x in range(min(positive,negative)+1))/(2**n))


def pairs(rows,k):
    out = totals(rows,k)
    units = cluster(rows)
    def scores(key):
        return [sum(answer(row,key)==row['truth'] for row in group) for group in units]
    old,new = scores(k[0]),scores(k)
    item = [a-b for a,b in zip(new,old,strict=True)]
    full = [int(a==2)-int(b==2) for a,b in zip(new,old,strict=True)]
    a,b = full.count(1),full.count(-1)
    out.update(pairs=len(units),both=new.count(2),one=new.count(1),neither=new.count(0),
               pair_gain=a,pair_loss=b,unscaled_joint_change95=interval(full),
               unscaled_item_change95=interval(item),sign_p=sign_test(a,b))
    require(new.count(2)*2+new.count(1)==out['correct'] and
            sum(item)==out['caught']-out['rejected'] and sum(full)==new.count(2)-old.count(2),
            'Broken pair arithmetic')
    return out


def report(rows,paired):
    score = pairs if paired else totals
    base = {k:score(rows,k) for k in ARMS}
    by = {k:dict(checked=sum(x['kind']==k for x in rows),trigger=sum(r['veto'] and r['kind']==k for r in rows),
            rejection=Counter(r['truth'] for r in rows if r['veto'] and r['kind']==k and r['C']==T))
          for k in ('date','value')}
    return dict(n=len(rows),arms=base,checks=by)


def summary(rows,old,news):
    frames = defaultdict(list)
    known = {r['case']:('history',r['truth'],r['C'],r['D']) for r in old}
    known.update({r['case']:('news' if r['panel']=='main' else 'extra',r['truth'],r['results']['C'],
                              r['results']['D']) for r in news})
    require(len(known)==1794 and len(rows)==len({x['case'] for x in rows})==
            2*sum(PAIRS.values())+sum(REPLAY.values()),'Duplicate or missing items')
    for row in rows:
        validated(row)
        panel = row['panel']
        frames[panel].append(row)
        if row['case'] in known:
            require(known[row['case']]==(panel,row['truth'],row['C'],row['D']) and row['event'] is None,
                    'Historical predictions changed')
        else:
            require(panel in ('development',*PAIRS),'New case in news replay')
    require({k:len(v) for k,v in frames.items()}==dict(REPLAY,**{k:2*v for k,v in PAIRS.items()}),
            'Wrong subgroup size')
    require(len(cluster([x for k in PAIRS for x in frames[k]]))==sum(PAIRS.values()),'Not paired')
    groups = {k:report(v,k in PAIRS or k=='development') for k,v in sorted(frames.items())}
    primary = report(frames['number']+frames['year'],True)
    b,c = [primary['arms'][k] for k in ('C','C_check')]
    gates = dict(pair_lower_positive=c['unscaled_joint_change95'][0]>0,more_correct=c['correct']>b['correct'],
                 no_more_strict=c['strict']<=b['strict'],no_more_missed=c['missed']<=b['missed'],
                 no_more_false_alarm=c['fp']<=b['fp'])
    return dict(main=primary,panels=groups,gates=gates,all_primary=all(gates.values()),promoted=False)
