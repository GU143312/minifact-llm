"""Retrieval-only diagnostic. Look further into candidate articles at the same reading budget."""
from argparse import ArgumentParser
from collections import defaultdict
import re
from .core import N,RUN,OUT,code,keyed,locked,need,read,save,sha,stamp,visit
from .conditions import marks,attributes
from .inputs import panel,links
from .passages import anchors,strip_control,word_idf,pick_two,novelty,BOUNDARY
from .search import RESULT,ranking
from . import pairs
from grounding_study.worker import local_core
from retrieval_study.judge import running

FOLDER=RUN/'extended'
PROGRAM=['focus.py','inputs.py','conditions.py','passages.py','pairs.py','lexicon.py','search.py']
KEYS=('year','month','day','unit','basis')


def wider(t):
    return list(dict.fromkeys(d for v in ('literal','topic') for d,_ in t[v][:40]))


def gate(q,texts):
    for p in texts:
        d=attributes(q,p)
        if (d['terms']>=.65 and (not d['speech'] or d['voice']) and
            all(not d[k+'_asked'] or d[k]==1 for k in KEYS)):
            return False
    return True


def tight(q,raw,freq):
    if len(raw)<=300:
        start=0
    else:
        weights={}
        seen={}
        bests=defaultdict(float)
        last=len(raw)-140
        for end,(word,w) in anchors(q).iter(strip_control(raw)):
            if word not in weights:
                weights[word]=w*word_idf(N,freq.get(word,0))
            first=max(0,(end-139+39)//40,seen.get(word,0))
            stop=min((end-len(word)+1)//40,last//40)
            for j in range(first,stop+1):
                bests[j*40]+=weights[word]
            seen[word]=max(stop+1,seen.get(word,0))
            if end-len(word)+1>=last and last%40 and (word,'last') not in seen:
                bests[last]+=weights[word]
                seen[word,'last']=1
        def merit(i):
            n=raw[i:i+140].count('\n')
            return round(bests[i]*(1.-min(.35,max(0,n-3)*.018)),7),-i
        focus=max(bests,key=merit) if bests else 0
        s=min(max(focus-48,0),len(raw)-300)
        lo=max(0,s-40)
        options=[m.end() for m in BOUNDARY.finditer(raw,lo,min(focus,s+25))]
        start=min(options,key=lambda z:abs(s-z)) if options else s
        start=min(max(start,0),len(raw)-300)
    chunk=raw[start:start+300]
    if not chunk.strip():
        m=re.search(r'\S',raw)
        if not m:
            return None
        start=m.start()
        chunk=raw[start:start+300]
    start+=len(chunk)-len(chunk.lstrip())
    text=chunk.strip()
    need(0<len(text)<=300 and text==raw[start:start+len(text)],'Wrong raw focus')
    return dict(start=start,end=start+len(text),text=text)


def generate(name,create):
    rows,ranks,up=ranking(name)
    queries=keyed(rows)
    freq=read(RESULT/'frequencies.json')
    need(sha(RESULT/'frequencies.json')==locked(RESULT/'search.lock.json')[0]['df'],'DF drift')
    bydoc=defaultdict(list)
    for i,r in ranks.items():
        for j in wider(r):
            bydoc[j].append(i)
    segments=defaultdict(dict)
    with running(),local_core():
        seen=set()
        for j,url,raw,date in visit(bydoc):
            need(j not in seen,'Repeated physical row')
            seen.add(j)
            for i in bydoc[j]:
                v=tight(queries[i]['text'],raw,freq)
                if v:
                    segments[i][j]=dict(doc=j,**v)
            if len(seen)%10000==0:
                print(name,len(seen),'/',len(bydoc),flush=True)
    need(seen==set(bydoc),'Missing documents')
    articles=[dict(**r,passages=[segments[r['id']][j] for j in wider(ranks[r['id']])
              if j in segments[r['id']]]) for r in rows]
    folder=FOLDER/name
    fingerprint=save(folder/'windows.json',articles,create)
    return stamp(folder/'plan.json',dict(code=code(*PROGRAM),upstream=up,n=len(rows),
            passages=sum(len(s['passages']) for s in articles),data=fingerprint,
            method=sha(OUT/'FOLLOWUP.md')),create)


def pool(name):
    d=FOLDER/name
    spec,sig=locked(d/'plan.json')
    need(sha(d/'windows.json')==spec['data'] and spec['method']==sha(OUT/'FOLLOWUP.md'),
         'Changed extended windows')
    return read(d/'windows.json'),sig


def score(q,t,relevance):
    d=attributes(q,t)
    x=(.67*relevance+2.5*d['terms']+1.45*d['year']+.65*d['month']+.4*d['day']
       +1.15*d['unit']+.7*d['basis']+.36*d['record']+.32*d['speech']*d['voice']
       -1.6*d['year_other']-.7*d['month_other']-.3*d['unit_other']-.22*d['basis_other'])
    nav=sum(len(s.strip())<=6 for s in t.splitlines())
    return x-min(1.6,max(0,nav-4)*.09),d


def extend(q,docs,scores):
    items={}
    for j,t in docs.items():
        val=scores[pairs.id_for(q,t['text'])]['logits'][0]
        items[j]=score(q,t['text'],val)
    first=max(items,key=lambda j:items[j][0])
    lead=items[first][1]
    needed=marks(q)[5]-marks(docs[first]['text'])[5]
    def supplement(k):
        z,data=items[k]
        words=marks(docs[k]['text'])[5]
        missing=len(needed&words)/max(1,len(needed))
        return z+1.5*missing+.7*sum((1-lead[v])*data[v] for v in KEYS)
    order=[first]+sorted((j for j in items if j!=first),key=lambda j:-supplement(j))
    return pick_two(order,docs)


def action(name,task):
    if task in ('create','verify'):
        return generate(name,task=='create')
    rows,up=pool(name)
    samples=[(q['text'],t['text']) for q in rows for t in q['passages']]
    if task=='score':
        return pairs.compute('wide_'+name,'bge',samples,up)
    scores,proof=pairs.replay('wide_'+name,'bge',samples,up)
    docs,p=panel(name)
    route,proof2=links(name)
    material=keyed(docs)
    selected=keyed(route)
    need(p==proof2,'Original passages changed')
    results=[]
    for r in rows:
        q,i=r['text'],r['id']
        spans=keyed(r['passages'],'doc')
        a=material[selected[i]['views']['aligned']]
        ids=extend(q,spans,scores)
        need(q==a['text'] and len(ids)==2,'Inconsistent query')
        results.append(dict(id=i,trigger=gate(q,a['passages']),spans=[spans[k] for k in ids]))
    dest=FOLDER/name
    rec=save(dest/'lookup.json',results,task=='pick')
    return stamp(dest/'end.json',dict(code=code(*PROGRAM),plan=up,bge=proof,source=p,
                 n=len(results),results=rec),task=='pick')


def choices(name):
    d=FOLDER/name
    meta,sig=locked(d/'end.json')
    need(meta['plan']==pool(name)[1] and meta['results']==sha(d/'lookup.json'),'Wrong supplement')
    return keyed(read(d/'lookup.json')),sig


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('name',choices=('cal','recent','earlier'))
    cli.add_argument('task',choices=('create','verify','score','pick','check'))
    a=cli.parse_args()
    print(action(a.name,a.task))
