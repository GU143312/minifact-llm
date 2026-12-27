"""Only the parameter transfer flags vary. No batching or new prediction rule.

Direct generation keeps its own native model.generate call. For the 4B reader,
only the inside of the previously verified layer-wise call uses these flags.
Control reruns are made outside the context, without the optimization.
"""
import argparse
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
import sys
import time
from . import layerwise as lw
from .core import RUN,OUT,read,sha,object_sha,stamp,bind,require,documents,location,put
from direct_study.predict import current_head
from direct_study.readings import controls
from next_eval.common import now
from retrieval_study.judge import running

HERE=RUN/'transfer_checks'
D='baseline'
Q='newer'
ELIGIBLE={D:lw.TARGETS[1:],Q:lw.TARGETS}
FILES=['grounding_study/transport.py','grounding_study/layerwise.py',
       'runtime_sdpa_math.py','model_format_bf16_runtime.py','accuracy_study/design.py',
       'next_eval/backend.py','phase2_backend.py','accuracy_backend.py','direct_study/predict.py']


def plan(write):
    file=HERE/'plan.json'
    if write and not file.exists():
        require(all(not (RUN/'dc'/name/k/'journal').exists()
                    for k,names in ELIGIBLE.items() for name in names),'Stage already started')
    dep=Path(sys.prefix)/'Lib/site-packages'
    sig={f:sha(dep/f) for f in ['accelerate/hooks.py','accelerate/utils/modeling.py',
        'transformers/generation/utils.py','transformers/models/qwen2/modeling_qwen2.py']}
    return stamp(file,dict(source=bind(FILES),protocol=sha(OUT/'TRANSFER.md'),
        devices=sig,reader=lw.admitted()[0],allowed={k:list(v) for k,v in ELIGIBLE.items()},
        n=48,ratio=.95),write)


@contextmanager
def in_stream(hooks=None):
    """Use the same stream and dtype. Never queue a copy out of device asynchronously."""
    if hooks is None:
        from accelerate import hooks
    fn=hooks.set_module_tensor_to_device
    count=[0]

    def move(module,tensor_name,device,*args,**kw):
        if (isinstance(device,int) or str(device).split(':')[0]=='cuda') and kw.get('value') is not None:
            require(not args and 'non_blocking' not in kw and 'clear_cache' not in kw,
                    'Unexpected placement call')
            kw.update(non_blocking=True,clear_cache=False)
            count[0]+=1
        return fn(module,tensor_name,device,*args,**kw)
    hooks.set_module_tensor_to_device=move
    try:
        yield count
    finally:
        hooks.set_module_tensor_to_device=fn


@contextmanager
def direct_session():
    from accuracy_study.design import request
    from next_eval.backend import EvaluationBackend
    from model_format_runtime import CACHE
    from relation_study import snapshot_hashes
    from runtime_sdpa_math import load
    head=current_head()
    cfg=head['config']
    require(all(version(k)==v for k,v in head['versions'][D].items()),'Version drift')
    require(snapshot_hashes(CACHE,cfg)==head['baseline_hashes'],'Baseline weights changed')
    with load(cfg,HERE/'offload') as (engine,ex,torch):
        yield EvaluationBackend(engine),request,torch,object_sha(ex)


def run_d(live,row,fast):
    from accuracy_backend import decision_from_generation
    backend,request,_,_=live
    system,body=request(row,'D')
    t=time.perf_counter()
    transfers=0
    if fast:
        with in_stream() as count:
            g=backend.generate(system,body,'decision')
        transfers=count[0]
        require(transfers>0,'Expected D parameter moves')
    else:
        g=backend.generate(system,body,'decision')
    require(g['generated_token_ids'] and len(g['generated_token_ids'])==len(g['token_trace']),
            'Incomplete generation trace')
    entry=dict(id=row['id'],verdict=decision_from_generation(g)['verdict'])
    return entry,object_sha(g),time.perf_counter()-t,transfers


def calls_q(live,rows,fast):
    if fast:
        with in_stream() as count:
            v,full,stat=lw.read_group(live,rows)
        require(count[0]>0,'Expected reader parameter moves')
        return v,full,stat,count[0]
    return (*lw.read_group(live,rows),0)


def development(signal):
    samples=lw.pilot_inputs()
    if signal==Q:
        return samples
    out=[]
    for i,name in enumerate(lw.DEV):
        docs=documents(name)
        lookup={r['id']:j+2 for j,r in enumerate(docs)}
        for row,_ in samples[i*12:i*12+12]:
            m=read(RUN/'dc'/name/D/'journal'/f"{lookup[row['id']]:06d}.json")
            require(m['input']==object_sha(row),'Pilot row changed')
            out.append((row,m['value']))
    return out


def qualifies(groups):
    # Exclude the first pair of calls for warmup, for both schedules.
    require(len(groups)>2 and all(g['moves']>0 and g['original']>0 and g['fast']>0
        and len(g['observed'])==64 for g in groups),'Invalid timings')
    return sum(g['fast'] for g in groups[1:])<=.95*sum(g['original'] for g in groups[1:])


def pilot(signal):
    policy=plan(False)
    p=HERE/(signal+'.json')
    require(not p.exists(),'Admission already recorded')
    group=1 if signal==D else lw.N
    samples=development(signal)
    groups=[]
    with (direct_session() if signal==D else lw.session()) as live:
        for j in range(0,len(samples),group):
            rows,expected=zip(*samples[j:j+group],strict=True)
            def sample(fast):
                if signal==D:
                    v,signature,dt,moves=run_d(live,rows[0],fast)
                    return [v],signature,dt,moves
                v,z,stat,moves=calls_q(live,rows,fast)
                return v,object_sha(z),stat['duration'],moves
            order=(False,True) if (j//group)%2==0 else (True,False)
            result={k:sample(k) for k in order}
            ref,obs=result[False],result[True]
            require(ref[:2]==obs[:2] and obs[0]==list(expected),'Changed result in paired pilot')
            groups.append(dict(i=j,entries=object_sha(obs[0]),observed=obs[1],original=ref[2],
                fast=obs[2],moves=obs[3]))
            print(signal,j+group,'/ 48  same',round(ref[2]/group,3),round(obs[2]/group,3),obs[3],flush=True)
        device=live[-1]
    accepted=qualifies(groups)
    print('admitted',accepted,stamp(p,dict(plan=policy,signal=signal,device=device,
        groups=groups,keys=object_sha([r for r,_ in samples]),accepted=accepted),True))


def admitted(signal):
    p=HERE/(signal+'.json')
    cert=read(p)
    n=1 if signal==D else lw.N
    rows,values=zip(*development(signal),strict=True)
    groups=cert['groups']
    require(cert['plan']==plan(False) and cert['signal']==signal and
        cert['accepted']==qualifies(groups) and cert['keys']==object_sha(rows)
        and [g['i'] for g in groups]==list(range(0,48,n)) and
        all(g['entries']==object_sha(values[g['i']:g['i']+n]) for g in groups),'Pilot integrity')
    return cert,sha(p)


def prepare(signal,name,write):
    require(name in ELIGIBLE[signal],'Ineligible stage')
    cert,signature=admitted(signal)
    require(cert['accepted'],'Schedule was not admitted')
    root=HERE/signal/name
    stage=RUN/'dc'/name
    live=stage/signal
    proof=root/'request.json'
    if write and not proof.exists():
        require(not (live/'journal').exists() and not (live/'lock.json').exists()
            and (signal==D or not (lw.HERE/name/'request.json').exists()),'Existing measurement')
    with location(name) as m:
        docs,code=m.open_rows(name)
    require(docs==documents(name),'Changed inputs')
    test=controls()
    rows=[*test[:2],*docs,test[-1]]
    key=stamp(proof,dict(pilot=signature,name=name,signal=signal,stage=code,
                        rows=len(rows),spots=lw.examples(rows)),write)
    return root,live,rows,code,key,cert['device']


def baseline(name):
    root,_,rows,code,key,device=prepare(D,name,True)
    tests=set(lw.examples(rows))
    with direct_session() as live:
        require(device==live[-1],'Different direct runtime')
        for j,row in enumerate(rows):
            path=root/'steps'/f'{j:06d}.json'
            if path.exists() and j not in tests:
                continue
            value,sig,dt,count=run_d(live,row,True)
            if j in tests:
                ref,orig,slow,_=run_d(live,row,False)
                require(ref==value and orig==sig,'Serial D disagrees')
            else:
                slow=0.
            if path.exists():
                g=read(path)
                require(g['trace']==sig and g['value']==value,'Restored D differs')
                continue
            put(path,dict(input=object_sha(row),value=value,seconds=dt,utc=now(),
                trace=sig,moves=count,request=key,reference=slow))
            if j<2 or j%100==1 or j==len(rows)-1:
                print(now(),name,j+1,len(rows),round(dt,4),flush=True)


def valid_d(record,key,r):
    require(record['request']==key and record['input']==object_sha(r)
            and record['value']['id']==r['id'] and record['moves']>0
            and record['seconds']>0 and record['reference']>=0 and len(record['trace'])==64,
            'Unbound direct reading')
    return {k:record[k] for k in ('input','value','seconds','utc')}


def finish_d(name,write):
    root,live,rows,code,key,_=prepare(D,name,False)
    d=root/'steps'
    require(len(list(d.glob('*.json')))==len(rows),'Direct result count')
    values=[]
    records=[]
    timers={}
    moves=0
    with location(name) as m:
        for j,r in enumerate(rows):
            p=d/f'{j:06d}.json'
            item=read(p)
            records.append(sha(p))
            values.append(dict(stage=code,signal=D,execution='queued-single',transfer=records[-1],
                               **valid_d(item,key,r)))
            m.validate(D,item['value'],None)
            if item['reference']:
                timers[j]=item['reference']
            moves+=item['moves']
        require(sorted(timers)==lw.examples(rows),'Wrong serial sample')
        m.stable(D,[v['value'] for v in values])
        review=stamp(root/'reviewed.json',dict(request=key,checked=len(timers),moves=moves,
            rows=len(rows),checks=object_sha(records),reference_seconds=sum(timers.values())),write)
        ok=write and not (live/'lock.json').exists()
        for j,v in enumerate(values):
            p=live/'journal'/f'{j:06d}.json'
            if ok and not p.exists():
                put(p,v)
            else:
                require(read(p)==v,'D record changed')
        _,out=m.run(name,D,ok)
        if ok:
            require(m.run(name,D,False)[1]==out,'Direct replay changed')
    print(name,D,stamp(root/'sealed.json',dict(reviewed=review,measured=out),write))


@contextmanager
def reader(request):
    orig=lw.read_group
    def scheduled(live,rows):
        require(live[-1]==read(HERE/(Q+'.json'))['device'],'Changed runtime')
        with in_stream() as count:
            values,full,stats=orig(live,rows)
        require(count[0]>0,'No transfers on this system')
        return values,full,dict(**stats,transfer_request=request,moves=count[0])
    lw.read_group=scheduled
    try:
        yield
    finally:
        lw.read_group=orig


def finish_q(name,write):
    root,live,rows,_,request,_=prepare(Q,name,False)
    source=lw.HERE/name
    groups=read(source/'reviewed.json')
    moved=0
    for p in sorted((source/'chunks').glob('*.json')):
        item=read(p)
        require(item['transfer_request']==request and item['moves']>0,'Missing 4B transfer record')
        moved+=item['moves']
    review=stamp(root/'reviewed.json',dict(request=request,checked=groups['checked'],
        moves=moved,rows=len(rows),checks=groups['digest'],reference_seconds=groups['reference_seconds']),write)
    lw.publish_local(name,write)
    print(name,Q,stamp(root/'sealed.json',dict(reviewed=review,measured=sha(live/'lock.json'),
              layered=sha(source/'sealed.json')),write))


def execute(signal,name):
    if signal==D:
        baseline(name)
    else:
        _,_,_,_,key,_=prepare(signal,name,True)
        with reader(key):
            lw.execute(name)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('op',choices=('plan','check','pilot','admitted','run','finish','verify'))
    ap.add_argument('signal',nargs='?',choices=(D,Q))
    ap.add_argument('name',nargs='?',choices=lw.TARGETS)
    a=ap.parse_args()
    require(bool(a.signal)==(a.op not in ('plan','check')) and
            bool(a.name)==(a.op in ('run','finish','verify')),'Unexpected parameters')
    if a.op in ('plan','check'):
        print(plan(a.op=='plan'))
    elif a.op=='admitted':
        cert,digest=admitted(a.signal)
        print(a.signal,cert['accepted'],digest)
    elif a.op=='pilot':
        with running():
            pilot(a.signal)
    else:
        if a.op=='run':
            with running():
                execute(a.signal,a.name)
        (finish_d if a.signal==D else finish_q)(a.name,a.op!='verify')
