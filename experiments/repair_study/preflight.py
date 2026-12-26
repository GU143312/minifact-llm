"""Admission checks for the optional 9B comparison. Operates only on development inputs."""
from argparse import ArgumentParser
from importlib.metadata import version
import time
from direct_study.reader import source,spec_for
from grounding_study import layerwise
from grounding_study.worker import local_core
from retrieval_study.judge import running
from record_study import inputs,reader
from . import streaming as core,weights
from .shared import RUN,PRIOR,key,need,read,sha,code,stamp,locked

AREA=RUN/'checks'
FILES=('preflight.py','streaming.py','weights.py','record_study/reader.py','./runtime_sdpa_math.py',
       'direct_study/reader.py','direct_study/readings.py','direct_study/models.json')
BATCH=16
PILOT='fit'


def common():
    loc=source(dict(family=core.SMALL,checkpoint=spec_for(core.SMALL)))
    hashes={}
    for name in ('tokenizer.json','vocab.json','chat_template.jinja','tokenizer_config.json','merges.txt'):
        hashes[name]=sha(loc/name)
        need(hashes[name]==sha(weights.DIR/name),'Tokenization differs')
    model,ref=locked(RUN/'weights.json')
    spec=weights.specification()
    need(model['source']==spec['repo_id'] and model['revision']==spec['revision'] and
         all((weights.DIR/f['name']).stat().st_size==f['size'] for f in spec['files']),'Changed checkpoint')
    return dict(code=code(*FILES),files=hashes,modules=layerwise.dependencies(),weights=ref,
                size=BATCH,keep=core.KEEP,projection=core.VOCAB)


def env():
    return {k:version(k) for k in ['torch','transformers','safetensors','tokenizers','numpy']}


def setup():
    rows,d,plan,_=reader.design(PILOT,False)
    anchors=rows[:BATCH]
    expected=[]
    for i in range(0,BATCH,reader.BLOCK):
        entry=read(d/'journal'/('%06d.json'%i))
        for sample,record in zip(rows[i:i+reader.BLOCK],entry['results'],strict=True):
            need(record['id']==sample['id'],'Development input changed')
            expected.append(record)
    target=[r[m] for r in expected[:BATCH] for m in reader.MODES]
    ask=[reader.messages(r,m) for r in anchors for m in reader.MODES]
    return ask,target,dict(**common(),pilot=plan,requests=key(ask),reference=key(target))


def run(family):
    ask,target,plan=setup()
    if family==core.LARGE:
        plan['tested']=certificate(core.SMALL)[1]
        need(weights.snapshot()==plan['weights'],'Weight manifest drift')
    with running(),local_core(),core.session(family) as engine:
        print('Loaded',family,flush=True)
        args=dict(gpu=engine.torch.cuda.get_device_name(0),versions=env(),metadata=engine.meta)
        out,t=engine.messages(ask)
        print(family,len(out),'inputs',t,flush=True)
        for i,(r,s) in enumerate(zip(out,target,strict=True)):
            need((r['prompt'],r['n'])==(s['prompt'],s['n']),'Tokenizer mismatch')
            if family==core.SMALL:
                need(r==s,'4B differed at '+str(i)+' '+str([k for k in r if r[k]!=s[k]]))
        pos=[0,3,4,max(range(len(out)),key=lambda i:out[i]['n'])]
        elapsed=0.
        for i in pos:
            test,t1=engine.messages([ask[i]])
            need(test==[out[i]],'Singleton differs')
            elapsed+=t1['seconds']
        second,t2=engine.messages(ask[::-1])
        need(second[::-1]==out,'Context state leak')
        print('retest',family,t2,flush=True)
    payload=dict(**plan,**args,family=family,readings=key(out),n=len(out),checked=pos,
                 tokens=sum(r['n'] for r in out),grouped=t,reverse=t2,serial_seconds=elapsed)
    return stamp(AREA/(family+'.json'),payload,True)


def certificate(family):
    ask,target,plan=setup()
    proof,sig=locked(AREA/(family+'.json'))
    need(all(proof[k]==v for k,v in plan.items()) and proof['family']==family and
         proof['n']==len(ask) and len(proof['checked'])==4 and proof['serial_seconds']>0,
         'Pilot not receipt-checked')
    if family==core.SMALL:
        need(proof['readings']==plan['reference'],'Stored oracle mismatch')
    else:
        need(proof['tested']==certificate(core.SMALL)[1],'Missing 4B admission')
    return proof,sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('family',choices=(core.SMALL,core.LARGE))
    p.add_argument('mode',choices=('large','verify'))
    p.add_argument('target',choices=('run',))
    a=p.parse_args()
    print(run(a.family) if a.mode=='large' else certificate(a.family)[1])
