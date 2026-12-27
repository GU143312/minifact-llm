"""Focused semantic check and decomposition of source matches for the 80 re-read news items."""
import argparse
from collections import Counter
import re
from .core import RUN,OUT,sha,read,require,labels,stamp,opaque,digest_code,unique
from .scoring import summary, checked, shift


PATH=RUN/'audit'
DIGEST='9f597c18446dcca896a102c9130531a143ba898a01a03210dd5922a12f92bc51'


def register(create=False):
    require(sha(PATH/'obligations.json')==DIGEST, 'The original target was edited')
    rows=read(PATH/'obligations.json')
    sample=read(PATH/'blind80.json')
    require(len(sample)==len(rows)==80 and sha(PATH/'blind80.json')==read(PATH/'blind80.lock.json')['blind'],
            'Changed audit subset')
    for i,(r,s) in enumerate(zip(rows,sample,strict=True),1):
        a,b=r['start'],r['end']
        require(i==r['i'] and r['key']==s['key'] and 0<=a<b<=len(s['text'])
                and r['quote']==s['text'][a:b] and s['text'].count(r['quote'])==1
                and len(r['condition'])>6,'Invalid focused reference')
    require(Counter(x['focus'] for x in rows)==dict(voice=40,quantity=7,status=9,
                                               time=4,relation=10,scope=10),'Wrong category')
    return stamp(PATH/'obligation.lock.json',dict(target=DIGEST,code=digest_code('coverage.py'),
        protocol=sha(OUT/'COVERAGE.md'),sample=sha(PATH/'blind80.lock.json'),
        first=sha(PATH/'blind80.rating.lock.json'),more=sha(RUN/'data/enriched.lock.json')),create)


def alignment(create=False):
    from .inference import load_results
    plan=register()
    marks=read(PATH/'obligation_review.json')
    require(len(marks)==80,'Need one focused check per statement')
    source=unique(load_results('news','extract'))
    result={}
    keys=unique(labels('enriched'))
    for i,(s,r,v) in enumerate(zip(read(PATH/'blind80.json'),read(PATH/'obligations.json'),marks,
                                    strict=True),1):
        cid=opaque(s['text'])
        require(v['i']==i==keys[cid]['number'] and v['key']==r['key'],'Wrong targeted sample')
        facts=source[cid]['facts']
        require(re.fullmatch('[1-6]*',v['items']) and len(set(v['items']))==len(v['items']) and
                all(int(k)<=len(facts) for k in v['items']),'Invalid alignment index')
        n=len(v['items'])
        status='lost' if not n else 'single' if n==1 else 'split'
        require(status!='lost' or len(v['why'].strip())>=3,'Explain unmatched focus')
        anchors=[str(k) for k,t in enumerate(facts,1) if
                 any(a<=r['start'] and b>=r['end'] for a,b in t['positions'])]
        result[cid]=dict(status=status,kind=r['focus'],covered=bool(anchors),
                         same=bool(set(anchors)&set(v['items'])))
    require(keys.keys()==result.keys(),'Coverage cohort mismatch')
    stamp(PATH/'obligation_review.lock.json',dict(plan=plan,output=sha(PATH/'obligation_review.json'),
               source=sha(RUN/'generated/news/extract/sealed.json')),create)
    return result


def attach(rows):
    stored=alignment()
    for r in rows:
        if 'audit' in r:
            r['obligation']=stored[r['id']]


def status(r,ref):
    x=r['audit'][ref]
    if x in ('A','U'):
        return x
    require(x in ('S','R'),'Invalid review label')
    return 'agrees' if x==r['truth'] else 'opposes'


def decomposition(rows,arm,ref):
    """Partition benchmark matches. Presence of agreeing evidence does not prove its use."""
    buckets={}
    for k in ['agrees','opposes','A','U']:
        subset=[r for r in rows if status(r,ref)==k]
        if subset:
            buckets[k]=summary(subset,arm,slim=True)
    methods=checked(rows,arm)
    overall=summary(rows,arm,slim=True)
    require(sum(s['n'] for s in buckets.values())==len(rows) and
       all(sum(s['methods'][m]['correct'] for s in buckets.values())==overall['methods'][m]['correct']
           for m in methods),'Incorrect evidence partition')
    return dict(total=overall,subsets=buckets)


def report(rows):
    panel=[r for r in rows if 'audit' in r]
    require(len(panel)==80 and sum('obligation' in r for r in rows)==80,'Wrong focused cohort')
    augmented=[]
    for r in panel:
        b=dict(r)
        for arm,method in [('main','transfer'),('augmented','new_transfer')]:
            b[arm]={**r[arm],**r[method]}
        augmented.append(b)
    focus=[r['obligation'] for r in panel]
    counts=dict(n=len(focus),status=dict(Counter(x['status'] for x in focus)),
         covered=sum(x['covered'] for x in focus),same=sum(x['same'] for x in focus),
         span_or_miss={k:dict(Counter(x['status'] for x in focus if x['covered']==v))
                       for k,v in [('covered',True),('no_cover',False)]},
         by_kind={k:dict(Counter(x['status'] for x in focus if x['kind']==k))
                  for k in sorted({t['kind'] for t in focus})})
    scores={}
    for k in ('single','split','lost'):
        subset=[r for r in augmented if r['obligation']['status']==k]
        if not subset:
            continue
        refs=[dict(r,after=r['audit']['after']) for r in subset if r['audit']['after'] in 'SR']
        scores[k]=dict(source=shift(subset,'main','augmented',slim=True),
                 after=shift(refs,'main','augmented','after',slim=True) if refs else None)
    return dict(focus=counts,cases=scores,first=decomposition(augmented,'main','before'),
                end=decomposition(augmented,'augmented','after'))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('mode',choices=['prepare','align','verify'])
    mode=cli.parse_args().mode
    if mode=='prepare':
        print(register(True))
    else:
        rows=alignment(mode=='align')
        print(Counter(v['status'] for v in rows.values()))
