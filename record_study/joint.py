"""Joint premise score before and after transfer. Both use the exact same tokens."""
from argparse import ArgumentParser
import math
import time
from .core import code, key, keyed, locked, need, now, read, save, sha, stamp
from .inputs import OUTPUT, panel
from .transfer import (ANCHORS, PROGRAMS, audit, logits, network, pack, reload,
                       running, local_core)

BLOCK=10
STAGES=('untuned','trained')


def prepare(name,create):
    need(name not in ('fit','empty_fit'),'No in-sample transfer scores')
    rows,sig=panel(name)
    rows=sorted(rows,key=lambda p:(sum(map(len,p['passages']))+len(p['text']),p['id']))
    run=audit()[1]
    d=OUTPUT/name/'joint'
    plan=stamp(d/'plan.json',dict(inputs=sig,training=run,code=code('joint.py',*PROGRAMS),
               stages=list(STAGES),block=BLOCK,controls=key(ANCHORS),order=key(rows)),create)
    return rows,d,plan,run


def groups(rows):
    yield 'first',ANCHORS
    for i in range(0,len(rows),BLOCK):
        yield '%06d'%i,rows[i:i+BLOCK]
    yield 'last',ANCHORS


def produce(name):
    rows,d,plan,learned=prepare(name,True)
    with running(),local_core():
        torch,tok,model=network()
        tokens={s['id']:pack(tok,s) for s in ANCHORS+rows}
        for stage in STAGES:
            if stage=='trained':
                need(reload(torch,tok,model)==learned,'Transfer changed')
            for j,(namepart,group) in enumerate(groups(rows)):
                p=d/stage/(namepart+'.json')
                seq=[tokens[r['id']] for r in group]
                if p.exists():
                    if j==0:
                        need(read(p)['logits']==logits(torch,tok,model,seq),'Different session')
                    continue
                need(not (d/'end.json').exists(),'Missing sealed scores')
                t=time.perf_counter()
                scores=logits(torch,tok,model,seq)
                save(p,dict(plan=plan,utc=now(),stage=stage,inputs=key(group),tokens=key(seq),
                          kept=[a['kept'] for a in seq],lengths=[a['lengths'] for a in seq],
                          logits=scores,seconds=time.perf_counter()-t),True)
                if j%50==0 or namepart=='last':
                    print(now(),name,stage,namepart,len(rows),flush=True)
    return collect(name,True)[1]


def collect(name,create=False):
    rows,d,plan,learned=prepare(name,False)
    by={s['id']:{} for s in rows}
    hashes=[]
    secs={k:[] for k in STAGES}
    cut=0
    control=audit()[0]
    for part,group in groups(rows):
        template=None
        for stage in STAGES:
            p=d/stage/(part+'.json')
            v=read(p)
            need(v['plan']==plan and v['stage']==stage and v['inputs']==key(group)
                 and v['seconds']>0 and len(v['tokens'])==64,'Broken model batch')
            summary=(v['tokens'],v['lengths'],v['kept'])
            if stage=='untuned':
                template=summary
            need(summary==template,'Non-identical premises')
            hashes.append(sha(p))
            if part in ('first','last'):
                need(v['logits']==control['before' if stage=='untuned' else 'after'],'Control drift')
                continue
            for r,z,sizes,keep in zip(group,v['logits'],v['lengths'],v['kept'],strict=True):
                need(len(z)==3 and all(map(math.isfinite,z)) and len(keep)==len(r['passages'])
                     and all(0<x<=y for x,y in zip(keep,sizes,strict=True)), 'Incomplete reading')
                by[r['id']][stage]=z
                if stage=='untuned':
                    cut+=int(keep!=sizes)
            secs[stage].append(v['seconds'])
    need(len(list(d.glob('*/*.json')))==len(hashes) and all(len(z)==2 for z in by.values()),
         'Unexpected files or missing predictions')
    sig=stamp(d/'end.json',dict(plan=plan,n=len(rows),journal=key(hashes),truncated=cut,
            seconds={k:math.fsum(t) for k,t in secs.items()}),create)
    return by,sig


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('name')
    parser.add_argument('action',choices=('run','verify'))
    a=parser.parse_args()
    print(produce(a.name) if a.action=='run' else collect(a.name)[1])
