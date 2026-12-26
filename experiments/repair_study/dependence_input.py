"""Fit prespecified one-sided probes and publish only anonymous topology and margins."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from datetime import datetime

import numpy as np

from record_study import cohort, shortcut, supplement
from record_study.census import locator
from . import ledger, material, sample, views
from .shared import GROUPS, OUT, RUN, code, keyed, locked, need, read, save, sha, stamp

RULES=OUT/'DEPENDENCE_PLAN.md'
AREA=RUN/'dependence'
OUTPUT=OUT/'dependence.json'
FILES=('dependence_input.py','views.py','material.py','sample.py','record_study/shortcut.py',
       'record_study/supplement.py','record_study/cohort.py','record_study/census.py',
       'record_study/lexicon.py')


def graph(sources,pairs=None):
    """Join on nonempty page IDs and optionally the original within-cohort matched pair."""
    head={i:i for i in sources}
    def root(i):
        while head[i]!=i:
            head[i]=head[head[i]]
            i=head[i]
        return i
    def connect(i,j):
        a,b=root(i),root(j)
        head[max(a,b)]=min(a,b)
    pages=defaultdict(list)
    for k,docs in sources.items():
        for doc in set(docs):
            need(type(doc) is int and doc>=0,'Invalid corpus row')
            pages[doc].append(k)
    linked=set()
    cross=set()
    for keys in pages.values():
        if len(keys)>1:
            linked.update(keys)
            if len({key[0] for key in keys})>1:
                cross.update(keys)
            for k in keys[1:]:
                connect(keys[0],k)
    if pairs is not None:
        need(set(pairs)==set(sources),'Pair mismatch')
        by=defaultdict(list)
        for k,p in pairs.items():
            need(p is not None,'Missing pair')
            by[k[0],p].append(k)
        for keys in by.values():
            need(len(keys)==2,'Pair missing one side')
            connect(*keys)
    ids={k:j for j,k in enumerate(sorted({root(v) for v in head}),1)}
    return {k:dict(component=ids[root(k)],linked=k in linked,cross=k in cross) for k in sources}


def derive(groups,targets,pairs):
    need(set(groups)==set(targets) and set(pairs)<=set(groups),'Population mismatch')
    edges={'retrieved':groups,'inclusive':{k:v|{targets[k]} for k,v in groups.items()}}
    result={k:{} for k in groups}
    for scope,data in edges.items():
        full=graph(data)
        for g in GROUPS:
            local={k:v for k,v in pairs.items() if k[0]==g}
            grouped=graph({k:data[k] for k in local},local)
            for k in groups:
                if k[0]==g:
                    index=grouped[k]['component'] if k in local else None
                    result[k][scope]=dict(full[k],block=index)
    return result


def readings(group):
    a,first=views.select(group,'A')
    j,second=views.select(group,'J')
    need(a.keys()==j.keys(),'Missing documents')
    docs={}
    for k,x in a.items():
        need(x['text']==j[k]['text'],'Question changed')
        row={'query':x['text']}
        for side,body in [('A',x),('J',j[k])]:
            text=body['passages']
            masked,_=supplement.redact([dict(doc=i,text=t,start=0) for i,t in enumerate(text)])
            row[side]='\n'.join(text)
            row[side+'_cut']='\n'.join(masked)
        docs[k]=row
    return docs,dict(A=first,J=second)


def fit(training,testing,y):
    output=[{} for _ in testing]
    vocab={}
    for k in ('query','A','A_cut','J','J_cut'):
        targets=[z[k] for z in testing]
        if k in ('A','J'):
            targets.extend(z[k+'_cut'] for z in testing)
        matrix,vocab[k]=shortcut.sparse([v[k] for v in training],targets)
        scores=shortcut.ridge(matrix,y)
        need(len(scores)==len(targets),'Probe predictions missing')
        for i,r in enumerate(output):
            r[k]=scores[i]
            if k in ('A','J'):
                r[k+'_testcut']=scores[len(output)+i]
    return output,vocab


def build():
    full,base=cohort.get('fit',True)
    raw,fit_sig=readings('fit')
    old=[r for r in full if r['part']=='balanced']
    need(Counter(r['truth'] for r in old)=={'S':520,'R':520},'Training group changed')
    training=[raw[r['id']] for r in old]
    labels=np.array([1. if r['truth']=='S' else -1. for r in old])
    parents={'labels':base,'fit':fit_sig}
    panels={}
    order=[]
    docs,targets,pairs={},{},{}
    for g in GROUPS:
        new,refs=sample.get(g,True)
        data=keyed(new)
        keys=locator(data)
        passages,s0=readings(g)
        selections,s1=material.rows(g)
        need(data.keys()==passages.keys()==selections.keys()==keys.keys()
             and not data.keys() & raw.keys(),'Unknown alignment')
        parents[g]=dict(sample=refs,passages=s0,material=s1)
        for uid,(j,pair) in sorted(keys.items(),key=lambda e:e[1][0]):
            key=(g,j)
            record=data[uid]
            order.append((key,passages[uid]))
            entries=selections[uid]['A']+selections[uid]['C']
            docs[key]={v['doc'] for v in entries if v['text'].strip()}
            targets[key]=record['doc']
            if record['part']=='balanced':
                pairs[key]=pair
    need(len(order)==len(docs)==len(targets)==1440 and len(pairs)==800,'Incorrect population')
    topology=derive(docs,targets,pairs)
    scores,width=fit(training,[r for _,r in order],labels)
    for (key,_),pred in zip(order,scores,strict=True):
        g,i=key
        panels.setdefault(g,[]).append(dict(id=i,cluster=topology[key],scores=pred))
    return dict(phase='posthoc',plan=sha(RULES),training=len(old),vocab=width,
                sources=parents,groups=panels)


def run(create):
    _,parent=locked(ledger.HERE/'news.json')
    script=code(*FILES)
    prereq=dict(code=script,plan=sha(RULES),after=parent)
    sig=stamp(AREA/'plan.json',prereq,create)
    need(datetime.fromisoformat(read(AREA/'plan.json')['utc'])>
         datetime.fromisoformat(read(ledger.HERE/'news.json')['utc']),'Incorrect chronology')
    obj=build()
    digest=save(OUTPUT,obj,create)
    return stamp(AREA/'end.json',dict(code=script,upstream=sig,output=digest),create)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    print(run(p.parse_args().action=='create'))
