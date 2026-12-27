"""Optional scale control on the exact same question, evidence and vocabulary as the 4B."""
from argparse import ArgumentParser
import math
from record_study import inputs,reader
from direct_study.readings import validate_features
from grounding_study.worker import local_core
from retrieval_study.judge import running
from . import preflight,streaming,merge,paged
from .routing import workspace
from .shared import RUN,OUT,TRAIN,GROUPS,need,read,sha,key,keyed,stamp,save,locked,code,now

PANELS=(tuple('both_'+n for n in TRAIN+GROUPS)+
        tuple('probe_'+t+n for t in ('only_','expanded_') for n in GROUPS)+('probe_numeric',))
DIAGNOSTICS=('probe_withdraw','probe_swap')
AREA=RUN/'large'
DESIGN=OUT/'CAPACITY.md'
FILES=('large.py','paged.py','merge.py','routing.py','record_study/inputs.py',
       'grounding_study/worker.py','retrieval_study/judge.py')
CONTROL=reader.ANCHORS


def permitted(cost):
    need(math.isfinite(cost) and cost>0,'No usable runtime')
    return reader.MODES if cost<=1.25 else ('match',) if cost<=2.5 else ()


def order():
    v,pilot=preflight.certificate(streaming.LARGE)
    cost=max(v[k]['seconds'] for k in ('grouped','reverse'))/v['n']
    return permitted(cost),v,pilot


def blocks(rows,modes):
    start=n=0
    current=[]
    for r in rows:
        cost=(len(r['text'])+sum(map(len,r['passages']))+220)*len(modes)
        if current and (n+cost>39500 or len(current)>=preflight.BATCH):
            yield start,current
            start+=len(current)
            current=[]
            n=0
        current.append(r)
        n+=cost
    if current:
        yield start,current


def design(name,make):
    need(name in PANELS+DIAGNOSTICS,'Unknown 9B stage')
    modes,e,ref=order()
    need(modes,'Insufficient capacity for using this panel')
    with workspace():
        docs,sig=inputs.panel(name)
    need(not set(keyed(docs))&set(keyed(CONTROL)),'Duplicates')
    series=CONTROL+docs+CONTROL
    longest=max(range(len(series)),key=lambda i:len(series[i]['text'])+sum(map(len,series[i]['passages'])))
    checks=sorted({0,1,2,longest,len(series)-1,*range(80,len(series),240)})
    folder=AREA/name
    data=dict(code=code(*FILES),pilot=ref,transport=paged.verify(),n=len(docs),packets=sig,modes=list(modes),
              rules=sha(DESIGN),prompts=merge.PROMPTS,controls=key(CONTROL),checks=checks)
    plan=stamp(folder/'plan.json',data,make)
    return folder,series,plan,checks,modes,e


def group(engine,items,modes,start,checks):
    with merge.questions():
        msgs=[reader.messages(r,m) for r in items for m in modes]
    results,d=engine.messages(msgs)
    checked=[]
    elapsed=[]
    for ix,single in enumerate(msgs):
        if (start+ix//len(modes)) in checks:
            exact,t=engine.messages([single])
            need(exact==results[ix:ix+1],'9B drift in singleton')
            checked.append(ix)
            elapsed.append(t['seconds'])
    observations=[{'id':r['id'],**{m:results[len(modes)*i+j] for j,m in enumerate(modes)}}
                  for i,r in enumerate(items)]
    return dict(observations=observations,checks=checked,checking=math.fsum(elapsed),**d)


def run(name):
    d,series,plan,checks,modes,config=design(name,True)
    with running(),local_core(),paged.session() as engine:
        need(preflight.env()==config['versions'] and engine.meta==config['metadata']
             and engine.torch.cuda.get_device_name(0)==config['gpu'],'Changed installation')
        for i,batch in blocks(series,modes):
            p=d/'journal'/('%06d.json'%i)
            if p.exists():
                if i==0:
                    retest=group(engine,batch,modes,i,set())['observations']
                    need(retest==read(p)['observations'],'9B restart drift')
                continue
            need(not (d/'end.json').exists(),'Panel already sealed')
            obs=group(engine,batch,modes,i,checks)
            save(p,dict(ref=plan,index=i,group=key(batch),utc=now(),**obs),True)
            print(name,i+len(batch),'/',len(series),round(obs['seconds'],2),'sec',
                obs['peak']//2**20,'MiB',flush=True)
    return collect(name,True)[1]


def collect(name,make=False):
    d,series,plan,checks,modes,config=design(name,False)
    items=[]
    hashes=[]
    prev=read(d/'plan.json')['utc']
    stats=[]
    for i,batch in blocks(series,modes):
        p=d/'journal'/('%06d.json'%i)
        row=read(p)
        hashes.append(sha(p))
        need(row['ref']==plan and row['index']==i and row['group']==key(batch) and
             row['utc']>=prev and row['checks']==[j for j in range(len(modes)*len(batch))
             if i+j//len(modes) in checks] and bool(row['checks'])==(row['checking']>0),'Corrupt 9B group')
        prev=row['utc']
        for item,r in zip(batch,row['observations'],strict=True):
            need(item['id']==r['id'] and set(r)=={'id',*modes},'9B sample mismatch')
            for m in modes:
                v=r[m]
                need(0<v['n']<8192 and len(v['prompt'])==64,'Token drift')
                validate_features(dict(**v,seconds=row['seconds'],peak_bytes=row['peak']),config['metadata'])
            items.append(r)
        stats.append((row['seconds'],row['checking'],row['peak']))
    need(items[:3]==items[-3:] and len(items)==len(series) and
         len(list((d/'journal').glob('*.json')))==len(hashes),'Inconsistent 9B controls')
    times,checked,peaks=zip(*stats)
    ref=stamp(d/'end.json',dict(plan=plan,n=len(items)-6,files=key(hashes),seconds=math.fsum(times),
              checks=len(checks),checking=math.fsum(checked),peak=max(peaks)),make)
    return keyed(items[3:-3]),ref


def match(prompts,observed,modes):
    need(observed.keys()==prompts.keys(),'Unequal samples')
    for i,r in observed.items():
        need(set(r)=={'id',*modes},'Missing 9B mode')
        for m in modes:
            need(all(r[m][k]==prompts[i][m][k] for k in ('n','prompt')),'Mismatched prompt tokens')


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name',choices=PANELS+DIAGNOSTICS)
    p.add_argument('operation',choices=('large','verify'))
    p.add_argument('action',choices=('measure',))
    a=p.parse_args()
    print(run(a.name) if a.operation=='large' else collect(a.name)[1])
