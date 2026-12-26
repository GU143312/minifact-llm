"""Hindsight feasibility only. No new classifier, cases, cut points or predictions are exported."""
from argparse import ArgumentParser
from collections import Counter
from functools import lru_cache
import numpy as np
from record_study import metrics as m
from . import ledger,gaps
from .shared import OUT,RUN,GROUPS,need,keyed,code,save,sha,stamp,locked,read

DESIGN=OUT/'BOUNDARY_PLAN.md'
LOCK=RUN/'boundary_plan.json'
METHODS=(*m.BASES,m.MAIN)
FILES=('boundary.py','ledger.py','gaps.py','record_study/metrics.py','grounding_study/risk_profile.py')


def freeze(make):
    if make and not LOCK.exists():
        need(not any((RUN/p).exists() for p in ['learn/plan.json','predictions','outcomes']),
             'Diagnostic design must precede selection')
    plan=stamp(LOCK,dict(design=sha(DESIGN),after=locked(RUN/'supplementary.json')[1],
                        code=code(*FILES)),make)
    if (RUN/'learn/plan.json').exists():
        need(read(LOCK)['utc']<read(RUN/'learn/plan.json')['utc'],'Selection preceded analysis plan')
    return plan


def rows(panel,scores):
    """Put all eligible examples in a stable order. Keep the unavailable in denominators."""
    meta=keyed(scores)
    need(keyed(panel).keys()==meta.keys(),'Unaligned scores')
    def entry(r):
        t=meta[r['id']]
        s,u=t['values']['Y']
        opened=t['a'] or t['c']
        need(type(s)==type(u)==int and type(opened)==bool and opened==r['availability'],'Bad score')
        label='E' if r['part']=='risk' else r['truth']
        return dict(label=label,s=s,u=u,enabled=opened,refs=tuple(m.decision(r,k) for k in METHODS))
    return [entry(r) for p in m.pair_order(panel) for r in p]+[
        entry(r) for r in panel if r['part']!='balanced']


def direction(items):
    n=sum(r['label']=='S' for r in items)
    d=Counter()
    for x,y in zip(items[:2*n:2],items[1:2*n:2],strict=True):
        need((x['label'],y['label'])==('S','R'),'Wrong pairs')
        key=('blocked' if not (x['enabled'] and y['enabled']) else
             'higher' if x['s']>y['s'] else 'tie' if x['s']==y['s'] else 'lower')
        d[key]+=1
    return {k:d[k] for k in ('higher','tie','lower','blocked')}


def targets(panel):
    controls={k:m.metrics(panel,k) for k in METHODS}
    return dict(base=gaps.target({k:controls[k] for k in m.BASES}),both=gaps.target(controls),
                keep=dict(none=0,baseline=max(controls[k]['unknown_kept'] for k in m.BASES),
                          half=60,four_fifths=96))


@lru_cache(maxsize=4)
def resamples(n):
    """Exact equivalent of the two 10k resamplings in record_study.metrics.bootstrap."""
    rng=np.random.default_rng(m.SEED)
    trials=m.TRIALS
    def draw():
        indices=rng.integers(0,n,size=(trials,n),dtype=np.int32)
        flat=indices+np.arange(trials,dtype=np.int32)[:,None]*n
        return np.bincount(flat.ravel(),minlength=trials*n).reshape(trials,n).astype(np.float32)
    a,b,c=draw(),draw(),draw()
    # All matrix products below are sums of integers smaller than 2**24.
    return np.block([[a,b],[c,c]])


def bootstrap_check(items):
    n=sum(r['label']=='S' for r in items)
    pairs=items[:n*2:2]+items[1:n*2:2]
    old=np.array([[p==r['label'] for p in r['refs']] for r in pairs],dtype=np.float32)
    baseline=None
    @lru_cache(maxsize=8192)
    def positive(cols,ordered_bits):
        nonlocal baseline
        weights=resamples(n)
        if baseline is None:
            baseline=weights@old
        gained=(weights@np.frombuffer(ordered_bits,dtype=np.uint8).astype(np.float32))[:,None]
        values=(gained-baseline[:,:cols]).reshape(2,m.TRIALS,cols)
        return bool(np.all(np.quantile(values,.025,axis=1,method='linear')>0))
    return positive


@lru_cache(maxsize=8)
def quantiles(n):
    return np.array([m.quantile(i,n) for i in range(n+1)])


def packet(items,points):
    tags=np.array([r['label'] for r in items])
    bins=np.array([points[r['s']] if r['enabled'] else 0 for r in items],dtype=np.int32)
    enabled=np.array([r['enabled'] for r in items])
    z=np.array([r['u'] for r in items],dtype=np.int64)
    control=np.array([r['refs'] for r in items])
    masks=[tags==k for k in 'SREU']
    for f in masks[1:3]:
        for pred in control.T:
            masks.extend([f&(pred=='R'),f&(pred=='S')])
    totals=[int(v.sum()) for v in masks]
    k=totals[0]
    need(k==totals[1]==totals[2] and k>0,'Unequal denominators')
    height=len(points)+1
    def prefix(gate):
        active=enabled&(z<gate)
        h=np.array([np.bincount(bins[active&v],minlength=height) for v in masks])
        return np.cumsum(h,axis=1,dtype=np.int32),totals
    def ordered(gate,low,high):
        active=enabled&(z<gate)
        a=active[:2*k:2]&(bins[:2*k:2]>high)
        b=active[1:2*k:2]&(bins[1:2*k:2]<=low)
        return np.concatenate((a,b)).tobytes()
    return prefix,ordered,bootstrap_check(items)


def constraints(prefix,totals,goal,cols,statistical):
    """Smallest cut meeting missed (left) and strict (right), largest meeting false alarms."""
    s=prefix[0]
    n=totals[1]
    left=right=0
    last=int(np.searchsorted(s,goal['fp'],side='right'))-1
    for j,kind in enumerate(('','extra_')):
        f=prefix[j+1]
        left=max(left,int(np.searchsorted(f,n-goal[kind+'missed'])))
        right=max(right,int(np.searchsorted(f,int(f[-1])-goal[kind+'strict'])))
        if not statistical or left==len(s) or right==len(s):
            continue
        q=quantiles(n)
        for a in range(cols):
            ix=4+2*(j*len(METHODS)+a)
            refuted,supported=prefix[ix:ix+2]
            # After a refutation prefix, missed means outside it, including blocked items.
            add=totals[ix]-refuted
            remove=f-refuted
            bound=q[add]+q[n-remove]<=1.
            left=max(left,int(np.searchsorted(bound,True)))
            # An eligible suffix is supported. The remainder is never counted as a strict miss.
            add=f[-1]-f-(supported[-1]-supported)
            remove=totals[ix+1]-supported[-1]+supported
            bound=q[add]+q[n-remove]<=1.
            right=max(right,int(np.searchsorted(bound,True)))
    return left,right,last


def fresh(goal,statistical):
    return dict(fp_overrun=None,room={k:None for k in goal['keep']},retained=None,
                all_tests=False if statistical else None)


def larger(a,b):
    return int(b) if a is None else max(a,int(b))


def reduce_one(panels,counts,policy,results,gate,level,statistical):
    cols=3 if level=='both' else 2
    ns=len(panels)
    limits=[constraints(v,z,d[level],cols,statistical) for (v,z),d in zip(counts,policy,strict=True)]
    left=max(x[0] for x in limits)
    right=max(x[1] for x in limits)
    last=min(x[2] for x in limits)
    size=len(counts[0][0][0])
    if max(left,right)>=size:
        return
    over=max(int(v[0,left])-p[level]['fp'] for (v,_),p in zip(counts,policy,strict=True))
    item=results[level]['bounded' if statistical else 'counts']
    if item['fp_overrun'] is None or item['fp_overrun']>over:
        item['fp_overrun']=over
    if last<left:
        return
    # For each refutation cut choose the longest allowed support suffix.
    low=np.arange(left,last+1)
    start=np.maximum(low,right)
    latest=np.full_like(low,size-1)
    streams=[]
    for (v,totals),p in zip(counts,policy,strict=True):
        s,r,_,u=v[:4]
        margin=s[-1]+r[low]-p[level]['correct']
        latest=np.minimum(latest,np.searchsorted(s,margin,side='right')-1)
        kept=totals[3]-u[-1]-u[low]
        streams.append((margin,kept,s,u,p['keep']))
    good=latest>=start
    if good.any():
        kept=np.minimum.reduce([base[good]+u[latest[good]] for _,base,_,u,_ in streams])
        item['retained']=larger(item['retained'],kept.max())
    for k in item['room']:
        first=start.copy()
        for _,base,_,u,keep in streams:
            first=np.maximum(first,np.searchsorted(u,keep[k]-base))
        idx=np.flatnonzero(first<size)
        if not len(idx):
            continue
        margins=np.minimum.reduce([delta[idx]-s[first[idx]] for delta,_,s,_,_ in streams])
        item['room'][k]=larger(item['room'][k],margins.max())
        if not statistical or item['all_tests'] or k!='none':
            continue
        for j in np.argsort(-margins):
            if margins[j]<0:
                break
            i=idx[j]
            if all(panels[h][2](cols,panels[h][1](gate,low[i],first[i])) for h in range(ns)):
                item['all_tests']=True
                break


def sweep(inputs,policy,fixed=None):
    opened=[i for items in inputs for i in items if i['enabled']]
    points={v:j+1 for j,v in enumerate(sorted({r['s'] for r in opened}))}
    gates=sorted({x['u'] for x in opened})
    gates=([fixed] if fixed is not None else gates+[gates[-1]+1 if gates else 0])
    panels=[packet(t,points) for t in inputs]
    need(len(inputs)==len(policy)>0,'Missing cut constraints')
    result={level:{'counts':fresh(policy[0],False),'bounded':fresh(policy[0],True)}
            for level in ('base','both')}
    for gate in gates:
        counts=[p[0](gate) for p in panels]
        # The most permissive direction thresholds still cannot refute unavailable items.
        if any(int(v[t,-1])<z[t]-q['base'][field] for (v,z),q in zip(counts,policy,strict=True)
               for t,field in [(1,'missed'),(2,'extra_missed')]):
            continue
        for level in result:
            for statistical in (False,True):
                reduce_one(panels,counts,policy,result,gate,level,statistical)
    return dict(gates=len(gates),positions=len(points)+1,tests=result)


def calculate(panels,values,rule):
    ordered={n:rows(panel,values[n]) for n,panel in panels.items()}
    policy={n:targets(p) for n,p in panels.items()}
    result={}
    for family in (*GROUPS,'shared'):
        names=GROUPS if family=='shared' else (family,)
        data=[ordered[n] for n in names]
        goals=[policy[n] for n in names]
        result[family]=dict(fixed=sweep(data,goals,rule['neutral']*100000),free=sweep(data,goals))
    return dict(order={n:direction(v) for n,v in ordered.items()},policy=policy,limits=result)


def run(make):
    pre=freeze(False)
    panels,sig=ledger.tables()
    info,export=locked(ledger.HERE/'exports.json')
    path=OUT/'values.json'
    need(info['tables']['values']['output']==sha(path),'Changed frozen scores')
    _,given=locked(ledger.HERE/'reference.json')
    spec,choice=locked(RUN/'learn/selection.json')
    need(sha(OUT/'development.json')==spec['summary'],'Changed choice')
    rule=read(OUT/'development.json')['winner']['rule']
    result=calculate(panels,read(path),rule)
    output=save(OUT/'boundary.json',result,make)
    return stamp(ledger.HERE/'boundary.json',dict(plan=pre,parent=sig,export=export,source=given,
                 choice=choice,output=output),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('plan','check','create','verify'))
    a=p.parse_args()
    print(freeze(a.action=='plan') if a.action in ('plan','check') else run(a.action=='create'))
