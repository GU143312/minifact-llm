"""Run the pinned D and C measurements only on prepared model inputs, with resumable records."""
from argparse import ArgumentParser
from itertools import islice
import math
import time
from pathlib import Path

import numpy as np

from direct_study.boundary import bind,stamp
from direct_study.common import F,T,U,ROOT,object_sha,put,read,require,sha
from direct_study.predict import BUNDLE,current_head,normalize,combine,single
from direct_study.readings import controls,decode_vector
from evidence_study.base import RUN
from next_eval.common import now

SIGNALS = ('baseline','NLI','newer')
FILES = ['evidence_study/base.py','evidence_study/measure.py','direct_study/predict.py',
         'accuracy_study/design.py','runtime_sdpa_math.py','grounded_validation/nli.py']
ALLOWED = ('development','news','series_dev','series','checks_dev','checks','contrast_dev','contrast')


def location(stage):
    require(stage in ALLOWED,'Unknown experiment stage')
    return RUN/stage


def register(stage,rows,spec,create=False):
    folder = location(stage)
    require(rows==normalize(rows) and not {r['id'] for r in rows}&{r['id'] for r in controls()},
            'Expected canonical, unique and anonymized packets')
    require(all(set(r)=={'id','text','context','evidence'} for r in rows),'Unexpected input metadata')
    if create:
        put(folder/'inputs.json',rows)
    require(read(folder/'inputs.json')==rows,'Changed input')
    conf = dict(stage=stage,n=len(rows),model=sha(BUNDLE),sources=bind(FILES),
                inputs=object_sha(rows),controls=object_sha(controls()),spec=spec)
    return stamp(folder/'input.lock.json',conf,create)


def open_rows(stage):
    folder = location(stage)
    meta = read(folder/'input.lock.json')
    rows = read(folder/'inputs.json')
    return rows,register(stage,rows,meta['spec'])


def dev(create=False):
    from evidence_study.numeric_data import DATA,get_rows,key_for
    for name in ('fit','dev'):
        key_for(name)
    return register('development',get_rows('fit')+get_rows('dev'),
                    dict(cohort=sha(DATA/'manifest.json'),scope='prior_to_selection'),create)


def validate(signal,entry,width):
    if signal=='baseline':
        require(set(entry)=={'id','verdict'} and entry['verdict'] in (T,F,U,None),'Invalid D record')
    elif signal=='NLI':
        require(len(entry['scores'])==7 and all(math.isfinite(v) and 0<=v<=1 for v in entry['scores'])
                and type(entry['deferred']) is int and entry['deferred']>=0,'Invalid NLI record')
    else:
        for k in ('Q4','R4'):
            x = entry[k]
            require(len(x['scores'])==2 and all(math.isfinite(v) and abs(v)<=20 for v in x['scores']),
                    'Invalid 4B margin')
            decode_vector(x['vector'],width)


def stable(signal,rows):
    a,b,c = rows[0],rows[1],rows[-1]
    require(all(a[k]==c[k] for k in a if k!='id'),'Non-reproducible control')
    if signal=='baseline':
        return [a['verdict'],b['verdict']]
    if signal=='NLI':
        return [x['scores'] for x in (a,b)]
    return [{k:v[k]['scores'] for k in ('Q4','R4')} for v in (a,b)]


def stream(signal,rows,head,path):
    it = iter(single(signal,rows,head,path))
    try:
        for row in rows:
            start = time.perf_counter()
            x = next(it)
            require(x['id']==row['id'],'Order drift')
            yield x,time.perf_counter()-start
        require(next(it,None) is None,'Unexpected extra output')
    finally:
        it.close()


def run(stage,signal,create=False):
    docs,sig = open_rows(stage)
    head = current_head()
    root = location(stage)/signal
    health = controls()
    batch = [*health[:2],*docs,health[-1]]
    folder = root/'journal'
    width = len(head['model']['normalization']['Q4']['mean'])
    files = [folder/f'{i:06d}.json' for i in range(len(batch))]
    missing = [i for i,f in enumerate(files) if not f.exists()]
    if missing:
        require(create and not (root/'lock.json').exists(),'A sealed measurement has gone missing')
        folder.mkdir(exist_ok=True,parents=True)
        # Also measure two sentinels when recovering a partially written run.
        replay = [i for i in (0,1) if files[i].exists()]
        indices = replay+missing
        for i,(entry,dt) in zip(indices,stream(signal,[batch[j] for j in indices],head,root),strict=True):
            validate(signal,entry,width)
            if i in replay:
                require(read(files[i])['value']==entry,'Recovery changed control readings')
                continue
            put(files[i],dict(stage=sig,signal=signal,input=object_sha(batch[i]),value=entry,
                              seconds=dt,utc=now()))
            if i==1 or (i-1)%100==0 or i==len(batch)-1:
                print(now(),stage,signal,i+1,'/',len(batch),flush=True)
    require(set(folder.glob('*.json'))==set(files),'Journal contains unregistered entries')
    values,hashes,times = [],[],[]
    for f,r in zip(files,batch):
        rec = read(f)
        require(rec['stage']==sig and rec['signal']==signal and rec['input']==object_sha(r)
                and rec['value']['id']==r['id'] and 0<rec['seconds']<86400,'Broken record binding')
        validate(signal,rec['value'],width)
        values.append(rec['value'])
        hashes.append(sha(f))
        times.append(rec['seconds'])
    record = dict(stage=sig,signal=signal,control_results=stable(signal,values),n=len(docs),
                  records=object_sha(hashes),seconds=math.fsum(times[2:-1]))
    lock = stamp(root/'lock.json',record,create)
    return values[2:-1],lock


def matrix(outputs,head):
    width = len(head['model']['normalization']['Q4']['mean'])
    v = outputs['newer']
    nli = outputs['NLI']
    dense = [a['Q4']['scores']+a['R4']['scores']+b['scores'] for a,b in zip(v,nli,strict=True)]
    return dict(scores=np.asarray(dense,dtype='float64'),**{
        k:np.stack([decode_vector(x[k]['vector'],width) for x in v]).astype('float64') for k in ('Q4','R4')})


def reconstruct(stage,create=False):
    rows,init = open_rows(stage)
    data,seals = {},{}
    for k in SIGNALS:
        data[k],seals[k] = run(stage,k,False)
    head = current_head()
    base = combine(rows,data,head)
    values = matrix(data,head)
    from direct_study.learner import predict
    require(predict(values,head['model']).tolist()==[v['score'] for v in base],'Head replay mismatch')
    root = location(stage)
    if create:
        put(root/'DC.json',base)
    require(read(root/'DC.json')==base,'D/C changed')
    lock = stamp(root/'DC.lock.json',dict(stage=init,seals=seals,cases=object_sha(base)),create)
    return rows,values,base,lock


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('stage',choices=ALLOWED)
    cli.add_argument('action',choices=['prepare',*SIGNALS,'seal','replay'])
    args = cli.parse_args()
    if args.action=='prepare':
        require(args.stage=='development','A signed evaluation plan is required for each study')
        print('Ready',dev(True))
    elif args.action in SIGNALS:
        for execution in (True,False):
            _,digest = run(args.stage,args.action,execution)
            print('Measured' if execution else 'Replayed',digest,flush=True)
    else:
        print('D/C',reconstruct(args.stage,args.action=='seal')[-1])
