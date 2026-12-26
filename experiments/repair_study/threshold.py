"""Development comparisons. Convert per-split excess counts to basis points."""
from decimal import Decimal,ROUND_HALF_UP
from record_study import decision
from . import kernel
from .shared import need,TRAIN,keyed

RISK=('strict','missed','extra_strict','extra_missed')
KEYS=(*RISK,'fp','correct')
CHECK=TRAIN[1:]


def mincap(n,base,aligned,other):
    return min(n*base//100,aligned,other)


def limits(n,a,b,x):
    d={k:mincap(n,10 if k.endswith('strict') else 15,a[k],b[k]) for k in RISK}
    caps={k:min(d[k],x[k]) for k in RISK}
    caps['fp']=min(mincap(n,25,a['fp'],b['fp']),x['fp']-1)
    caps['correct']=max(n*8//5+1,max(a['correct'],b['correct'])+(2*n+19)//20,x['correct']+1)
    return dict(n=n,baseline=d,required=caps)


def control(ref,previous):
    def count(k,m):
        return decision.count(ref,{i:v[m] for i,v in previous[k].items()})
    a=count('A','D')
    b=count('L','D')
    x=count('A','X')
    n=sum(r['part']=='balanced' and r['truth']=='S' for r in ref.values())
    need(n in (140,200) and sum(r['part']=='risk' for r in ref.values())==n and
         sum(r['part']=='balanced' for r in ref.values())==2*n,'Invalid development sample')
    return dict(limits=limits(n,a,b,x),reference=dict(A=a,L=b,X=x))


def bp(gap,n):
    need(n>0,'No denominator')
    return int((Decimal(max(0,gap))*10000/Decimal(n)).quantize(Decimal('1'),rounding=ROUND_HALF_UP))


def rank(stats,parents,index):
    need(stats.keys()==parents.keys() and stats,'Unaligned splits')
    base=[]
    full=[]
    guard=[]
    for name,row in stats.items():
        item=parents[name]
        limits=item['limits']
        cap=limits['required']
        n=limits['n']
        for k in RISK:
            base.append(bp(row[k]-limits['baseline'][k],n))
            guard.append(bp(row[k]-item['reference']['X'][k],n))
            full.append(bp(row[k]-cap[k],n))
        full.extend([bp(row['fp']-cap['fp'],n),bp(cap['correct']-row['correct'],2*n)])
    return [max(base),sum(base),max(full),sum(full),sum(guard),
            -sum(x['correct'] for x in stats.values()),-sum(x['unknown_kept'] for x in stats.values()),
            sum(x['strict']+x['extra_strict'] for x in stats.values()),index]


def search(values,parents,orders,answers,usable,big):
    need(list(parents)==list(CHECK),'Need three held-out development comparisons')
    candidates=[]
    for index,rule in enumerate(kernel.grid(big)):
        counts={}
        for group in CHECK:
            scores=values[group][rule['title'],rule['penalty']]
            verdict=kernel.predict(scores,usable[group],rule)
            counts[group]=decision.count(answers[group],dict(zip(orders[group],verdict.tolist(),strict=True)))
        candidates.append(dict(index=index,rule=rule,counts=counts,key=rank(counts,parents,index)))
    return candidates


def summary(candidates,parents,big):
    need([c['rule'] for c in candidates]==kernel.grid(big),'Missing settings')
    for j,c in enumerate(candidates):
        need(c['index']==j and rank(c['counts'],parents,j)==c['key'],'Selection order changed')
    def best(group):
        return min(group,key=lambda c:c['key'])
    return dict(winner=best(candidates),reference=parents,n=len(candidates),
                 safe=sum(c['key'][0]==0 for c in candidates),
                 passed=sum(c['key'][2]==0 for c in candidates),
                 most_correct=min(candidates,key=lambda c:(c['key'][5],c['key'])),
                 by_title={t:best(c for c in candidates if c['rule']['title']==t) for t in kernel.titles(big)})
