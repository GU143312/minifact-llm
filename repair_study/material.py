"""Retain original coordinates of the context added around a selected quotation."""
from argparse import ArgumentParser
from collections import defaultdict
from datetime import date
import re
from record_study import inputs,select,passages
from record_study.core import visit
from . import rank,pool
from .routing import workspace
from .shared import RUN,GROUPS,TRAIN,need,keyed,locked,save,sha,read

MAX_BODY=408
HEADER=80
SEPARATE='〔同页前段〕'
CONTINUE='\n〔同页正文〕'
CUE=re.compile(r'(?<!\d)((?:19|20)\d\d)\s*[年./-]\s*(\d{1,2})\s*[月./-]\s*(\d{1,2})(?!\d)')
YEAR=re.compile(r'(?<!\d)(?:19|20)\d\d\s*(?:年|[./-]\d{1,2})')
AREA=RUN/'added'


def quote(article,a,b):
    raw=article[a:b]
    a+=len(raw)-len(raw.lstrip())
    b=a+len(raw.strip())
    need(0<=a<b<=len(article) and raw.strip()==article[a:b],'Untraceable quotation')
    return dict(start=a,end=b,text=raw.strip())


def date_line(article,before):
    # Capture the first date near the beginning of the page. Never infer the event year from it.
    for m in CUE.finditer(article,0,min(before,360)):
        try:
            date(*map(int,m.groups()))
        except ValueError:
            continue
        a=max(0,m.start()-22,article.rfind('\n',0,m.start())+1)
        b=min(before,a+HEADER)
        p=article.find('\n',m.end(),b)
        if p>=0:
            b=p
        if m.end()<=b:
            return quote(article,a,b)
    return None


def widen(src,r):
    i,j=r['start'],r['end']
    need(0<=i<j<=len(src) and src[i:j]==r['text'] and j-i<=300,'Source mismatch')
    room=MAX_BODY-(j-i)
    before=min(i,max(room//2,room-(len(src)-j)))
    a,b=i-before,min(len(src),j+room-before)
    starts=[m.end() for m in passages.BOUNDARY.finditer(src,a,i)]
    ends=[m.end() for m in passages.BOUNDARY.finditer(src,j,b)]
    if a>0 and starts:
        a=starts[0]
    if b<len(src) and ends:
        b=ends[-1]
    body=quote(src,a,b)
    need(body['start']<=i<j<=body['end'] and body['end']-body['start']<=MAX_BODY,'Lost anchor')
    head=None
    if not YEAR.search(body['text']) and body['start']>0:
        head=date_line(src,body['start'])
    text=body['text'] if not head else SEPARATE+head['text']+CONTINUE+body['text']
    return dict(doc=r['doc'],base=[i,j],lead=head,body=body,text=text)


def prior(name):
    from contextlib import nullcontext
    with (workspace() if name in GROUPS else nullcontext()):
        a,s=passages.spans(name)
        chosen,s2=select.selected(name)
    out={}
    for v in a:
        ix=keyed(v['passages'],'doc')
        out[v['id']]=[ix[d] for d in chosen[v['id']]['aligned']]
    return out,dict(segments=s,ordering=s2)


def build(name,make):
    rows,_,src=pool.pool(name)
    selected,s=rank.load(name)
    need(keyed(rows).keys()==selected.keys(),'Coverage')
    original,s0=prior(name)
    tasks=defaultdict(list)
    events={}
    for r in rows:
        i=r['id']
        ids=selected[i]['chosen']
        index=keyed(r['passages'],'doc')
        events[i]=[None,None]
        for k,d in enumerate(ids):
            tasks[d].append((i,k,index[d]))
    for d,_,raw,_ in visit(tasks):
        for i,k,x in tasks[d]:
            events[i][k]=widen(raw,x)
    observations=[]
    log=[]
    for q in rows:
        uid=q['id']
        added=events[uid]
        need(all(added) and len(added)==2 and added[0]['doc']!=added[1]['doc'],'Page identity')
        log.append(dict(id=uid,A=original[uid],C=added))
        c=inputs.packet(q['text'],[t['text'] for t in added])
        observations.append((uid,{'updated':c}))
    name_out='expanded_'+name
    notes=save(AREA/(name+'.json'),log,make)
    parents=dict(ranking=s,selection=src,original=s0,offsets=notes)
    with workspace():
        return inputs.write_panel(name_out,observations,parents,
                 ['repair_study/material.py','repair_study/rank.py','repair_study/routing.py'],make)


def rows(name):
    need(name in TRAIN+GROUPS,'Bad group')
    output='expanded_'+name
    path=AREA/(name+'.json')
    meta,sig=locked(RUN/'inputs'/output/'plan.json')
    need(meta['upstream']['offsets']==sha(path) and meta['upstream']['ranking']==rank.load(name)[1],
         'Unlinked context')
    return keyed(read(path)),sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name',choices=TRAIN+GROUPS)
    p.add_argument('mode',choices=('create','verify'))
    a=p.parse_args()
    print(build(a.name,a.mode=='create'))
