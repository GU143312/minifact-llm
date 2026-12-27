"""Verify the visible material, including literal containment, before combining readings.

The 9B component is stored separately so an optional run cannot change the 4B
artifact. Nothing in this module reads annotation or target files.
"""
from argparse import ArgumentParser
import io
import numpy as np
from record_study import reader,signals
from . import links,views,merge,continuation,large,salience
from .shared import (TRAIN,GROUPS,RUN,need,code,locked,keyed,sha,read,
                     write,save,stamp)
from .views import NUMBER

AREA=RUN/'features'
VARIANTS=('J','a','c')
FIELDS=('lp','hidden','infer','text')
FILES=('features.py','salience.py','views.py','links.py','merge.py','continuation.py',
       'record_study/reader.py','record_study/signals.py','record_study/inputs.py',
       'record_study/conditions.py','direct_study/readings.py')


def prefix(name,side):
    need(name in TRAIN+GROUPS+(NUMBER,) and side in VARIANTS and
         (name in GROUPS or side=='J'),'Unsupported reading')
    return views.route(name,side)[0]


def bank(name,side,big):
    return AREA/prefix(name,side)/('q9' if big else 'q4')


def check_panels(A,C,J):
    need(A.keys()==C.keys()==J.keys() and all(A[i]['text']==C[i]['text']==J[i]['text'] and
         merge.merge(A[i]['passages']+C[i]['passages'])==J[i]['passages'] for i in J),
         'Mismatched claim or evidence')


def store(d,features,records,parent,files,make):
    keyed(records)
    saved={}
    for k,v in features.items():
        mat=np.ascontiguousarray(v,dtype='<f4')
        need(mat.ndim==2 and len(mat)==len(records) and np.isfinite(mat).all(),'Corrupt features')
        buf=io.BytesIO()
        np.save(buf,mat,allow_pickle=False)
        path=d/(k+'.npy')
        saved[k]=dict(sha=write(path,buf.getvalue(),make),dims=list(mat.shape))
    out=save(d/'aligned.json',records,make)
    return stamp(d/'plan.json',dict(code=code(*files),upstream=parent,files=saved,
                 n=len(records),rows=out,reader=sha(merge.DESIGN)),make)


def assemble(name,side,make):
    panel=prefix(name,side)
    J,up=views.select(name,side)
    readings,m=merge.measure(panel)
    tail,t=continuation.collect(panel)
    need(set(v['id'] for v in J.values())==set(readings)==set(tail),'Coverage differs')
    panels={}
    values={}
    tags={}
    refs=dict(material=up,reading=m,tokens=t)
    cache={}
    for tag in ('A','C'):
        source=tag if side=='J' else side.upper()
        if name==NUMBER:
            source='A'
        if source not in cache:
            cache[source]=views.matrix(name,source)
        docs,vectors,meta,sig=cache[source]
        need(list(J)==list(docs) and tuple(vectors)==FIELDS,'Wrong ordering')
        panels[tag]=docs
        tags[tag]=meta
        refs[tag]=sig
        values.update({tag+'_'+k:vectors[k] for k in FIELDS})
    check_panels(panels['A'],panels['C'],J)
    meta=[]
    for k in ('J_hidden','J_lp','links','tail'):
        values[k]=[]
    for j,(uid,p) in enumerate(J.items()):
        state,scores,new=salience.joint(p,readings[p['id']],signals.DIM,reader.MODES)
        qa,averages=salience.token_features(p,tail[p['id']])
        values['J_hidden'].append(state)
        values['J_lp'].append(scores)
        values['links'].append(links.evidence(p['text'],p['passages']))
        values['tail'].append(qa)
        info={}
        for s in ('A','C'):
            row=tags[s][j]
            need(row['id']==panels[s][uid]['id'],'Misaligned read')
            info[s]={k:row[k] for k in ('available','direct','match')}
        meta.append(dict(id=uid,packet=p['id'],A=info['A'],C=info['C'],J=new,
                         available=info['A']['available'] or info['C']['available'],qa=averages))
    return store(bank(name,side,False),values,meta,refs,FILES,make)


def scale(name,side,make):
    panel=prefix(name,side)
    J,up=views.select(name,side)
    readings,m=merge.measure(panel)
    larger,raw=large.collect(panel)
    modes=large.order()[0]
    large.match(readings,larger,modes)
    values=dict(N_hidden=[],N_lp=[])
    meta=[]
    for uid,p in J.items():
        state,scores,big=salience.joint(p,larger[p['id']],4096,modes)
        values['N_hidden'].append(state)
        values['N_lp'].append(scores)
        meta.append(dict(id=uid,packet=p['id'],N=big))
    return store(bank(name,side,True),values,meta,dict(material=up,same=m,scale=raw),
                 (*FILES,'large.py','preflight.py','streaming.py'),make)


def fetch(d,cols=None):
    info,sig=locked(d/'plan.json')
    need(info['reader']==sha(merge.DESIGN) and info['rows']==sha(d/'aligned.json'),'Sources differ')
    rows=read(d/'aligned.json')
    need(info['n']==len(keyed(rows)),'Reading number changed')
    data={}
    for g,ref in info['files'].items():
        if cols is not None and g not in cols:
            continue
        p=d/(g+'.npy')
        need(sha(p)==ref['sha'],'Signal mismatch')
        v=np.load(p,allow_pickle=False)
        need(list(v.shape)==ref['dims'] and len(v)==len(rows) and np.isfinite(v).all(),'Shape mismatch')
        data[g]=v
    return data,rows,sig


def load(name,side='J',big=True,cols=None):
    data,rows,sig=fetch(bank(name,side,False),cols)
    parents=dict(four=sig)
    if big:
        plus,extra,ref=fetch(bank(name,side,True),cols)
        parents['nine']=ref
        for a,b in zip(rows,extra,strict=True):
            need(a['id']==b['id'] and a['packet']==b['packet'],'Mixed large-model order')
            a['N']=b['N']
        data.update(plus)
    need(cols is None or set(data)==set(cols),'Missing feature source')
    return data,rows,parents


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name',choices=TRAIN+GROUPS+(NUMBER,))
    p.add_argument('side',choices=VARIANTS)
    p.add_argument('signal',choices=('four','nine'))
    p.add_argument('action',choices=('create','verify'))
    a=p.parse_args()
    task=scale if a.signal=='nine' else assemble
    print(task(a.name,a.side,a.action=='create'))
