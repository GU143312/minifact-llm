"""Read a fixed subsample of full passage pools. No labels, predictions or reader training."""
import argparse
from essential_study.retrieval import pick
from .core import (RUN,OUT,Panel,bind,require,save,sha,read,stamp,keyed,
                   object_sha,order,labels,metadata)
from .readthrough import ids,lock,REASONS
from .pools import get
from .complements import build

ROOT=RUN/'witness'
STUDY='guided'
FILES=['grounding_study/'+s+'.py' for s in (
    'core','readthrough','pools','witness','guided','complements','views','apply',
    'candidate','signals','assessment')]+['essential_study/retrieval.py']
PAIRS=('pair','reverse','anchor','other')
SOURCES=('article','search')
BATCH=4


def registration(write):
    path=ROOT/'plan.json'
    if write and not path.exists():
        require(not (RUN/'reading/J/ratings.lock.json').exists() and all(
            not (RUN/'dc'/k/'baseline').exists() for k in SOURCES),'Late plan')
    return stamp(path,dict(selection=ids('J',False)[1],protocol=sha(OUT/'WITNESS.md'),
        code=bind(FILES),views=list(PAIRS),batch=BATCH,news=sha(RUN/'method/plan.json')),write)


def mix(write):
    registered=registration(False)
    _,first=lock('J',False)
    file=ROOT/'input.lock.json'
    if write and not file.exists():
        require(all(not (RUN/'predictions'/(s+'.json')).exists() for s in SOURCES),
                'Results should not be available yet')
    spec=ids('J',False)[0]
    data=[]
    for name in SOURCES:
        lookup=keyed(get(name))
        for k in spec[name]['keys']:
            data.append((k,name,lookup[k]))
    data.sort(key=lambda x:order('witness',x[0]))
    blind=[]
    index=[]
    for n,(uid,name,r) in enumerate(data,1):
        code=f'W{n:03d}'
        blind.append(dict(code=code,text=r['text'],passages=r['passages']))
        index.append(dict(code=code,id=uid,source=name))
    require(len(keyed(index))==len(keyed(blind,'code'))==200,'Expected 200 different topics')
    print(len(blind),sum(len(r['passages']) for r in blind))
    a=save(ROOT/'blind.json',blind,write)
    b=save(ROOT/'private.json',index,write)
    return stamp(file,dict(registered=registered,first=first,blind=a,lookup=b),write)


def fetch():
    f=ROOT/'input.lock.json'
    v=read(f)
    require(v['registered']==registration(False) and v['blind']==sha(ROOT/'blind.json')
            and v['lookup']==sha(ROOT/'private.json'),'Full pool changed')
    return read(ROOT/'blind.json')


def interpret(src,item):
    code,a,b,rating,phrase,reason,note=item
    pool=src['passages']
    require(code==src['code'] and isinstance(rating,str) and len(rating)==4 and
            set(rating)<=set('SRUA') and reason in REASONS and len(note)>=5,
            'Review fields '+str(code))
    require(type(a) is type(b) is int and 1<=a<=len(pool) and 1<=b<=len(pool) and a!=b,
            'Passages '+code)
    p=pool[a-1]
    require(len(phrase)>=4 and phrase.strip()==phrase and p.count(phrase)==1,'Quote '+code)
    start=p.index(phrase)
    return dict(code=code,source=object_sha(src),a=a-1,b=b-1,
        verdict=dict(zip(('pool','pair','anchor','other'),rating,strict=True)),
        span=dict(start=start,end=start+len(phrase),text=phrase),reason=reason,note=note)


def annotate(start,items):
    pool=fetch()
    require(1<=start<=len(pool) and (start-1)%BATCH==0 and len(items)==BATCH,'Invalid batch')
    records=[interpret(r,x) for r,x in zip(pool[start-1:start+BATCH-1],items,strict=True)]
    return save(ROOT/'annotations'/f'{start:03d}.json',records,True)


def ratings(write):
    src=fetch()
    all_rows=[]
    path=ROOT/'answers.lock.json'
    files=[ROOT/'annotations'/f'{i:03d}.json' for i in range(1,len(src)+1,BATCH)]
    require(set(files)==set((ROOT/'annotations').glob('*.json')),'Wrong set of review files')
    for p in files:
        all_rows.extend(read(p))
    for r,d in zip(all_rows,src,strict=True):
        v=r['verdict']
        line=[r['code'],r['a']+1,r['b']+1,
              ''.join(v[k] for k in ('pool','pair','anchor','other')),
              r['span']['text'],r['reason'],r['note']]
        require(interpret(d,line)==r,'Invalid response')
    if write and not path.exists():
        require(all(not (RUN/'predictions'/(k+'.json')).exists() for k in SOURCES),
                'Reader should finish before verdict join')
    return keyed(all_rows,'code'),stamp(path,dict(source=sha(ROOT/'input.lock.json'),
                 ratings=object_sha(all_rows),files=[sha(p) for p in files]),write)


def format_pair(src,choice):
    pool=src['passages']
    a,b=choice['a'],choice['b']
    ranking=pick(src['text'],pool,k=len(pool))
    pair=[pool[j] for j in ranking if j in (a,b)]
    require(len(pair)==2 and set(pair)=={pool[a],pool[b]},'Inconsistent choices')
    return dict(pair=pair,reverse=pair[::-1],anchor=[pool[a]],other=[pool[b]])


def freeze(write):
    source=mix(False)
    choices,answers=ratings(write)
    panel=Panel(STUDY)
    lookup=keyed(read(ROOT/'private.json'),'code')
    for r in fetch():
        y=lookup[r['code']]
        v=format_pair(r,choices[y['code']])
        require(tuple(v)==PAIRS,'Unexpected views')
        panel.add(r['text'],v,id=y['id'])
    receipt=panel.commit(['witness','readthrough','pools'],
        dict(inputs=source,ratings=answers),dict(n=len(panel.index),views=list(PAIRS)),write)
    require(all(set(r)=={'id','cases'} for r in labels(STUDY)) and
            metadata(STUDY)[0]['packets']==800,'Duplicate selected input or metadata')
    build(STUDY,write)
    return receipt


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('plan','check','mix','verify','freeze','replay'))
    k=cli.parse_args().verb
    if k in ('plan','check'):
        print(registration(k=='plan'))
    elif k in ('mix','verify'):
        print(mix(k=='mix'))
    else:
        print(freeze(k=='freeze'))
