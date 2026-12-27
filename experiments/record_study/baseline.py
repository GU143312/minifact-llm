"""Legacy D generation on the very same raw packets, with serial parity checks."""
from argparse import ArgumentParser
from contextlib import contextmanager
from importlib.metadata import version
import math
from .core import RUN, code, key, keyed, locked, need, now, read, save, sha, stamp
from .inputs import OUTPUT, panel
from .reader import ANCHORS
from direct_study.common import QUESTION
from direct_study.predict import current_head
from grounding_study.transport import run_d, FILES
from grounding_study.worker import local_core
from retrieval_study.judge import running

LABEL = {'SUPPORTED':'S','REFUTED':'R','NOT_ENOUGH_INFO':'U',None:'I'}
PROGRAMS = ['baseline.py','inputs.py','reader.py','direct_study/common.py',
            'grounding_study/worker.py','retrieval_study/judge.py',
            *(k if '/' in k else './'+k for k in FILES)]


def row(r):
    return dict(id=r['id'],text=r['text'],context={},
                evidence=[dict(question=QUESTION,answer=text) for text in r['passages']])


@contextmanager
def session(h):
    from accuracy_study.design import request
    from next_eval.backend import EvaluationBackend
    from model_format_runtime import CACHE
    from relation_study import snapshot_hashes
    from runtime_sdpa_math import load
    cfg=h['config']
    need(all(version(k)==v for k,v in h['versions']['baseline'].items()),'Version drift')
    need(snapshot_hashes(CACHE,cfg)==h['baseline_hashes'],'Baseline weights changed')
    with load(cfg,RUN/'offload') as (engine,ex,torch):
        yield EvaluationBackend(engine),request,torch,key(ex)


def layout(name,create):
    inputs,sig=panel(name)
    dest=OUTPUT/name/'baseline'
    h=current_head()
    specs=dict(code=code(*PROGRAMS),upstream=sig,controls=key(ANCHORS),spacing=160,
               prompt='D',question=QUESTION,model=h['baseline_hashes'],config=h['config'],
               versions=h['versions']['baseline'])
    plan=stamp(dest/'plan.json',specs,create)
    series=ANCHORS+inputs+ANCHORS
    longest=max(range(len(series)),key=lambda i:len(series[i]['text'])+sum(map(len,series[i]['passages'])))
    checks={0,1,2,longest,len(series)-3,len(series)-2,len(series)-1,*range(80,len(series),160)}
    return h,dest,plan,[row(r) for r in series],checks


def run(name):
    h,d,plan,series,checks=layout(name,True)
    with running(),local_core(),session(h) as live:
        session_id=stamp(d/'session.json',dict(plan=plan,device=live[-1]),True)
        for i,r in enumerate(series):
            p=d/'journal'/('%06d.json'%i)
            if p.exists():
                if i<3:
                    need(run_d(live,r,False)[1]==read(p)['trace'],'Resume mismatch')
                continue
            need(not (d/'end.json').exists(),'Missing sealed entry')
            entry,trace,secs,copies=run_d(live,r,True)
            check=None
            if i in checks:
                ref,other,check,_=run_d(live,r,False)
                need(ref==entry and trace==other,'Fast baseline differs from serial')
            save(p,dict(session=session_id,ix=i,inputs=key(r),utc=now(),entry=entry,trace=trace,
                        seconds=secs,transfers=copies,serial=check),True)
            if i%100==0 or i==len(series)-1:
                print(now(),name,i+1,'/',len(series),round(secs,2),flush=True)
    return collect(name,True)[1]


def collect(name,create=False):
    h,d,plan,series,checks=layout(name,False)
    config,session_id=locked(d/'session.json')
    need(plan==config['plan'] and len(config['device'])==64,'Baseline session')
    seq,hashes,tot,extra=[],[],[],[]
    prev=read(d/'session.json')['utc']
    for i,r in enumerate(series):
        p=d/'journal'/('%06d.json'%i)
        v=read(p)
        need(v['utc']>=prev and v['session']==session_id and v['ix']==i and v['inputs']==key(r)
             and v['entry']['id']==r['id'] and v['entry']['verdict'] in LABEL
             and v['seconds']>0 and v['transfers']>0 and len(v['trace'])==64
             and (v['serial'] is not None)==(i in checks),'Unconfirmed generation')
        prev=v['utc']
        seq.append((r['id'],LABEL[v['entry']['verdict']],v['trace']))
        hashes.append(sha(p))
        tot.append(v['seconds'])
        extra.append(v['serial'] or 0.)
    need(seq[:3]==seq[-3:] and len(list((d/'journal').glob('*.json')))==len(series),
         'Unstable sentinel or extra entries')
    sig=stamp(d/'end.json',dict(plan=plan,session=session_id,n=len(seq)-6,checks=len(checks),
              journal=key(hashes),seconds=math.fsum(tot),checking=math.fsum(extra)),create)
    out={i:v for i,v,_ in seq[3:-3]}
    need(len(out)==len(seq)-6,'Duplicate baseline')
    return out,sig


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('name')
    cli.add_argument('action',choices=('run','verify'))
    a=cli.parse_args()
    print(run(a.name) if a.action=='run' else collect(a.name)[1])
