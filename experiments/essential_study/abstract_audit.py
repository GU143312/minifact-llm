"""Reading selected abstracts without per-row labels, then joining once sealed."""
import argparse
from collections import Counter
from .core import RUN,OUT,rank,read,sha,require,inputs,labels,unique,digest_code,persist,stamp

FOLDER=RUN/'audit'
SPEC=OUT/'ABSTRACTS.md'


def prepare(create=False):
    docs=unique(inputs('science'))
    choices=labels('science')
    chosen=[]
    for tag,n in [('U',60),('S',20),('R',20)]:
        pool=sorted((r for r in choices if r['truth']==tag),key=lambda r:rank('add-check',r['id']))
        chosen+=pool[:n]
    mixed=sorted(chosen,key=lambda r:rank('mix-check',r['id']))
    require(len(unique(mixed))==100,'Incomplete supplemental reading')
    sample=[]
    for n,r in enumerate(mixed,1):
        d=docs[r['cases']['main']]
        sample.append(dict(number=n,text=d['text'],passages=[q['answer'] for q in d['evidence']]))
    p=persist(FOLDER/'abstracts.json',sample,create)
    stamp(FOLDER/'abstracts.lock.json',dict(sample=p,plan=sha(SPEC),
        code=digest_code('abstract_audit.py'),source=sha(RUN/'data/science.lock.json')),create)
    return mixed,sample


def check(votes,docs):
    require(len(votes)==len(docs),'Expected one review per item')
    for v,d in zip(votes,docs,strict=True):
        require(v['number']==d['number'] and set(v)=={'number','label','reason','refs'},
                'Incomplete annotation')
        label=v['label']
        require(label in ('S','R','U','A') and v['reason'] in
            {'S':[1],'R':[2],'U':[3,4,5,6,7],'A':[8]}[label],'Reason mismatch')
        idx=v['refs']
        require(idx and idx==sorted(set(idx)) and min(idx)>=1 and max(idx)<=len(d['passages']),
                'Bad abstract pointer')


def review(create=False):
    mixed,sample=prepare()
    f=FOLDER/'abstracts.review.json'
    votes=read(f)
    check(votes,sample)
    stamp(FOLDER/'abstracts.review.lock.json',dict(votes=sha(f),
         sample=sha(FOLDER/'abstracts.lock.json')),create)
    return {r['id']:v for v,r in zip(votes,mixed,strict=True)}


def attach(rows):
    trial=review()
    origins=unique(labels('science'))
    require(set(unique(rows))==set(origins) and set(trial)<=set(origins),'Mismatched audit sample')
    for r in rows:
        if r['id'] not in trial:
            continue
        x=trial[r['id']]
        target=origins[r['id']]
        loc={j-1 for j in x['refs']}
        r['reading']=dict(label=x['label'],reason=x['reason'],pointers=len(loc),
          covered=any(set(s)<=loc for s in target['rationales']))


def report(rows):
    sample=[r for r in rows if 'reading' in r]
    require(Counter(r['truth'] for r in sample)=={'S':20,'R':20,'U':60},'Invalid review extent')
    def counts(group):
        return dict(Counter(r['reading']['label'] for r in group))
    def per_class(g):
        return dict(n=len(g),labels=counts(g),same=sum(r['truth']==r['reading']['label'] for r in g),
                    covered=sum(r['reading']['covered'] for r in g),
                    same_covered=sum(r['reading']['covered'] and r['truth']==r['reading']['label'] for r in g),
                    reasons=dict(Counter(str(r['reading']['reason']) for r in g)))
    def outcomes(group):
        return {m:{v:counts([r for r in group if r['main'][m]==v]) for v in 'SRUX'}
                for m in group[0]['main']}
    u=[r for r in sample if r['truth']=='U']
    return dict(by_reference={t:per_class([r for r in sample if r['truth']==t]) for t in 'SRU'},
                without_rationale=outcomes(u))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['prepare','seal','verify'])
    arg=p.parse_args().action
    if arg=='prepare':
        print(len(prepare(True)[1]),'mixed abstracts')
    else:
        print(len(review(arg=='seal')),'verified abstract readings')
