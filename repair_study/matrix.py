"""Construct label-free features on exact text and natural retrieval ranks only."""
from argparse import ArgumentParser
import io
import numpy as np
from record_study.pairs import id_for
from . import links, pool
from .shared import GROUPS, TRAIN, OUT, RUN, code, key, need, locked, sha, stamp, write

PRE=RUN/'descriptors'
RULES=OUT/'RETRIEVAL.md'


def matrix(name,make):
    rows,ranks,proof=pool.pool(name)
    result=[]
    keys=[]
    for i,v in enumerate(rows):
        q=v['text']
        uid=v['id']
        for p in v['passages']:
            result.append(links.matches(q,p['text'])+links.search_features(ranks[uid],p['doc']))
            keys.append([uid,p['doc']])
        if i%200==0:
            print(name,i,len(result),flush=True)
    x=np.ascontiguousarray(result,dtype='<f4')
    need(x.shape==(len(keys),140) and np.isfinite(x).all(),'Bad descriptors')
    blob=io.BytesIO()
    np.save(blob,x,allow_pickle=False)
    folder=PRE/name
    fingerprint=write(folder/'lexical.npy',blob.getvalue(),make)
    return stamp(folder/'plan.json',dict(code=code('matrix.py','pool.py','routing.py','links.py'),
        method=sha(RULES),upstream=proof,digest=fingerprint,order=key(keys),n=len(keys)),make)


def data(name):
    rows,_,p=pool.pool(name)
    base=PRE/name
    info,s=locked(base/'plan.json')
    path=base/'lexical.npy'
    need(info['digest']==sha(path) and info['upstream']==p and info['method']==sha(RULES),
         'Mismatched feature data')
    base=np.load(path,allow_pickle=False)
    bge,up=pool.scores(name)
    keys=[]
    relations=[]
    for v in rows:
        q=v['text']
        values=np.asarray([bge[id_for(q,x['text'])]['logits'][0] for x in v['passages']])
        for i,r in enumerate(v['passages']):
            keys.append([v['id'],r['doc']])
            relations.append([values[i],values.max()-values[i],float((values>values[i]).mean())])
    need(key(keys)==info['order'] and len(keys)==len(base),'Scorer order mismatch')
    return rows,np.column_stack((base,np.asarray(relations,dtype='<f4'))),dict(content=s,scores=up)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name',choices=TRAIN+GROUPS)
    p.add_argument('action',choices=('create','verify'))
    a=p.parse_args()
    print(matrix(a.name,a.action=='create'))
