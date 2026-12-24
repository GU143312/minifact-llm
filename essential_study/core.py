"""Small, immutable records. Only sanitized tables belong in OUT."""
import json
import os
import hashlib
from pathlib import Path
from collections import Counter, defaultdict

from direct_study.common import T,F,U,HOME,ROOT,QUESTION,read,require,sha,object_sha,put
from direct_study.boundary import bind,stamp

EXP = HOME/'experiments'
DATA = HOME/'datasets'
RUN = EXP/'essential_20261217'
OUT = ROOT/'reports/essential_20261217'
CODE = ROOT/'essential_study'
VOTE = {T:'S',F:'R',U:'U',None:'X'}
VENDOR = {'support':'S','refute':'R','insufficient':'U','ambiguous':'A'}
REVERSE = {v:k for k,v in VOTE.items()}


def rank(tag,*values):
    return object_sha(['essential.v1',tag,*values])


def opaque(obj):
    return rank('id',obj)[:18]


def unique(rows):
    result={r['id']:r for r in rows}
    require(len(result)==len(rows),'Duplicate id')
    return result


def persist(path,obj,create):
    if create and not path.exists():
        path.parent.mkdir(exist_ok=True,parents=True)
        put(path,obj)
    require(read(path)==obj, 'Unexpected drift in '+path.name)
    return sha(path)


def doc(text, evidence, context=None):
    x=dict(text=text,context=context or {},evidence=[
        dict(question=QUESTION,answer=p) if isinstance(p,str) else p for p in evidence])
    require(x['evidence'] and len(text)>0 and all(p['answer'].strip() for p in x['evidence']),'Empty input')
    return dict(id=opaque(x),**x)


def save_group(name,packets,records,create,extra=None):
    files=RUN/'data'
    docs=sorted(packets.values(),key=lambda d:rank('shuffle',d['id']))
    require(len(unique(records))==len(records) and
            {k for r in records for k in r['cases'].values()}==set(packets),'Orphan packet')
    require(all(doc(d['text'],d['evidence'],d['context'])==d for d in docs),'Noncanonical document')
    return dict(n=len(records),packets=len(docs),
            blind=persist(files/(name+'.json'),docs,create),
            answers=persist(files/(name+'.key.json'),records,create),extra=extra or {})


def inputs(name):
    s=read(RUN/'data'/(name+'.lock.json'))
    p=RUN/'data'/(name+'.json')
    require(s['data']['blind']==sha(p),'Input drift')
    return read(p)


def labels(name):
    s=read(RUN/'data'/(name+'.lock.json'))
    p=RUN/'data'/(name+'.key.json')
    require(s['data']['answers']==sha(p),'Key drift')
    return read(p)


def digest_code(*names):
    return bind(['essential_study/'+s for s in ('core.py',*names)])
