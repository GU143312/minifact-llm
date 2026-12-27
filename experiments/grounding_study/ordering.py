"""Separate local rank inversions from a bad operating point. No threshold fitting."""
import argparse
from collections import Counter, defaultdict
from itertools import groupby
from math import isfinite

from .core import OUT, RUN, bind, labels, metadata, require, sha, stamp
from .apply import predictions
from .candidate import components
from .controlled import AXES
from .export import serial, result, safe, write_value

BASE=RUN/'method'
PANELS=('cross_test','numeric','speech')
SCORES=('X','c','a','article','delta','edits')


def plan(write):
    p=BASE/'ordering.lock.json'
    if write and not p.exists():
        require(not any((RUN/'dc'/k/'baseline').exists() for k in PANELS),
                'Order diagnostic must precede observations')
    return stamp(p,dict(code=bind(['grounding_study/'+v+'.py' for v in
                 ('ordering','apply','candidate','controlled','core')]),
                 note=sha(OUT/'ORDERING.md'),method=sha(BASE/'plan.json'),
                 inputs={k:metadata(k)[1] for k in PANELS},scores=list(SCORES)),write)


def groups(name,items):
    by=defaultdict(list)
    for r in items:
        key=(r['group'],r.get('axis') if name=='numeric' else r.get('word'))
        by[key].append(r)
    for k,data in by.items():
        require(len(data)==2,'Expected two rows')
        if name=='cross_test':
            if data[0]['kind']=='missing':
                continue
            yield 'revision',data,('a','b')
        if name=='numeric':
            require(k[1] in AXES,'Unknown quantity')
            for suffix in ('','_first','_last'):
                yield k[1]+suffix,data,('high'+suffix,'low'+suffix)
        if name=='speech':
            require({r['axis'] for r in data}=={'quote','record'},'Wrong target comparison')
            for suffix in ('','_reverse'):
                yield 'speech'+suffix,data,('oc'+suffix,'co'+suffix)


def dense(values):
    require(len(values)==4 and all(isfinite(x) for x in values),'Invalid signal')
    levels=sorted(set(values))
    return ''.join(str(levels.index(x)) for x in values)


def grid(y,z):
    require(y in ('SRRS','RSSR') and len(z)==4 and set(z)<=set('0123'),
            'Not two crossed binary contrasts')
    def one(i,j):
        if y[i]=='R':
            i,j=j,i
        require(y[i]=='S' and y[j]=='R','Pair direction')
        return 1 if z[i]>z[j] else (-1 if z[i]<z[j] else 0)
    row=[one(0,1),one(2,3)]
    col=[one(0,2),one(1,3)]
    low=min(v for v,t in zip(z,y) if t=='S')
    high=max(v for v,t in zip(z,y) if t=='R')
    require((low>high)==(sum(row+col)==4),'Local separation identity')
    return dict(groups=1,evidence=row.count(1),claim=col.count(1),
                tie_evidence=row.count(0),tie_claim=col.count(0),
                separable=int(low>high),border=int(low==high),inverted=int(low<high))


def account(y,z,chosen,ungated):
    a=grid(y,z)
    if not a['separable']:
        require(chosen!=y and ungated!=y,'Nonmonotone perfect result')
        return 'order'
    if chosen==y:
        require(ungated==y,'Unexpected gate direction')
        return 'perfect'
    return 'stop' if ungated==y else 'threshold'


def records(name):
    pred,fp=predictions(name)
    ids=serial(name)
    answer={u['id']:u['votes'] for u in result(name)['rows']}
    items=[]
    for test,pair,keys in groups(name,labels(name)):
        vote=[]
        truth=''
        for r in pair:
            for k in keys:
                row=pred[r['cases'][k]]
                require(row['answer']==answer[r['id']][k],'Control changed')
                vote.append(row)
                truth+=r['truth'][k]
        z={m:dense([components(t)['X'] if m=='X' else t['signal'][m] for t in vote])
           for m in SCORES}
        items.append(dict(test=test,ids=[ids[q['id']] for q in pair],views=list(keys),truth=truth,
            chosen=''.join(q['answer']['X'] for q in vote),
            ungated=''.join(q['answer']['no_gate'] for q in vote),ranks=z))
    return items,fp

def summary(rows):
    counts=defaultdict(Counter)
    reasons=Counter({k:0 for k in ('order','perfect','threshold','stop')})
    for rec in rows:
        y=rec['truth']
        z=rec['ranks']
        require(tuple(z)==SCORES,'Missing score')
        for m in SCORES:
            counts[m].update(grid(y,z[m]))
        reasons[account(y,z['X'],rec['chosen'],rec['ungated'])]+=1
    require(sum(reasons.values())==len(rows) and
            counts['X']['separable']==len(rows)-reasons['order'],'Denominator drift')
    return dict(scores={k:dict(c) for k,c in counts.items()},breakdown=dict(reasons))


def export(create):
    declaration=plan(False)
    obs={}
    rows=[]
    for name in PANELS:
        data,obs[name]=records(name)
        rows.extend(data)
    size={'revision':136,'speech':24,'speech_reverse':24,
          **{k+s:12 for k in AXES for s in ('','_last','_first')}}
    require(Counter(r['test'] for r in rows)==size,'Unexpected grid count')
    key=lambda t:t['test']
    stats={t:summary(list(seq)) for t,seq in groupby(sorted(rows,key=key),key)}
    out=dict(summary=stats,rows=rows)
    safe(out)
    path=OUT/'ordering.json'
    write_value(path,out,create)
    print({k:v['breakdown'] for k,v in stats.items()})
    return stamp(BASE/'ordering.results.lock.json',dict(plan=declaration,inputs=obs,
                 output=sha(path)),create)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=('plan','check','seal','verify'))
    mode=cli.parse_args().action
    print(plan(mode=='plan') if mode in ('plan','check') else export(mode=='seal'))
