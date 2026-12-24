"""Transfer the locked Snopes general-domain heads, without fitting on the new news."""
import argparse
from collections import defaultdict
from importlib.metadata import version
import math
import time
import numpy as np

from alignment_study import roles, verifier
from evidence_study import measure
from next_eval.common import now
from retrieval_study.judge import running
from .compare import select
from .core import (RUN, OUT, inputs, require, read, sha, stamp, object_sha, digest_code, bind,
                   VOTE, persist, unique, put)


ROOT=RUN/'transfer'
TAGS=('news','enriched')
MODES=dict(A0='adapt',A1='score',A2='verify')


def origin():
    p=roles.DIR
    plan=read(p/'choice.json')
    # Check both the historic head selection and original evaluation.
    choice=roles.authorization('claims_test')
    lock=read(p/'predictions.lock.json')
    require(plan['sources']==bind(verifier.CODE) and sha(p/'heads.json')==plan['readout']
            and sha(p/'grid.json')==plan['grid'] and lock['plan']==choice and
            lock['data']==sha(p/'predictions.json'), 'Previous scoring files changed')
    old=read(p/'predictions.json')
    for r in old:
        for mode in MODES.values():
            pred=verifier.classify(r['input'],mode,plan['selected'][mode])[0]
            require(pred==r['outcome'][mode], 'Old rule does not reproduce the old decision')
    return dict(plan=choice,head=plan['readout'],previous=lock['data'],n=len(old))


def register(create=False):
    return stamp(ROOT/'registration.json',dict(origin=origin(),modes=MODES,
        sources=digest_code('transfer.py','compare.py'),panels={g:sha(RUN/'data'/(g+'.lock.json'))
        for g in TAGS},primary=sha(RUN/'automatic.lock.json'),protocol=sha(OUT/'TRANSFER.md'),
        initial=sha(RUN/'compare/news/DC.lock.json')),create)


def items(tag,view):
    require(tag in TAGS and view in roles.VIEWS,'Unknown transfer study')
    for d in inputs(tag):
        for i,e in enumerate(d['evidence']):
            ref=e['answer']
            parts=[(0,len(ref))] if view=='passage' else roles.fragments(d['text'],ref)
            require(parts and all(0<=a<b<=len(ref) for a,b in parts),'Invalid span')
            for a,b in parts:
                yield dict(doc=d['id'],number=i,lo=a,hi=b,statement=d['text'],reference=ref[a:b])


def sentinel(d):
    ref=d['evidence'][0]['answer']
    return dict(doc=d['id'],number=0,lo=0,hi=len(ref),statement=d['text'],reference=ref)


def batch(tag,view,judge=None):
    left,right,_=roles.controls()
    steps=[sentinel(left),sentinel(right),*items(tag,view),sentinel(left)]
    path=ROOT/tag/view
    init=stamp(path/'session.json',dict(name=tag,view=view,registration=register(),
               records=object_sha(steps),n=len(steps)-3),judge is not None)
    files=[path/'journal'/f'{j:05d}.json' for j in range(len(steps))]
    missing=[j for j,p in enumerate(files) if not p.exists()]
    if missing:
        require(judge is not None and not (path/'sealed.json').exists(),'Transfer record missing')
        files[0].parent.mkdir(exist_ok=True,parents=True)
        for j in [k for k in (0,1) if k not in missing]+missing:
            t=time.perf_counter()
            outcome=judge(steps[j])
            seconds=time.perf_counter()-t
            roles.validate(outcome,view)
            if j not in missing:
                require(outcome==read(files[j])['result'],'Changed transfer control')
                continue
            put(files[j],dict(session=init,input=object_sha(steps[j]),result=outcome,utc=now(),
                              seconds=seconds))
            if j==1 or (j-1)%200==0 or j+1==len(steps):
                print(tag,view,j+1,'/',len(steps),now(),flush=True)
    require(set(files[0].parent.glob('*.json'))==set(files),'Unplanned transfer record')
    times=[]
    scores=[]
    for p,x in zip(files,steps,strict=True):
        r=read(p)
        require(r['session']==init and r['input']==object_sha(x) and
                0<r['seconds']<86400,'Invalid transfer record')
        roles.validate(r['result'],view)
        times.append(r['seconds'])
        scores.append(r['result'])
    require(scores[0]==scores[-1],'Unstable transfer control')
    old=read(roles.DIR/'claims_test'/view/'lock.json')
    require(old['choice']==origin()['plan'] and old['control']==object_sha(scores[:2]),
            'Control changed vs. the original Snopes evaluation')
    seal=stamp(path/'sealed.json',dict(session=init,journal=object_sha([sha(f) for f in files]),
        seconds=math.fsum(times[2:-1]),n=len(steps)-3,controls=object_sha(scores[:2])),
        judge is not None)
    return list(zip(steps[2:-1],scores[2:-1],strict=True)),seal


def run(view):
    expected='5.27.1' if view=='passage' else '4.57.6'
    require(version('transformers')==expected,'Wrong transformer version')
    register()
    with running(), roles.backend(view) as judge:
        for tag in TAGS:
            print(batch(tag,view,judge)[1],flush=True)


def compute(tag,create=False):
    with select(tag):
        docs,blocks,dc,lock=measure.reconstruct(tag)
    require(inputs(tag)==docs,'Wrong packet')
    observed={}
    seals={}
    for view in roles.VIEWS:
        entries,seals[view]=batch(tag,view)
        by=defaultdict(lambda:defaultdict(list))
        for r,result in entries:
            by[r['doc']][r['number']].append((r,result))
        require(set(by)==set(unique(docs)),'Incomplete transfer signal')
        observed[view]=by
    vectors=[]
    context=[]
    for d,base in zip(docs,dc,strict=True):
        k=d['id']
        full=observed['passage'][k]
        short=observed['fragment'][k]
        require(k==base['id'] and full.keys()==short.keys()==set(range(len(d['evidence'])))
                and all(len(v)==1 for v in full.values()),'Mismatched evidence packet')
        x,spans=verifier.role(d,{i:v[0] for i,v in full.items()},short)
        context.append(dict(id=k,anchors=spans))
        vectors.append(x)
    matrix=dict(blocks,evidence=np.vstack(vectors))
    heads=read(roles.DIR/'heads.json')
    options=read(roles.DIR/'choice.json')['selected']
    outcomes=[]
    for d in verifier.estimate(context,matrix,heads):
        v={}
        for alias,mode in MODES.items():
            y,why,ref=verifier.classify(d,mode,options[mode])
            v[alias]=VOTE[y]
            if alias=='A2':
                require(v[alias]=='U' or ref['side']==y,'Ungrounded decision')
                cite=ref
                detail=why
        outcomes.append(dict(id=d['id'],votes=v,reason=detail,link=cite))
    path=ROOT/tag
    f=persist(path/'output.json',outcomes,create)
    stamp(path/'sealed.json',dict(registration=register(),views=seals,dc=lock,output=f),create)
    return unique(outcomes)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['prepare','fragment','gpu','seal','verify'])
    mode=cli.parse_args().action
    if mode=='prepare':
        print(register(True),origin())
        for name in TAGS:
            print(name,[len(list(items(name,v))) for v in roles.VIEWS])
    elif mode in ('gpu','fragment'):
        run('passage' if mode=='gpu' else mode)
    else:
        for name in TAGS:
            print(name,len(compute(name,mode=='seal')))
