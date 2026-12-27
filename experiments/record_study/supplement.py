"""Counterfactual evidence after both unlabelled primary runs. Never used for selecting X."""
from argparse import ArgumentParser
from collections import Counter
import re
from .core import RUN,OUT,code,key,keyed,locked,need,read,save,sha,stamp,visit
from .inputs import links,panel,packet,write_panel
from .search import RESULT
from .select import selected,MODES
from .passages import best,spans
from .decision import HELD,blind,evaluated
from .conditions import DENY,RULING
from .focus import choices

FOLDER=RUN/'contrast'
FILES=['supplement.py','conditions.py','focus.py','decision.py','select.py','passages.py','search.py']
HINT=re.compile(RULING.pattern+'|'+DENY.pattern+r'|谣言|传闻不真|真相|网传不实|系假|事实核查|假新闻|查证')
SENTENCE=re.compile(r'[^。！？;；\n]+(?:[。！？;；\n]+|$)')
CUT=re.compile(r'[。！？”\n；]')


def span_at(doc,text,start):
    a=start+len(text)-len(text.lstrip())
    t=text.strip()
    return dict(doc=doc,start=a,end=a+len(t),text=t)


def given(q,target,freq):
    raw,doc=target['excerpt'],target['doc']
    n=len(raw)
    need(target['start']+n==target['end'],'Excerpt offset mismatch')
    a=0
    if n>600:
        center=best(q,raw,freq)
        need(center,'No text in excerpt')
        a=min(n-600,max(0,(center['start']+center['end'])//2-300))
    r=raw[a:a+600]
    start=target['start']+a
    if len(r)<=300:
        pieces=[span_at(doc,r,start)]
    else:
        lo,hi=len(r)-300,300
        options=[z.end() for z in CUT.finditer(r,lo-1,hi) if lo<=z.end()<=hi]
        cut=min(options,key=lambda t:abs(2*t-len(r))) if options else len(r)//2
        pieces=[span_at(doc,r[:cut],start),span_at(doc,r[cut:],start+cut)]
    pieces=[u for u in pieces if u['text']]
    need(pieces and all(len(p['text'])<=300 for p in pieces),'Reference budget')
    return pieces


def redact(spans):
    kept=[]
    edits=[]
    for j,p in enumerate(spans):
        s=p['text']
        cut=[]
        for m in SENTENCE.finditer(s):
            if HINT.search(m[0]):
                cut.append(m.span())
        if not cut:
            kept.append(s)
            continue
        for a,b in reversed(cut):
            edits.append(dict(section=j,doc=p['doc'],start=a+p['start'],end=b+p['start']))
            s=s[:a]+'……'+s[b:]
        if s.replace('……','').strip():
            kept.append(s)
    return kept,edits


def displace(bundles):
    order=sorted(bundles,key=lambda i:key('different event',i))
    ids={i:{p['doc'] for p in t} for i,t in bundles.items()}
    prints={i:{p['text'] for p in t} for i,t in bundles.items()}
    for shift in range(1,len(order)):
        route={i:order[(j+shift)%len(order)] for j,i in enumerate(order)}
        if all(not(ids[i]&ids[k] or prints[i]&prints[k]) for i,k in route.items()):
            return route
    raise ValueError('No one-to-one rotation')


def lookup(name):
    docs,p=panel(name)
    route,u=links(name)
    search,sp=spans(name)
    picks,sel=selected(name)
    packets=keyed(docs)
    ix=keyed(route)
    need(u==p,'Packet source')
    index={}
    for q in search:
        i=q['id']
        docs=keyed(q['passages'],'doc')
        index[i]={}
        for m in MODES:
            parts=[docs[d] for d in picks[i][m]]
            r=packet(q['text'],[p['text'] for p in parts])
            need(r==packets[ix[i]['views'][m]],'Wrong main document')
            index[i][m]=parts
    return search,index,dict(inputs=p,spans=sp,selection=sel)


def check_sources(rows):
    jobs={}
    for r in rows:
        for t in r['materials'].values():
            for x in t:
                jobs.setdefault(x['doc'],[]).append(x)
    n=0
    for i,url,raw,date in visit(jobs):
        for s in jobs[i]:
            need(0<=s['start']<s['end']<=len(raw) and
                raw[s['start']:s['end']]==s['text'] and len(s['text'])<=300,
                'Invalid quotation')
            n+=1
    need(n==sum(map(len,jobs.values())),'Missing source')
    return dict(count=n,distinct=len(jobs))


def create_panel(name,create):
    _,source,bound=evaluated(name)
    rows,material,up=lookup(name)
    wide,proof=choices(name)
    freq=read(RESULT/'frequencies.json')
    need(sha(RESULT/'frequencies.json')==locked(RESULT/'search.lock.json')[0]['df'],'DF drift')
    wrong=displace({i:p['aligned'] for i,p in material.items()})
    schedule=[]
    articles=[]
    for row in rows:
        i,q=row['id'],row['text']
        allviews=material[i].copy()
        allviews.update(expanded=wide[i]['spans'],given=given(q,source[i],freq),
                        wrong=material[wrong[i]]['aligned'])
        docs,mask=redact(allviews['aligned'])
        run={k:packet(q,[p['text'] for p in allviews[k]]) for k in ('expanded','given','wrong')}
        if mask:
            run['redacted']=packet(q,docs)
        schedule.append((i,run))
        articles.append(dict(id=i,text=q,trigger=wide[i]['trigger'],donor=wrong[i],
                             materials=allviews,deleted=mask))
    d=FOLDER/name
    meta=dict(**bound,**up,expanded=proof)
    stats=check_sources(articles)
    m=save(d/'windows.json',articles,create)
    rec=stamp(d/'plan.json',dict(code=code(*FILES),upstream=meta,quoted=stats,
              raw=m,design=sha(OUT/'FOLLOWUP.md')),create)
    return write_panel('contrast_'+name,schedule,dict(sources=rec),FILES,create)


def windows(name):
    d=FOLDER/name
    spec,sig=locked(d/'plan.json')
    need(spec['raw']==sha(d/'windows.json') and spec['design']==sha(OUT/'FOLLOWUP.md'),
         'Contrast changed')
    return keyed(read(d/'windows.json')),sig


def resolved(r,view):
    if view=='add':
        return 'expanded' if r['trigger'] else 'aligned'
    if view=='redacted' and not r['deleted']:
        return 'aligned'
    return view


def combine(name):
    main,ref,proof=evaluated(name)
    later,lock=blind('contrast_'+name)
    rows,sig=windows(name)
    need(main.keys()==later.keys()==rows.keys(),'Missing supplement')
    combined={}
    for i,r in rows.items():
        obs=dict(**main[i],**later[i])
        obs.update(add=obs[resolved(r,'add')],redacted=obs[resolved(r,'redacted')])
        combined[i]=obs
    return combined,ref,rows,dict(**proof,contrast=lock,windows=sig)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name',choices=HELD)
    p.add_argument('task',choices=('create','verify'))
    a=p.parse_args()
    print(create_panel(a.name,a.task=='create'))
