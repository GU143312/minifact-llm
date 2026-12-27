"""Content representations for a two-passage reader. No target lookup or inferred provenance."""
from argparse import ArgumentParser
import io
import math
import re
import unicodedata
import numpy as np
from .core import (RUN, code, keyed, key, locked, need, read, save, sha, stamp, write)
from . import pairs, reader
from .inputs import OUTPUT, SPLITS, panel
from .conditions import marks, attributes, DENY, REPORT, RULING
from .lexicon import grams, canonical
from direct_study.readings import decode_vector

DIM=2560
TAGS=('TRUE','FALSE','UNKNOWN')
PROGRAM=['signals.py','inputs.py','conditions.py','lexicon.py','reader.py','pairs.py',
         'direct_study/readings.py']
TYPES=('lp','hidden','infer','text')
MEASURES=('year','month','day','unit','basis')
TRACK=('terms','literal','equal','different','converted','mixed','multi_year',
       'speech','voice','neg','ruling','record')
FLIP=re.compile(r'禁止|没有|否认|停止|不会|不可|不得|未曾|并非|无效|不能|从未|不再|不是|不可能|不宜|并未|拒绝|取消|不存在|并无|未能')
DIRECTION=(r'下降|减少|降低|下跌|减至|回落|下降了|收缩',r'上升|上涨|增长|增至|提高|增加|升至|扩大')
COUNT=re.compile(r'[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?')
MODALS=(r'预计|计划|可能|有望|拟|将于|即将|准备',r'已于|已|成功|完成|正式|宣布',r'所有|唯一|全部|每个|全都|任何|首次')


def cues(text):
    t=unicodedata.normalize('NFKC',text)
    return [int(bool(f.search(t))) for f in (FLIP,DENY,REPORT,RULING)]+[
             int(bool(re.search(f,t))) for f in (*DIRECTION,*MODALS)]


def values(text):
    return {m.group().replace(',','') for m in COUNT.finditer(unicodedata.normalize('NFKC',text))}


def missing_pattern(words,body):
    longest=missing=run=present=n=total=0
    for token in words.split():
        run=present=0
        for i in range(len(token)-1):
            if token[i:i+2] in body:
                run=0
                present+=1
            else:
                run+=1
                if run==1:
                    n+=1
                present=0
            total+=1
            missing=max(run,missing)
            longest=max(present,longest)
    return [missing/max(1,total),longest/max(1,total),min(6,n)]


def coverage(x,y):
    return len(x & y)/max(1,len(x))


def comparison(q,r):
    x=attributes(q,r)
    a=cues(q)
    b=cues(r)
    c,d=canonical(q),canonical(r)
    val,raw=values(q),values(r)
    unit_a={(k,v) for k,v,_ in marks(q)[-1]}
    unit_b={(k,v) for k,v,_ in marks(r)[-1]}
    fields=[x[z] for z in TRACK]
    scope=[x[k+s] for k in MEASURES for s in ('','_other','_missing','_asked')]
    word=[coverage(grams(q,(k,)),grams(r,(k,))) for k in (1,3,4,6)]
    shorthand=[coverage(val,raw),int(bool(val-raw)),int(bool(val and val<=raw)),
               int(bool(unit_a-unit_b)),int(bool(unit_a and unit_a<=unit_b)),len(val),
               int(bool(c and c in d)),int(bool(re.sub(r'[\d ]','',c)) and
                   re.sub(r'[\d ]','',c) in re.sub(r'[\d ]','',d))]
    return fields+scope+word+shorthand+missing_pattern(c,grams(r,(2,)))+b+[
           int(aa!=bb) for aa,bb in zip(a,b,strict=True)]+[
           int(bool(a[4]*b[5]+a[5]*b[4]))]


def scores(lp):
    s,r,u=[lp[t] for t in TAGS]
    return [s,r,u,s-r,s-u,r-u,abs(s-r),max(s,r)-u]


def single(q,p,models):
    i=pairs.id_for(q,p)
    bge=models['bge'][i]['logits'][0]
    s,u,r=models['xnli'][i]['logits']
    return [bge,s,r,u,s-r,s-u,r-u]


def featurize(p,v,models):
    q=p['text']
    parts=p['passages']
    a,b=[v[m] for m in reader.MODES]
    lp=scores(a['lp'])+scores(b['lp'])
    pair=lp[:8],lp[8:]
    lp.extend([x-y for x,y in zip(*pair,strict=True)])
    hidden=np.concatenate([decode_vector(t['hidden_f32'],DIM) for t in (a,b)])
    # Never use one candidate outside of the two selected passages.
    need(len(parts) in (0,1,2),'Expected at most two passages')
    if parts:
        sides=[single(q,t,models) for t in parts]
        if len(parts)==1:
            sides.append(sides[0])
    else:
        sides=[[-20.,0.,0.,5.,0.,-5.,-5.]]*2
    infer=sides[0]+sides[1]+list(np.max(sides,axis=0))+list(np.min(sides,axis=0))
    f=[comparison(q,t) for t in parts or ['']]
    text=comparison(q,'\n'.join(parts))+list(np.max(f,axis=0))+list(np.min(f,axis=0))
    n=[attributes(q,t) for t in parts or ['']]
    context=max(x['terms'] for x in n)
    union=max(x['literal'] for x in n)
    best=max(t[0] for t in sides)
    available=bool(parts) and not ((best < -2 and context<.32) or (context<.075 and union<.1))
    return (lp,hidden,infer,text),dict(id=p['id'],available=available,
            direct='SRU'[int(np.argmax(lp[:3]))],match='SRU'[int(np.argmax(lp[8:11]))],
            support=max(x[1]-x[2] for x in sides),top=best)


def associated(name):
    if name in SPLITS:
        return pairs.build(name)
    rows,sig=panel(name)
    return [(p['text'],t) for p in rows for t in p['passages']],sig


def aux(name,kind,create):
    need(name not in SPLITS,'Use automatic search pair job')
    samples,sig=associated(name)
    return (pairs.compute(name,kind,samples,sig) if create
            else pairs.replay(name,kind,samples,sig)[1])


def features(name,create):
    docs,up=panel(name)
    q4,sig=reader.collect(name)
    need(keyed(docs).keys()==q4.keys(),'Missing reader')
    ids=dict(inputs=up,reader=sig)
    models={}
    samples,bound=associated(name)
    if samples:
        for k in ('bge','xnli'):
            models[k],ids[k]=pairs.replay(name,k,samples,bound)
    d=OUTPUT/name/'vectors'
    cols={g:[] for g in TYPES}
    rows=[]
    for p in docs:
        vectors,meta=featurize(p,q4[p['id']],models)
        rows.append(meta)
        for g,z in zip(TYPES,vectors,strict=True):
            cols[g].append(z)
    parents={}
    for g in TYPES:
        x=np.ascontiguousarray(cols[g],dtype='<f4')
        need(x.ndim==2 and np.isfinite(x).all(),'Nonfinite or missing signal')
        blob=io.BytesIO()
        np.save(blob,x,allow_pickle=False)
        parents[g]=write(d/(g+'.npy'),blob.getvalue(),create)
    info=save(d/'read.json',rows,create)
    return stamp(d/'end.json',dict(code=code(*PROGRAM),inputs=ids,metadata=info,
                 matrices=parents,n=len(rows)),create)


def load(name):
    d=OUTPUT/name/'vectors'
    spec,sig=locked(d/'end.json')
    need(spec['inputs']['inputs']==panel(name)[1] and sha(d/'read.json')==spec['metadata'],
         'Altered packet or signal')
    rows=read(d/'read.json')
    data={}
    need(len(keyed(rows))==spec['n'],'Changed observation ids')
    for g in TYPES:
        path=d/(g+'.npy')
        need(sha(path)==spec['matrices'][g],'Altered vector')
        data[g]=np.load(path,allow_pickle=False)
        need(len(data[g])==len(rows),'Dimensions')
    return data,rows,sig


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('name')
    cli.add_argument('task',choices=('create','verify','bge','xnli','check_bge','check_xnli'))
    a=cli.parse_args()
    if a.task in ('create','verify'):
        print(features(a.name,a.task=='create'))
    else:
        print(aux(a.name,a.task.split('_')[-1],not a.task.startswith('check')))
