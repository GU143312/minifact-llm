"""Pre-declared diagnostics, no new selection. Never write predictions from a target-loaded run."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
import numpy as np
from .core import RUN,OUT,code,key,keyed,locked,need,read,save,sha,stamp
from .decision import (HELD,chosen,decide,evaluated,count)
from .inputs import links
from .cohort import get
from . import heads
from .census import inventory,previous
from .supplement import windows
from .metrics import acceptance
from .lexicon import canonical

FILE=RUN/'diagnosis'
PROGRAMS=['profile.py','heads.py','decision.py','signals.py','census.py','metrics.py']
LEVELS=(8,4,2,1)


def prefixes(items,limits):
    """Enumerate tied bins. For each refuting prefix, prefer the largest valid supporting suffix."""
    counts=defaultdict(Counter)
    total=Counter(k for k,s,allow in items)
    for k,s,allow in items:
        if allow:
            counts[s][k]+=1
    need(total['S'] and total['R'] and total['E'],'Missing group')
    states=[Counter()]
    for v in sorted(counts):
        states.append(states[-1]+counts[v])
    eligible=states[-1]
    support=min(j for j,v in enumerate(states) if eligible['R']-v['R']<=limits['strict']
                and eligible['E']-v['E']<=limits['extra_strict'])
    min_fp=None
    best=None
    n_eligible=0
    min_missed={}
    for j,p in enumerate(states):
        delta=total['R']-p['R']
        extra=total['E']-p['E']
        if p['S']<=limits['fp']:
            min_missed=dict(missed=delta,extra_missed=extra)
        if delta>limits['missed'] or extra>limits['extra_missed']:
            continue
        if min_fp is None:
            min_fp=p['S']
        if p['S']>limits['fp']:
            continue
        n_eligible+=1
        z=states[max(support,j)]
        correct=p['R']+eligible['S']-z['S']
        if best is None or correct>best:
            best=correct
    return dict(best=best,feasible=best is not None,min_fp=min_fp,cuts=n_eligible,
                min_missed=min_missed,blocked={k:total[k]-eligible[k] for k in ('S','R','E')})


def ranking(name,limits):
    choice,proof=chosen()
    panel,ref,parents=evaluated(name)
    rows=[]
    grouped=defaultdict(dict)
    for i,r in ref.items():
        if r['truth']=='U':
            continue
        x=panel[i]['aligned']
        s,u=x['scores'][choice['model']]
        allowed=x['available'] and u<choice['neutral']
        rows.append(('E' if r['part']=='risk' else r['truth'],s,allowed))
        if r['part']=='balanced':
            grouped[r['pair']][r['truth']]=s
    need(len(grouped)==200 and len(rows)==600,'Ranking population')
    signs=Counter('higher' if p['S']>p['R'] else 'lower' if p['R']>p['S'] else 'equal'
                  for p in grouped.values())
    return dict(pairs={k:signs[k] for k in ('higher','equal','lower')},limits=limits,
               fixed=prefixes(rows,limits),
               ungated=prefixes([(c,s,True) for c,s,v in rows],limits)),parents


def draw(meta,d):
    by=defaultdict(list)
    for j,r in enumerate(meta):
        by[r['pair']].append(j)
    groups={[1,2][i]:sorted([k for k in by if len(by[k])==i+1],key=lambda k:key('curve',k))
            for i in range(2)}
    keep={k for v in groups.values() for k in v[:len(v)//d]}
    out=[j for j,r in enumerate(meta) if r['pair'] in keep]
    need(len(out)==1280//d,'Wrong subset size')
    return out


def permute(y,meta):
    z=y.copy()
    for j,r in enumerate(meta):
        if y[j]!='U' and int(key('swap',r['pair'])[:8],16)%2:
            z[j]='R' if y[j]=='S' else 'S'
    need(Counter(y)==Counter(z) and np.any(y!=z),'Broken negative control')
    return z


def curves(create):
    choice=chosen()[1]
    train,y,folds,fit=heads.sample()
    _,model,modelsig=heads.frozen(False)
    data,meta,bound=heads.load('cal')
    links0,up=links('cal')
    ref=keyed(get('cal',True)[0])
    training=get('fit',True)[0]
    index={r['id']:j for j,r in enumerate(meta)}
    order=[index[q['views']['aligned']] for q in links0]
    test={k:v[order].astype(np.float64) for k,v in data.items()}
    summary=[]
    for d in (*LEVELS,0):
        ix=draw(training,d or 1)
        x=heads.subset(train,ix)
        labels=(y if d else permute(y,training))[ix]
        learned=heads.learning(x,labels,folds[ix],list(heads.BLOCKS) if d else ['Q'])
        if d==1:
            need(learned==model,'Full refit did not recover locked model')
        out=heads.predict(test,x,learned)
        for title,scores in out.items():
            answers={q['id']:decide(np.round(z,7),.5,.4,0) if meta[t]['available'] else 'U'
                     for t,q,z in zip(order,links0,scores,strict=True)}
            summary.append(dict(training=len(ix),model=title,negative=d==0,counts=count(ref,answers)))
        print('records',len(ix),'swapped' if not d else 'normal',flush=True)
    payload=dict(choice=choice,train=fit,models=modelsig,cal=bound,links=up,
                 code=code(*PROGRAMS),method=sha(OUT/'DIAGNOSIS.md'),
                 data=save(OUT/'curve.json',summary,create))
    return stamp(FILE/'curve.json',payload,create)


def reuse():
    training=previous()
    sets={}
    for n in HELD:
        docs=windows(n)[0]
        raw=Counter()
        spans=Counter()
        for r in docs.values():
            raw.update({s['doc'] for s in r['materials']['aligned']})
            spans.update({canonical(s['text']) for s in r['materials']['aligned']
                         if len(canonical(s['text']))>12})
        sets[n]=(raw,spans)
    out={}
    for a,b in (HELD,HELD[::-1]):
        docs=windows(a)[0]
        raw,spans=sets[a]
        elsewhere,other=sets[b]
        res=Counter()
        for r in docs.values():
            batch=r['materials']['aligned']
            res['repeated_doc']+=int(any(raw[p['doc']]>1 for p in batch))
            res['repeated_span']+=int(any(spans[canonical(p['text'])]>1 for p in batch))
            res['other_test_doc']+=int(any(p['doc'] in elsewhere for p in batch))
            res['other_test_span']+=int(any(canonical(p['text']) in other for p in batch))
            res['dev_doc']+=int(any(p['doc'] in training[0] for p in batch))
        out[a]=dict(res)
    return out


def run(create):
    c,curve=locked(FILE/'curve.json')
    need(c['data']==sha(OUT/'curve.json') and c['method']==sha(OUT/'DIAGNOSIS.md'),'Curve drift')
    extra=reuse()
    result={}
    parents={}
    for n in HELD:
        rows=read(OUT/(n+'.json'))
        goal=acceptance(rows)
        r,up=ranking(n,goal['limits'])
        need(extra[n]['dev_doc']==sum(t['flags']['reused_doc'] for t in rows),'Invalid overlap')
        result[n]=dict(**r,sharing=extra[n])
        parents[n]=up
    digest=save(OUT/'ranking.json',result,create)
    return stamp(FILE/'end.json',dict(code=code(*PROGRAMS),inputs=parents,curve=curve,data=digest),
                 create)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('task',choices=('curves','bounds'))
    p.add_argument('mode',choices=('create','verify'))
    a=p.parse_args()
    print((curves if a.task=='curves' else run)(a.mode=='create'))
