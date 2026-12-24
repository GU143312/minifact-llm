"""All rates have their own denominators. 'U' or invalid is never dropped."""
from collections import Counter,defaultdict
from functools import lru_cache
import math
import numpy as np
from grounding_study.risk_profile import minimum,upper,quantile
from .core import need
from .decision import RISKS

TRIALS=10_000
SEED=42
CAPS=dict(strict=20,missed=30,fp=50,extra_strict=20,extra_missed=30)
MAIN='aligned.X'
BASES=('literal.D','aligned.D')
LABELS='SRUI'


def decision(r,method):
    m,k=method.split('.')
    return r['pred'][m][k]


def subset(rows,key='balanced',truth=None):
    return [r for r in rows if r['part']==key and (truth is None or r['truth']==truth)]


def metrics(rows,method):
    matrix={k:{y:0 for y in LABELS} for k in ('S','R','extra','U')}
    for r in rows:
        tag='extra' if r['part']=='risk' else r['truth']
        matrix[tag][decision(r,method)]+=1
    s,r,e,u=(matrix[k] for k in ('S','R','extra','U'))
    ns,nr,ne,nu=[sum(x.values()) for x in (s,r,e,u)]
    a=s['S']+r['R']
    return dict(n=ns+nr,s=ns,r=nr,extra=ne,u=nu,correct=a,true_correct=s['S'],false_correct=r['R'],
                strict=r['S'],missed=nr-r['R'],fp=s['R'],true_u=s['U']+s['I'],false_u=r['U']+r['I'],
                extra_strict=e['S'],extra_missed=ne-e['R'],unknown_kept=u['U'],unknown_s=u['S'],
                unknown_r=u['R'],unknown_i=u['I'],matrix=matrix)


def intervals(n,k):
    need(0<=k<=n and n,'Invalid confidence denominator')
    return [round(1.-quantile(n-k,n),9),round(quantile(k,n),9)]


def pair_order(rows):
    part=defaultdict(dict)
    for r in subset(rows):
        g=part[r['pair']]
        need(r['truth'] in 'SR' and r['truth'] not in g,'Pair collision')
        g[r['truth']]=r
    need(part and all(set(g)==set('SR') for g in part.values()),'Incomplete pairs')
    return [(part[k]['S'],part[k]['R']) for k in sorted(part)]


def changes(rows,a,b,part='balanced',truth=None):
    panel=subset(rows,part,truth)
    x=Counter((decision(r,a),decision(r,b),r['truth']) for r in panel)
    fixed=sum(v for (i,j,k),v in x.items() if i!=k==j)
    lost=sum(v for (i,j,k),v in x.items() if i==k!=j)
    flips=sum(v for (i,j,k),v in x.items() if i!=j)
    return dict(n=len(panel),gained=fixed,lost=lost,changed=flips,net=fixed-lost)


def bootstrap(rows,old,new):
    pairs=pair_order(rows)
    a=np.array([[int(decision(r,new)==r['truth'])-int(decision(r,old)==r['truth'])
                 for r in p] for p in pairs],dtype=np.int16)
    n=len(pairs)
    rng=np.random.default_rng(SEED)
    def estimate(v):
        ix=rng.integers(0,n,size=(TRIALS,n),dtype=np.int32)
        return v[ix].sum(axis=1)
    individual=estimate(a[:,0])+estimate(a[:,1])
    block=estimate(a.sum(axis=1))
    def limits(v):
        return np.round(np.quantile(v/(2*n),[.025,.975],method='linear'),9).tolist()
    return dict(delta=int(a.sum()),stratified=limits(individual),pairs=limits(block),
                different_pairs=int((a.sum(axis=1)!=0).sum()))


def risk(rows,method,which):
    panel='risk' if which.startswith('extra_') else 'balanced'
    label='S' if which=='fp' else 'R'
    def counted(v):
        if which=='fp':
            return v=='R'
        return v=='S' if which.endswith('strict') else v!='R'
    return {x['id'] for x in subset(rows,panel,label) if counted(decision(x,method))}


def compare_risk(rows,old,new,which):
    before=risk(rows,old,which)
    after=risk(rows,new,which)
    p='risk' if which.startswith('extra_') else 'balanced'
    n=len(subset(rows,p,'S' if which=='fp' else 'R'))
    add,remove=len(after-before),len(before-after)
    value=upper(add,remove,n)
    return dict(n=n,before=len(before),after=len(after),added=add,removed=remove,
                change=round((add-remove)/n,9),limit=round(value,9),
                demonstrated=value<=0,minimum=minimum(n,before,after),not_higher=len(after)<=len(before))


def acceptance(rows,which=MAIN):
    for g,y,k in (('balanced','S',200),('balanced','R',200),('risk','R',200),('unknown','U',120)):
        need(len(subset(rows,g,y))==k,'Incorrect evaluation mix')
    need(len(rows)==720 and len(set(r['id'] for r in rows))==720,'Repeated sample')
    goal=metrics(rows,which)
    comparisons={}
    for method in BASES:
        base=metrics(rows,method)
        match=changes(rows,method,which)
        paired=bootstrap(rows,method,which)
        need(paired['delta']==match['net']==goal['correct']-base['correct'],'Wrong accuracy gain')
        result={k:compare_risk(rows,method,which,k) for k in RISKS}
        verdicts=dict(plus20=match['net']>=20,paired=paired['pairs'][0]>0,
             stratified=paired['stratified'][0]>0,
             not_higher=all(x['not_higher'] for x in result.values()),
             bounded=all(x['demonstrated'] for k,x in result.items() if k!='fp'))
        comparisons[method]=dict(metrics=base,moves=match,confidence=paired,risks=result,
                                checks=verdicts,passed=all(verdicts.values()))
    absolute={k:goal[k]<=cap for k,cap in CAPS.items()}
    absolute['over80']=goal['correct']>=321
    required=max(321,*(x['metrics']['correct']+20 for x in comparisons.values()))
    strictest={k:min(cap,*(x['metrics'][k] for x in comparisons.values())) for k,cap in CAPS.items()}
    excess={k:max(0,goal[k]-limit) for k,limit in strictest.items()}
    bands={k:intervals(200,goal[k]) for k in RISKS}
    bands['correct']=intervals(400,goal['correct'])
    bands['unknown_kept']=intervals(120,goal['unknown_kept'])
    return dict(method=which,metrics=goal,absolute=absolute,comparators=comparisons,bands=bands,
                required=required,short=max(0,required-goal['correct']),limits=strictest,excess=excess,
                numeric_pass=all(absolute.values()) and all(c['passed'] for c in comparisons.values()),
                deployment=False)


def slices(rows):
    groups={}
    for field in ('domain','year'):
        for v in sorted({r[field] for r in rows}):
            groups[field+'.'+str(v)]=[r for r in rows if r[field]==v]
            if field=='domain':
                groups['without.'+v]=[r for r in rows if r[field]!=v]
    for t in ('year','speech','number','unit','negation','multi'):
        groups['mention.'+t]=[r for r in rows if r['tags'][t]]
    for k in ('train_overlap','future','ruling','near_copy','many_dates','short','conditioned'):
        groups['with.'+k]=[r for r in rows if r['flags'][k]]
        groups['without.'+k]=[r for r in rows if not r['flags'][k]]
    for state in ('missing','other','partial','all'):
        groups['conditions.'+state]=[r for r in rows if r['coverage']['aligned']['state']==state]
    return {g:{m:metrics(v,m) for m in (*BASES,MAIN)} for g,v in groups.items()}
