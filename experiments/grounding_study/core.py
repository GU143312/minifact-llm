"""Shared, content-addressed inputs. No source ID or label in a model packet."""
import hashlib
import json
from pathlib import Path
from contextlib import contextmanager

from direct_study.boundary import bind, stamp
from direct_study.common import HOME, ROOT, QUESTION, F, T, U, put, read, sha, require, object_sha
from direct_study.predict import normalize

BASE=HOME/'experiments'
DATA=HOME/'datasets'
RUN=BASE/'grounding_20261221'
OUT=ROOT/'reports/grounding_20261221'
OLD=BASE/'essential_20261217'
RAW=RUN/'raw'
VERDICT={T:'S',F:'R',U:'U',None:'X'}
EMPTY='No source material is provided.'


def order(*v):
    return object_sha(['grounding.v1',*v])


def uid(*v):
    return order('id',*v)[:20]


def save(path, obj, create):
    if create and not path.exists():
        put(path,obj)
    require(read(path)==obj, 'Changed or incompatible file '+path.name)
    return sha(path)


def keyed(rows, key='id'):
    rows=list(rows)
    out={r[key]:r for r in rows}
    require(len(out)==len(rows),'Duplicate '+key)
    return out


def packet(statement, passages, context=None):
    require(passages and isinstance(passages,list) and
            all(isinstance(t,str) and t.strip() for t in passages),'Blank evidence')
    row=dict(text=statement,context=context or {},
             evidence=[dict(question=QUESTION,answer=p) for p in passages])
    return dict(id=uid('packet',row),**row)


class Panel:
    def __init__(self,name):
        self.name=name
        self.index=[]
        self.packets={}

    def add(self,text,views,context=None,**meta):
        links={}
        for k,v in views.items():
            r=packet(text,v,context)
            pid=r['id']
            require(self.packets.setdefault(pid,r)==r,'Packet ID collision')
            links[k]=pid
        self.index.append(dict(cases=links,**meta))

    def commit(self, sources, dependencies, info, create):
        labels=sorted(self.index,key=lambda r:order('index',r['id']))
        docs=sorted(self.packets.values(),key=lambda r:order('model',r['id']))
        require(labels and len(keyed(labels))==len(labels),'Empty or repeated panel')
        require({d['id'] for d in docs}=={k for r in labels for k in r['cases'].values()},
                'Dangling packet')
        require(normalize(docs)==docs,'Noncanonical packets')
        target=RUN/'panels'/self.name
        a=save(target/'blind.json',docs,create)
        b=save(target/'secret.json',labels,create)
        files=['grounding_study/'+f+'.py' for f in ('core',*sources)]
        meta=dict(panel=self.name,code=bind(files),inputs=dependencies,info=info,
                  blind=a,answers=b,n=len(labels),packets=len(docs))
        return stamp(target/'plan.json',meta,create)


def metadata(name):
    path=RUN/'panels'/name/'plan.json'
    s=read(path)
    require(s['panel']==name and s['code']==bind(s['code']),'Panel lock mismatch')
    return s,sha(path)


def documents(name):
    meta,_=metadata(name)
    p=RUN/'panels'/name/'blind.json'
    require(sha(p)==meta['blind'],'Input changed')
    docs=read(p)
    require(len(keyed(docs))==meta['packets'] and normalize(docs)==docs,'Malformed packet set')
    for r in docs:
        fields={k:v for k,v in r.items() if k!='id'}
        require(r['id']==uid('packet',fields),'Input digest conflict')
    return docs


def labels(name):
    meta,_=metadata(name)
    path=RUN/'panels'/name/'secret.json'
    require(sha(path)==meta['answers'],'Index changed')
    rows=read(path)
    require(len(keyed(rows))==meta['n'],'Index incomplete')
    return rows


@contextmanager
def location(name):
    from evidence_study import measure
    prev=measure.ALLOWED,measure.RUN
    try:
        measure.ALLOWED,measure.RUN=(name,),RUN/'dc'
        yield measure
    finally:
        measure.ALLOWED,measure.RUN=prev
