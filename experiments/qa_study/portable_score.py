"""Offline point counts for the local historical evaluation kit. Standard library only."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

T,F,U = 'SUPPORTED','REFUTED','NOT_ENOUGH_INFO'
NEWS = {'liar':(190,190),'av_risk':(0,180),'quantemp':(100,100),
        'time':(190,190),'risk':(0,400),'main':(67,67),'extra':(0,145)}
PAIRS = {'reversal':(200,F),'absence':(100,U)}


def ensure(ok,reason):
    if not ok:
        raise ValueError(reason)


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def index(rows):
    ensure(isinstance(rows,list) and rows and all(isinstance(r,dict) and
           isinstance(r.get('id'),str) and r['id'].strip() for r in rows),'Expected rows with ID')
    result = {r['id']:r for r in rows}
    ensure(len(result)==len(rows),'Duplicate IDs')
    return result


def digest(row):
    data = (json.dumps(row,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode('utf-8')
    return sha256(data).hexdigest()


def check(ip,key,kind):
    docs,labels = index(ip),index(key)
    ensure(kind in ('news','controls') and docs.keys()==labels.keys(),'Key does not match inputs')
    counts,pairs = defaultdict(Counter),defaultdict(list)
    for sid,r in docs.items():
        k = labels[sid]
        ensure(set(r)=={'id','text','context','evidence'} and k['packet']==digest(r),'Packet drift')
        panel = k['panel']
        counts[panel][k['verdict']] += 1
        if kind=='controls':
            ensure(k['event'],'Missing event')
            pairs[panel,k['event']].append(sid)
    if kind=='news':
        ensure(counts=={p:Counter({T:t,F:f}) for p,(t,f) in NEWS.items()},'Incorrect news groups')
        ensure(len({' '.join(r['text'].casefold().split()) for r in ip})==len(ip),'Repeated news text')
    else:
        ensure(Counter(p for p,e in pairs)=={p:n for p,(n,v) in PAIRS.items()},'Missing pairs')
        for (p,_),ids in pairs.items():
            ensure(len(ids)==2 and {labels[i]['verdict'] for i in ids}=={T,PAIRS[p][1]},
                   'Wrong side of pair')
            a,b = (docs[i] for i in ids)
            ensure(a['text']==b['text'] and a['evidence']!=b['evidence'],'Mismatched pair')
    return labels


def counts(rows,guesses):
    n = len(rows)
    by = Counter((r['verdict'],guesses[r['id']]) for r in rows)
    pos = sum(r['verdict']==T for r in rows)
    neg = n-pos
    result = dict(n=n,refuted=neg,strict=by[F,T],missed=neg-by[F,F],
                  abstain=sum(v for (_,p),v in by.items() if p==U),
                  invalid=sum(v for (_,p),v in by.items() if p is None))
    if pos:
        correct = by[T,T]+by[F,F]
        result.update(supported=pos,correct=correct,accuracy=correct/n,fp=by[T,F])
    return result


def evaluate(key,rows,field,kind):
    labels,submitted = index(key),index(rows)
    ensure(field!='id' and submitted.keys()==labels.keys() and
           all(field in r for r in rows),'Require one explicit response per ID')
    g = {k:(r[field] if r[field] in (T,F,U) else None) for k,r in submitted.items()}
    by = defaultdict(list)
    for r in key:
        by[r['panel']].append(r)
    if kind=='news':
        return {p:counts(by[p],g) for p in NEWS}
    ensure(kind=='controls','Unknown group')
    result = {}
    for p in PAIRS:
        ok = defaultdict(list)
        for r in by[p]:
            ok[r['event']].append(g[r['id']]==r['verdict'])
        result[p] = dict(pairs=len(ok),both_correct=sum(all(v) for v in ok.values()),
                         neither_correct=sum(not any(v) for v in ok.values()))
    return result


def verify(folder):
    hashes = load(folder/'manifest.json')['files']
    required = {'news.json','controls.json','scoring/news.json','scoring/controls.json','score.py'}
    ensure(required<=set(hashes),'Incomplete receipt')
    for name,expected in hashes.items():
        path = (folder/name).resolve()
        ensure(path.is_relative_to(folder.resolve()) and sha256(path.read_bytes()).hexdigest()==expected,
               'Changed file '+name)
    labels = {kind:check(load(folder/(kind+'.json')),load(folder/'scoring'/(kind+'.json')),kind)
              for kind in ('news','controls')}
    ensure(labels['news'].keys().isdisjoint(labels['controls']),'Overlapping IDs')
    return labels


if __name__=='__main__':
    parser = ArgumentParser()
    parser.add_argument('kind',choices=['verify','news','controls'])
    parser.add_argument('--predictions',type=Path)
    parser.add_argument('--field',default='verdict')
    args = parser.parse_args()
    allkeys = verify(Path(__file__).resolve().parent)
    if args.kind=='verify':
        print('Verified', {k:len(v) for k,v in allkeys.items()})
    else:
        if not args.predictions:
            parser.error('Specify --predictions')
        blob = load(args.predictions)
        rows = blob['predictions'] if isinstance(blob,dict) else blob
        print(json.dumps(evaluate(list(allkeys[args.kind].values()),rows,args.field,args.kind),indent=2))
