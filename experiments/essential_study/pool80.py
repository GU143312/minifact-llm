"""All remaining original search candidates. The additional public-source notes are excluded."""
import argparse
from collections import Counter
from .core import (RUN, OUT, sha, read, inputs, labels, unique, doc, require, stamp, digest_code,
                   save_group)


def prepare(create=False):
    pool=RUN/'data/news.pool.json'
    require(sha(pool)==read(RUN/'data/news.lock.json')['pool'],'Candidate pool changed')
    x=read(pool)
    current=unique(inputs('news'))
    packets={}
    key=[]
    for k in sorted(labels('enriched'),key=lambda row:row['number']):
        base=current[k['original']]
        r=x[k['id']]
        seq=r['first']+[j for j in range(len(r['pool'])) if j not in r['first']]
        body=[r['pool'][i] for i in seq]
        require(len(set(seq))==len(seq)==len(body) and
                base['text']==r['text'] and [e['answer'] for e in base['evidence']]==body[:2],
                'Changed candidate pool')
        d=doc(r['text'],body,base['context'])
        cases={}
        if len(seq)>2:
            require(d['id'] not in current,'Duplicate study input')
            packets[d['id']]=d
            cases['all']=d['id']
        else:
            require(d==base,'Changed original packet')
        key.append(dict(id=k['id'],number=k['number'],original=base['id'],order=seq,cases=cases))
    require(len(packets)==77 and len(key)==80 and sum(len(r['order']) for r in key)==473,'Lost items')
    return stamp(RUN/'data/pool80.lock.json',dict(data=save_group('pool80',packets,key,create),
          code=digest_code('pool80.py'),pool=sha(pool),panels=sha(RUN/'data/enriched.lock.json'),
          retrieval=sha(RUN/'data/news_retrieval.lock.json'),primary=sha(RUN/'automatic.lock.json'),
          protocol=sha(OUT/'POOL.md')),create)


def review(create=False):
    plan=prepare()
    path=RUN/'audit/pool80.review.json'
    rows=read(path)
    before=unique(labels('enriched'))
    choices=unique(labels('news_retrieval'))
    output={}
    for ref,a in zip(labels('pool80'),rows,strict=True):
        i=ref['id']
        label=before[i]['before']
        after=a['label']
        require(i==a['id'] and a['number']==ref['number'] and after in ('S','R','U','A')
                and a['why'].strip(), 'Missing pool review')
        if not ref['cases']:
            require(label==after,'Same packet, different review')
        focus=set(a['positions'])
        order=ref['order']
        require(all(1<=t<=len(order) for t in focus) and len(focus)==len(a['positions']),
                'Invalid evidence index')
        if after in ('S','R') and after!=label:
            require(any(k>2 for k in focus),'No new evidence for resolution')
        hits={}
        for arm in ['lex','target','diverse']:
            picked=choices[i]['positions'][arm]
            hits[arm]=bool(focus) and all(order[k-1] in picked for k in focus)
        output[i]=dict(label=after,passages=len(order),size=len(focus),hits=hits)
    require(len(output)==80,'Review missing')
    stamp(RUN/'audit/pool80.lock.json',dict(input=plan,review=sha(path)),create)
    return output


def attach(rows):
    from .ledger import collect
    data=collect('pool80')
    lookup=unique(labels('pool80'))
    audit=review()
    for r in rows:
        cid=r['id']
        if cid not in audit:
            continue
        ref=lookup[cid]
        v=audit[cid].copy()
        if ref['cases']:
            result=data[ref['cases']['all']]
            require(result['claim']==cid and result['length']==v['passages'],'Wrong intervention')
            v['decision']=result['votes']
        else:
            from .gather import BASIC
            v['decision']={m:r['main'][m] for m in BASIC}
        r['pool']=v


def report(rows):
    from .scoring import shift, transitions
    result=[]
    for r in rows:
        if 'audit' in r:
            p=r['pool']
            z=p['decision']
            result.append(dict(id=r['id'],truth=r['truth'],main={k:r['main'][k] for k in z},
                     full=z,added={k:r['augmented'][k] for k in z},hits=p['hits'],
                     first=r['audit']['before'],last=p['label'],web=r['audit']['after'],
                     size=p['size'],n=p['passages']))
    require(len(result)==80 and sum(x['n'] for x in result)==473,'Partial audit')
    clear=[x for x in result if x['last'] in 'SR']
    initial=[x for x in result if x['first'] in 'UA']
    recovered=[x for x in initial if x['last'] in 'SR']
    return dict(n=len(result),passages=sum(x['n'] for x in result),
          first_to_full=dict(Counter(x['first']+x['last'] for x in result)),
          full_to_web=dict(Counter(x['last']+x['web'] for x in result)),
          distribution=dict(Counter(x['last'] for x in result)),
          by_source=dict(Counter(x['truth']+x['last'] for x in result)),
          resolved=len(recovered),possible_pair=sum(x['size']<=2 for x in recovered),
          hits={k:sum(x['hits'][k] for x in recovered) for k in ('lex','diverse','target')},
          source=shift(result,'main','full'),web_source=shift(result,'full','added'),
          matches=shift(clear,'main','full','last'),
          insufficient=shift([x for x in result if x['last']=='U'],'main','full','last'),
          transitions=transitions(result,'main','full'))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['prepare','review','verify'])
    arg=cli.parse_args().action
    if arg=='prepare':
        print(prepare(True))
    else:
        print(Counter(t['label'] for t in review(arg=='review').values()))
