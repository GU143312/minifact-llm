"""After the primary readout only. More corpus passages without benchmark targets.

The retriever sees no predictions, reasons, source pointers from labels or error flags.
The source documents of the retrieved windows are reopened after selection only.
"""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from record_study import conditions,passages
from record_study.lexicon import grams
from record_study.core import ident,visit
from . import pool,rank,material,views,merge
from .shared import RUN,OUT,GROUPS,need,code,locked,key,read,keyed,sha,stamp,save

HOME=RUN/'followup'
INPUT=HOME/'inputs'
RULES=OUT/'FOLLOWUP_PLAN.md'
NAME='more_pages'
FILES=('further.py','pool.py','rank.py','material.py','merge.py','views.py','record_study/conditions.py',
       'record_study/passages.py','record_study/lexicon.py')
COUNT=20
NOVEL=.35


def choose(question,old,options,order):
    """First new page by prior rank. Second prioritises matching contextual information."""
    known={p['doc'] for p in old}
    prior=[p.get('body',p)['text'] for p in old]
    pool_order=order[:COUNT]
    need(set(pool_order)<=set(options) and len(set(order))==len(order),'Inconsistent rank table')
    def novel(doc):
        text=options[doc]['text']
        return doc not in known and bool(grams(text,(3,))) and all(
            passages.novelty(s,text)>=NOVEL for s in prior)
    hits=[]
    for doc in pool_order:
        if novel(doc):
            hits.append(doc)
            known.add(doc)
            prior.append(options[doc]['text'])
            break
    if hits:
        years,_,_,units,*_=conditions.marks(question)
        missing=grams(question,(2,))-set().union(*(grams(s,(2,)) for s in prior))
        def useful(d):
            text=options[d]['text']
            y,_,_,u,*_=conditions.marks(text)
            return len(years&y),len(units&u),len(missing&grams(text,(2,))),-pool_order.index(d)
        candidates=[d for d in pool_order if novel(d)]
        if candidates:
            hits.append(max(candidates,key=useful))
    return hits


def packet(q,texts):
    need(q.strip() and 1<=len(texts)<=6 and all(s.strip() for s in texts),'Invalid supplementary packet')
    return dict(id=ident('observation',q,texts),text=q,passages=texts)


def assemble(g):
    wide,_,w=pool.pool(g)
    rankings,h=rank.load(g)
    previous,o=material.rows(g)
    joint,s=views.select(g,'J')
    need(len(wide)==720 and keyed(wide).keys()==joint.keys()==rankings.keys()==previous.keys(),'Input mismatch')
    extra=defaultdict(list)
    selected={}
    for q in wide:
        i=q['id']
        j=joint[i]
        old=previous[i]['A']+previous[i]['C']
        need(merge.merge([t['text'] for t in old])==j['passages'] and j['text']==q['text'] and
             packet(j['text'],j['passages'])==j,'Different original text')
        options=keyed(q['passages'],'doc')
        order=[k for k,_ in rankings[i]['ranking']]
        docs=choose(q['text'],old,options,order)
        selected[i]=[None]*len(docs)
        for ix,d in enumerate(docs):
            extra[d].append((i,ix,options[d]))
    for doc,_,src,_ in visit(extra) if extra else ():
        for i,ix,r in extra.pop(doc):
            selected[i][ix]=material.widen(src,r)
    need(not extra,'Page not located')
    links=[]
    docs={}
    controls=set(sorted(joint,key=lambda q:key('W bridge',g,q))[:12])
    for i,j in joint.items():
        text=list(j['passages'])
        added=[]
        for new in selected[i]:
            if not any(new['text'] in original for original in text):
                text.append(new['text'])
                added.append(new)
        candidate=packet(j['text'],text)
        need(candidate['passages'][:len(j['passages'])]==j['passages'],'Did not append intact')
        docs[candidate['id']]=candidate
        if i in controls:
            need(docs.setdefault(j['id'],j)==j,'Repeated control')
        links.append(dict(id=i,group=g,W=candidate['id'],J=j['id'],n=len(j['passages']),
                          added=added,control=i in controls))
    return links,docs,dict(wide=w,ranking=h,original=o,joint=s)


def build(make):
    links=[]
    docs={}
    upstream={}
    for g in GROUPS:
        v,extra,upstream[g]=assemble(g)
        need(not set(docs)&set(extra),'Overlapping questions')
        docs.update(extra)
        links+=v
    need(len(keyed(links))==1440 and sum(v['control'] for v in links)==24,'Partial cohort')
    prior=locked(RUN/'outcomes/news.json')[1]
    verified=locked(RUN/'outcomes/reference.json')[1]
    packets=sorted(docs.values(),key=lambda v:key('extra material',v['id']))
    a=save(INPUT/'blind.json',packets,make)
    b=save(INPUT/'mapping.json',links,make)
    info=dict(code=code(*FILES),scope=sha(RULES),news=prior,reading=verified,depth=COUNT,threshold=NOVEL,
              origins=upstream,n=len(packets),controls=24,questions=len(links),blind=a,mapping=b)
    print('packets',len(packets),'added by count',sorted(Counter(len(v['added']) for v in links).items()))
    return stamp(INPUT/'plan.json',info,make)


def panel(name=NAME):
    spec,ref=locked(INPUT/'plan.json')
    p=INPUT/'blind.json'
    need(name==NAME and spec['scope']==sha(RULES) and spec['blind']==sha(p),'Wrong supplemental inputs')
    data=read(p)
    need(len(keyed(data))==spec['n'] and all(r==packet(r['text'],r['passages']) for r in data),'Packet not intact')
    return data,ref


def lookup():
    data,ref=panel()
    spec,_=locked(INPUT/'plan.json')
    p=INPUT/'mapping.json'
    need(sha(p)==spec['mapping'],'Bad mapping')
    index=keyed(read(p))
    docs=keyed(data)
    need(len(index)==1440 and set(docs)=={r['W'] for r in index.values()}|
         {r['J'] for r in index.values() if r['control']},'Missing document')
    return docs,index,ref


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('op',choices=('create','verify'))
    print(build(parser.parse_args().op=='create'))
