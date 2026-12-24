"""Inspect only after the decision lock. Positions are zero-based Unicode indices, end exclusive."""
from collections import defaultdict
from record_study import census,conditions,search,supplement
from record_study.core import visit
from record_study.lexicon import canonical
from .routing import workspace
from .shared import TRAIN,need,keyed,ident
from . import material,rank,merge,sample


def split(pieces):
    """Allow a date excerpt from the start of the original page without joining it to a body."""
    out=[]
    for p in pieces:
        if 'body' not in p:
            out.append(p)
            continue
        h=p['lead']
        body=p['body']
        text=body['text'] if not h else material.SEPARATE+h['text']+material.CONTINUE+body['text']
        i,j=p['base']
        need(p['text']==text and body['start']<=i<j<=body['end'] and
             (not h or h['end']<=body['start']),'Bad segmented text')
        out.extend(dict(**row,doc=p['doc']) for row in (h,body) if row)
    return out


def raw(pieces):
    out=[]
    for p in pieces:
        i,j=p['base']
        b=p['body']
        t=b['text'][i-b['start']:j-b['start']]
        need(len(t)==j-i and 0<len(t)<=300,'Bad ranker window')
        out.append(dict(doc=p['doc'],start=i,end=j,text=t))
    return out


def check_coordinates(items,ref):
    by=defaultdict(list)
    for i,x in items.items():
        for r in split(x['A']+x['C']):
            by[r['doc']].append((r['start'],r['end'],r['text']))
        v=ref[i]
        by[v['doc']].append((v['start'],v['end'],v['excerpt']))
    n=0
    for d,_,t,_ in visit(by):
        for a,b,s in by.pop(d):
            need(0<=a<b<=len(t) and t[a:b]==s,'Original text or offsets changed')
            n+=1
    need(not by,'Missing source')
    return n


def previous():
    legacy=set()
    training=set()
    documents=[]
    digests=set()
    seals={}
    for name in TRAIN:
        old,base=material.rows(name)
        _,sources,prior=supplement.lookup(name)
        seals[name]=dict(added=base,prior=prior)
        legacy.update(p['doc'] for views in sources.values() for v in views.values() for p in v)
        if name in ('earlier','recent'):
            previous_items,seals[name]['supplement']=supplement.windows(name)
            legacy.update(p['doc'] for r in previous_items.values() for v in r['materials'].values() for p in v)
        for r in old.values():
            for piece in r['A']+r['C']:
                training.add(piece['doc'])
                documents.append(piece['text'])
                t=canonical(piece['text'])
                if len(t)>12:
                    digests.add(ident(t))
    return dict(previous=legacy,train=training,inputs=documents,digests=digests),seals


def hits(sources,target):
    locations={}
    for k,pieces in sources.items():
        spans=split(pieces)
        locations[k]=census.hit(spans,target)
        index=target['doc']
        locations[k]['all']=any(v['doc']==index and v['start']<=target['start'] and
                                v['end']>=target['end'] for v in spans)
    for field in locations['A']:
        need(not (locations['A'][field] or locations['C'][field]) or locations['J'][field],
             'Union lost a citation')
    return locations


def surface(q,parts):
    visible=merge.merge([p['text'] for p in parts])
    s='\n'.join(visible)
    marks=conditions.attributes(q,s)
    states={}
    for k in census.CHECK:
        states[k]=('na' if not marks[k+'_asked'] else 'all' if marks[k]==1 else
                   'other' if marks[k+'_other'] else 'missing' if marks[k+'_missing'] else 'partial')
    seen=set(states.values())-{'na'}
    state='na' if not seen else 'all' if seen=={'all'} else 'other' if 'other' in seen else (
          'missing' if 'missing' in seen else 'partial')
    return dict(state=state,equal=marks['equal']==1,converted=bool(marks['converted']),
                copy=any(canonical(q) in canonical(t) for t in visible),
                hint=any(supplement.HINT.search(t) is not None for t in visible),
                many_dates=len(conditions.marks(s)[0])>1,n=len(visible),length=sum(map(len,visible)))


def analyse(name,ref,history):
    with workspace():
        _,prior,source=supplement.lookup(name)
        queries,ranks,up=search.ranking(name)
    candidates,c=rank.load(name)
    choices,links=material.rows(name)
    records=keyed(queries)
    need(choices.keys()==records.keys()==ref.keys()==prior.keys()==candidates.keys(),'Retrieval coverage')
    checked=check_coordinates(choices,ref)
    copied=sample.duplicates(list(ref.values()),history['inputs'])
    results={}
    for i in ref:
        r=ref[i]
        q=records[i]['text']
        a=choices[i]['A']
        b=choices[i]['C']
        need(prior[i]['aligned']==a and candidates[i]['chosen']==[p['doc'] for p in b],
             'Different two-document selection')
        variants=dict(L=prior[i]['literal'],A=a,selected=raw(b),C=b,J=a+b)
        kinds={k:surface(q,variants[k]) for k in ('A','C','J')}
        docs=hits(variants,r)
        order=[j for j,v in candidates[i]['ranking']]
        rank_data=census.rankdata(ranks[i],r)
        rank_data['learned']=order.index(r['doc'])+1 if r['doc'] in order else 0
        need(bool(rank_data['learned'])==rank_data['wide'],'Wide pool disagreement')
        reuse={}
        for k,spans in [('A',a),('C',b),('J',a+b)]:
            new_set={p['doc'] for p in spans}
            duplicate=any(ident(z) in history['digests'] for t in spans
                          if len(z:=canonical(t['text']))>12)
            reuse[k]=dict(old_page=bool(new_set&history['previous']),train_page=bool(new_set&history['train']),
                          train_span=duplicate)
        flags=dict(reference_reused=r['doc'] in history['train'],overlap=i in copied,
                   known_page=r['doc'] in history['previous'],
                   same_two={p['doc'] for p in a}=={p['doc'] for p in b},
                   identical_c=merge.merge([p['text'] for p in a+b])==[p['text'] for p in b],
                   added_date=any(p['lead'] is not None for p in b),
                   future=census.years_over(q,r['year']))
        need(not flags['known_page'],'Original exclusion failed')
        results[i]=dict(hits=docs,rank=rank_data,surface=kinds,reuse=reuse,flags=flags)
    return results,dict(original=source,search=up,model=c,supplement=links,coordinates=checked)
