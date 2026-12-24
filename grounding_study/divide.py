"""Exact byline matching and a one-way partition into development and unused news."""
from collections import Counter,defaultdict
from argparse import ArgumentParser
from .core import (RUN,OUT,bind,sha,require,read,order,uid)
from .pools import validates,write
from .corpus import ARCHIVE,DIGEST

SIZES={'article':(200,200),'cal':(48,48),'fit':(96,0)}
LIMITS={'test':('article',),'dev':('cal',),'train':('article','cal','fit')}


def pairing(rows):
    # Use both classes of a single byline and original split. The side with fewer rows is exhausted.
    d=defaultdict(list)
    for x in rows:
        d[x['truth']].append(x)
    few,many=sorted(('S','R'),key=lambda y:(len(d[y]),y))
    partners={x['source']:x for x in d[many]}
    for x in sorted(d[few],key=lambda r:order('draw',r['source'])):
        def loss(y):
            return (int(y['media']!=x['media']),int(y['reported']!=x['reported']),
                    int(y['number']!=x['number']),
                    abs(len(y['text'].split())-len(x['text'].split())),
                    order('link',x['source'],y['source']))
        y=min(partners.values(),key=loss)
        del partners[y['source']]
        group=uid('same_writer',x['source'],y['source'])
        yield [dict(v,group=group,panel='balanced') for v in (x,y)]


def divide(rows):
    groups=defaultdict(list)
    for r in rows:
        groups[r['split'],r['author']].append(r)
    selected={n:[] for n in SIZES}
    used=set()
    for split,panels in LIMITS.items():
        pairs=[p for (s,k),items in groups.items() if s==split for p in pairing(items)]
        pairs.sort(key=lambda pair:order('new-pairs',pair[0]['group']))
        for name in panels:
            need=SIZES[name][0]-len(selected[name])//2
            pick,pairs=pairs[:need],pairs[need:]
            for a,b in pick:
                require(a['author']==b['author'] and a['split']==b['split'],'Cross-source pair')
                selected[name].extend((a,b))
                used.update((a['source'],b['source']))
    require(len(used)==sum(map(len,selected.values())),'Overlapping main articles')
    for name in ('article','cal'):
        desired=SIZES[name][1]
        authors=Counter(r['author'] for r in selected[name] if r['truth']=='R')
        supply=[r for r in rows if r['source'] not in used and r['truth']=='R'
                and name in LIMITS[r['split']] and r['author'] in authors]
        # Prefer the original test/dev split of each evaluation, then match byline frequencies.
        taken=Counter()
        for _ in range(desired):
            def priority(r):
                a=r['author']
                return (r['split']=='train',taken[a]/authors[a],order('risk',r['source']))
            require(supply,'Too few independent negatives')
            x=min(supply,key=priority)
            supply.remove(x)
            selected[name].append(dict(x,group=uid('extra',x['source']),panel='risk'))
            used.add(x['source'])
            taken[x['author']]+=1
    require(len(used)==sum(2*n+k for n,k in SIZES.values()),'Split size or reuse error')
    for stage,items in selected.items():
        validates(items,*SIZES[stage])
        require(all(stage in LIMITS[r['split']] for r in items),'Upstream split leakage')
    return selected


def run(create):
    guard=RUN/'raw'/'eligible.lock.json'
    v=read(guard)
    source=RUN/'raw'/'eligible.json'
    require(v['code']==bind(v['code']) and v['archive']==sha(ARCHIVE)==DIGEST and
            v['pool']==sha(source) and v['design']==sha(OUT/'NEWS_DESIGN.md'),'Eligibility changed')
    pool=read(source)
    bins=divide(pool)
    for tag,items in bins.items():
        info=dict(pairs=SIZES[tag][0],extra=SIZES[tag][1],bylines=len({r['author'] for r in items}),
                  upstream=dict(Counter(v['panel']+'_'+v['split'] for v in items)),
                  passages=sum(len(r['passages']) for r in items))
        print(tag,info,flush=True)
        if create is not None:
            print(write(tag,items,info,dict(base=sha(guard),data=DIGEST),['corpus','divide'],create),
                  flush=True)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('capacity','freeze','verify'))
    run({'capacity':None,'freeze':True,'verify':False}[cli.parse_args().action])
