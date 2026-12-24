"""Separate public replay of calibration feasibility.

Scan the SUPPORT cut first. Only order statistics of eligible scores are used.
The main solver instead fixes the REFUTATION prefix, with dense cumulative histograms.
"""
from collections import Counter,defaultdict
from functools import lru_cache
import numpy as np

COMPARATORS=['literal.D','aligned.D','aligned.X']
LEVELS=['base','both']


def require(value,message):
    if not value:
        raise ValueError('Boundary replay: '+message)


def limits(prior,panel):
    existing=[prior.ledger(panel,a)[0] for a in COMPARATORS]
    requirements={}
    for level,which in zip(LEVELS,[2,3],strict=True):
        here={key:min([cap]+[r[key] for r in existing[:which]]) for key,cap in zip(
                     prior.DIRECTION,prior.CAP,strict=True)}
        here['correct']=max(321,*(r['correct']+20 for r in existing[:2]))
        if which==3:
            here['correct']=max(here['correct'],existing[2]['correct']+1)
            here['fp']=min(here['fp'],existing[2]['fp']-1)
        requirements[level]=here
    requirements['keep']=dict(none=0,baseline=max(r['unknown_kept'] for r in existing[:2]),
                              half=60,four_fifths=96)
    return requirements


def make_panel(prior,rows,values):
    readings={r['id']:r for r in values}
    require(set(readings)=={x['id'] for x in rows} and len(readings)==len(rows)==720,'alignment')
    pairs=defaultdict(dict)
    examples=[]
    for r in rows:
        t=readings[r['id']]
        v=t['values']['Y'] if t['a'] or t['c'] else None
        k='E' if r['part']=='risk' else r['truth']
        if k in ('R','S'):
            pairs[r['pair']][k]=v
        examples.append((k,v,[prior.pred(r,m) for m in COMPARATORS]))
    require(len(pairs)==200 and all(set(p)=={'S','R'} for p in pairs.values()),'incomplete pair')
    order=Counter()
    for pair in pairs.values():
        s,r=pair['S'],pair['R']
        if s is None or r is None:
            order['blocked']+=1
        elif s[0]==r[0]:
            order['tie']+=1
        else:
            order['higher' if s[0]>r[0] else 'lower']+=1
    ranking={k:order[k] for k in ['blocked','tie','higher','lower']}
    return examples,ranking


def boot(prior,rows):
    ordered=[x for x in rows if x['part']=='balanced']
    @lru_cache(maxsize=4096)
    def passed(packed,level):
        correct=np.unpackbits(np.frombuffer(packed,dtype=np.uint8))[:400]
        current=[dict(r,pred=dict(**r['pred'],cut=dict(t=r['truth'] if answer else 'U')))
                 for r,answer in zip(ordered,correct,strict=True)]
        for name in COMPARATORS[:2+(level=='both')][::-1]:
            result=prior.bootstrap(current,name,'cut.t')
            if result['stratified'][0]<=0 or result['pairs'][0]<=0:
                return False
        return True
    return passed


def facts(raw,check,grid,quantiles):
    tag=np.array([k for k,_,_ in raw])
    scores=np.array([v or (0,0) for k,v,p in raw])
    refs=np.array([p for k,v,p in raw])
    available=np.array([v is not None for k,v,p in raw])
    main=(tag=='S')|(tag=='R')
    old={}
    for k in 'RE':
        for i,col in enumerate(refs.T):
            for risk in ('strict','missed'):
                old[k,i,risk]=((col=='S' if risk=='strict' else col!='R')&(tag==k))
    def at(z):
        eligible=available&(scores[:,1]<z)
        # Rank all cut values by direct comparisons with each slice.
        d=scores[:,0]
        def before(mask):
            return np.searchsorted(np.sort(d[eligible&mask]),grid)
        buckets={k:before(tag==k) for k in 'SREU'}
        def passed(level,lo,hi):
            ok=eligible&(((d>=grid[hi])&(tag=='S'))|((d<grid[lo])&(tag=='R')))
            return check(np.packbits(ok[main]).tobytes(),level)
        @lru_cache(None)
        def safe(k,i,risk):
            flag=old[k,i,risk]
            subset=before(flag)
            bad=subset[-1]-subset if risk=='strict' else int(flag.sum())-subset
            lost=int(flag.sum())-bad
            count=(buckets[k][-1]-buckets[k]) if risk=='strict' else 200-buckets[k]
            added=count-bad
            table=quantiles
            return table[added] <= 1-table[200-lost]
        return buckets,safe,passed
    return at


def first_ok(x):
    indices=np.flatnonzero(x)
    return int(indices[0]) if len(indices) else len(x)


def optimize(target,group,level,kind,stats,size):
    max_left=size-1
    min_left=min_right=0
    for q,(slots,confidence,_) in zip(target,group,strict=True):
        goal=q[level]
        max_left=min(max_left,first_ok(slots['S']>goal['fp'])-1)
        for k,prefix in [('R',''),('E','extra_')]:
            misses=200-slots[k]<=goal[prefix+'missed']
            strict=slots[k][-1]-slots[k]<=goal[prefix+'strict']
            if kind=='bounded':
                for i in range(2+(level=='both')):
                    misses &= confidence(k,i,'missed')
                    strict &= confidence(k,i,'strict')
            min_right=max(min_right,first_ok(strict))
            min_left=max(min_left,first_ok(misses))
    if max(min_left,min_right)>=size:
        return
    errors=[int(slots['S'][min_left])-q[level]['fp'] for q,(slots,_,_) in zip(target,group,strict=True)]
    upper=stats['fp_overrun']
    stats['fp_overrun']=max(errors) if upper is None else min(upper,max(errors))
    if min_left>max_left:
        return
    # The support decision comes first here. Increasing the refutation cut can only
    # improve correctness on counterexamples, and can never fix a real claim.
    high=np.arange(max(min_right,min_left),size)
    bottom=np.full_like(high,min_left)
    ceiling=np.minimum(high,max_left)
    material=[]
    for q,(slots,_,_) in zip(target,group,strict=True):
        value=slots['S'][-1]-slots['S'][high]
        missing=q[level]['correct']-value
        left=slots['R']
        bottom=np.maximum(bottom,np.searchsorted(left,missing))
        unknown=slots['U']
        unclaimed=120-unknown[-1]+unknown[high]
        material.append((left,missing,unknown,unclaimed,q))
    ok=bottom<=ceiling
    if np.any(ok):
        best=np.min([remaining[ok]-u[bottom[ok]] for _,_,u,remaining,_ in material],axis=0)
        stats['retained']=max(int(best.max()),stats['retained'] or 0)
    for task in stats['room']:
        largest=ceiling.copy()
        for _,_,u,remaining,q in material:
            cap=remaining-q['keep'][task]
            largest=np.minimum(largest,np.searchsorted(u,cap,side='right')-1)
        valid=largest>=min_left
        if not valid.any():
            continue
        margins=np.min([f[largest[valid]]-loss[valid] for f,loss,*_ in material],axis=0)
        current=stats['room'][task]
        stats['room'][task]=int(margins.max()) if current is None else max(int(margins.max()),current)
        if task!='none' or kind!='bounded' or stats['all_tests']:
            continue
        v=high[valid]
        w=largest[valid]
        for pos in margins.argsort()[::-1]:
            if margins[pos]<0:
                break
            if all(decision(level,w[pos],v[pos]) for _,_,decision in group):
                stats['all_tests']=True
                break


def evaluate(raws,policy,checks,quantiles,fixed):
    pairs=[v for raw in raws for _,v,_ in raw if v is not None]
    # Last position leaves no supported or enabled items to its right.
    d=sorted({v[0] for v in pairs})
    neutral=sorted({v[1] for v in pairs})
    grid=np.array(d+[(max(d)+1) if d else 0],dtype=np.int64)
    if fixed is None:
        levels=neutral+[(max(neutral)+1) if neutral else 0]
    else:
        levels=[fixed]
    observers=[facts(r,c,grid,quantiles) for r,c in zip(raws,checks,strict=True)]
    tests={level:{mode:dict(fp_overrun=None,room={k:None for k in policy[0]['keep']},
            retained=None,all_tests=None if mode=='counts' else False) for mode in ['counts','bounded']}
           for level in LEVELS}
    for z in levels:
        at=[f(z) for f in observers]
        if min(raw[k][-1] for raw,_,_ in at for k in 'RE')<170:
            continue
        for setting,metrics in tests.items():
            for mode,data in metrics.items():
                optimize(policy,at,setting,mode,data,len(grid))
    return dict(gates=len(levels),positions=len(grid),tests=tests)


def verify(prior,panels,values,rule,record):
    source={}
    checks={}
    goals={}
    order={}
    q=np.array([prior.largest(i,200) for i in range(201)])
    for n,panel in panels.items():
        source[n],order[n]=make_panel(prior,panel,values[n])
        goals[n]=limits(prior,panel)
        checks[n]=boot(prior,panel)
    require(order==record['order'] and goals==record['policy'],'order or goals')
    expected={}
    for scope in ['late','early','shared']:
        names=list(panels.keys()) if scope=='shared' else [scope]
        arguments=[[a[n] for n in names] for a in (source,goals,checks)]
        expected[scope]={k:evaluate(*arguments,q,z) for k,z in (
            ('fixed',rule['neutral']*100000),('free',None))}
    require(expected==record['limits'],'feasibility or safety boundary')
    return 24
