"""Hindsight count envelope. The output contains no tuned thresholds or test-time decisions."""
from argparse import ArgumentParser
from collections import Counter
import numpy as np
from .core import RUN,OUT,code,keyed,need,read,save,sha,stamp
from .decision import blind,chosen,HELD,evaluated,LIMITS,RISKS,REFERENCE,count
from .cohort import get
from .metrics import CAPS
from .census import locator

TAGS='SREU'
CODE=['stopping.py','metrics.py','decision.py','cohort.py','census.py']
LOCK=RUN/'exports'/'stopping_plan.json'


def freeze(create):
    return stamp(LOCK,dict(code=code(*CODE),choice=chosen()[1],outline=sha(OUT/'STOPPING.md')),create)


def envelope(observations,limits,required,targets,fixed=None):
    """Enumerate all gate levels and ordered pairs of cuts, without splitting tied values."""
    n=Counter(r['label'] for r in observations)
    need(set(n)==set(TAGS) and all(0<=x<=n['U'] for x in targets.values()),'Insufficient test strata')
    best={k:None for k in targets}
    maximum=None
    cases=[r for r in observations if r['open']]
    values=sorted({r['support'] for r in cases})
    indices={score:i+1 for i,score in enumerate(values)}
    groups=np.array([TAGS.index(x['label']) for x in cases],dtype=np.int32)
    bins=np.array([indices[x['support']] for x in cases],dtype=np.int32)
    neutral=np.array([x['neutral'] for x in cases])
    gates=([fixed] if fixed is not None else sorted(set(neutral.tolist()))+[float('inf')])
    for cutoff in gates:
        allowed=neutral<cutoff
        h=np.zeros((4,len(values)+1),dtype=np.int32)
        np.add.at(h,(groups[allowed],bins[allowed]),1)
        s,r,e,u=np.cumsum(h,axis=1)
        # Prefix ends just before j. Remaining mass at or above j can be supported.
        valid=np.flatnonzero((n['R']-r<=limits['missed'])&(n['E']-e<=limits['extra_missed'])
                            &(s<=limits['fp']))
        if not len(valid):
            continue
        first=max(np.searchsorted(r,r[-1]-limits['strict']),np.searchsorted(e,e[-1]-limits['extra_strict']))
        earliest=np.maximum(first,valid)
        cap=s[-1]+r[valid]-required
        latest=np.searchsorted(s,cap,side='right')-1
        feasible=latest>=earliest
        if feasible.any():
            value=int(np.max(n['U']-u[-1]-u[valid[feasible]]+u[latest[feasible]]))
            if maximum is None or value>maximum:
                maximum=value
        for name,minimum in targets.items():
            min_unknown=minimum-n['U']+u[-1]+u[valid]
            begin=np.maximum(earliest,np.searchsorted(u,min_unknown))
            good=begin<len(s)
            if good.any():
                correct=int(np.max(s[-1]-s[begin[good]]+r[valid[good]]))
                if best[name] is None or correct>best[name]:
                    best[name]=correct
    return dict(gates=len(gates),retained=maximum,correct=best)


def analyze(name):
    settings,winner=chosen()
    if name=='cal':
        data,s=blind('cal')
        u,rev=get('cal',True)
        ref=keyed(u)
        origins=dict(cal=s,labels=rev)
        n,extra,cap=140,100,dict(zip(RISKS,LIMITS,strict=True))
    else:
        data,ref,origins=evaluated(name)
        n,extra,cap=200,120,CAPS
    def summary(view,m):
        return count(ref,{i:q[view]['verdict'][m] for i,q in data.items()})
    actual=summary('aligned','X')
    base=[summary(z,'D') for z in REFERENCE]
    final={k:min(limit,*(d[k] for d in base)) for k,limit in cap.items()}
    bound=2*n*4//5+1
    target=max(bound,max(d['correct'] for d in base)+n//10)
    goals={'none':0,'D':max(d['unknown_kept'] for d in base),'half':extra//2,'four_fifths':extra*4//5}
    loc=locator(ref)
    obs=[]
    for i,r in data.items():
        claim=r['aligned']
        s,u=claim['scores'][settings['model']]
        q=ref[i]
        obs.append(dict(id=loc[i][0],label='E' if q['part']=='risk' else q['truth'],
                        support=s,neutral=u,open=bool(claim['available'])))
    obs.sort(key=lambda x:x['id'])
    need(Counter(z['label'] for z in obs)==dict(S=n,R=n,E=n,U=extra),'Wrong population')
    results={}
    for kind,limits,minimum in [('strict',final,target),('absolute',cap,bound)]:
        fixed=envelope(obs,limits,minimum,goals,settings['neutral'])
        all_scores=envelope(obs,limits,minimum,goals)
        if all(actual[k]<=limits[k] for k in RISKS) and actual['correct']>=minimum:
            need(fixed['retained']>=actual['unknown_kept'],'Envelope does not contain X')
        for a,b in [(fixed['retained'],all_scores['retained']),
                    *((fixed['correct'][t],all_scores['correct'][t]) for t in goals)]:
            need(a is None or b is not None and b>=a,'Gate monotonicity')
        results[kind]=dict(limits=limits,required=minimum,fixed=fixed,all=all_scores)
    return dict(denominator=2*n,unknown=extra,x=actual,targets=goals,
                counts=results,rows=obs),origins


def run(create):
    proof=freeze(False)
    result={}
    parents={}
    for n in ('cal',*HELD):
        result[n],parents[n]=analyze(n)
    f=save(OUT/'stopping.json',result,create)
    return stamp(RUN/'exports'/'stopping.json',dict(inputs=parents,design=proof,data=f),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('freeze','create','verify'))
    a=cli.parse_args()
    print(freeze(True) if a.mode=='freeze' else run(a.mode=='create'))
