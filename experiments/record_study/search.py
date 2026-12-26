"""Two content-only retrieval passes over every document in the fixed library."""
from argparse import ArgumentParser
from collections import defaultdict
import math
import numpy as np
from .core import RUN, OUT, N, code, key, keyed, locked, need, read, save, sha, stamp
from .cohort import SIZES, get
from .lexicon import grams, SEARCH
from .postings import SHARD, MASK, index, shard_path

RESULT = RUN / 'retrieval'
DEPTH = 40
RERANK = 14


def view(s):
    # The second search allows a useful counter-record to have a different value from the claim.
    return {word: (float(len(word)==2),
                   (0.20 if any(c.isdigit() for c in word) else 1.) * (1.35 if len(word)==3 else 1.))
            for word in grams(s)}


def take(score, ties, k):
    eligible = np.flatnonzero(score > 0)
    if len(eligible) > k:
        cutoff = np.partition(score[eligible], -k)[-k]
        eligible = eligible[score[eligible] >= cutoff]
    return eligible[np.lexsort((ties[eligible], -score[eligible]))[:k]]


def bm(tf, length, b):
    k = 1.15
    return (1.+k)*tf/(tf+k*(1.-b+b*length))


def word_idf(n, df):
    return math.log((n+1)/(df+.5))


def statistics(terms, paths):
    counts = np.zeros(len(terms), dtype='int64')
    total = size = 0
    for path in paths:
        with np.load(path, allow_pickle=False) as data:
            size += len(data['lengths'])
            total += int(data['lengths'].sum())
            counts += np.diff(data['offsets'])
    need(size == N and counts.max() <= N and counts.min() >= 0, 'Document frequencies out of range')
    return {t:int(n) for t,n in zip(terms,counts,strict=True)}, total/N


def tie(start, length):
    # Permutation mod 2^32, avoids always favouring the earliest row for exact ties.
    return (np.arange(start,start+length,dtype=np.uint64)*2654435761+1013904223) % (2**32)


def run(create):
    registered = index(False)
    paths = [shard_path(i) for i in range((N+SHARD-1)//SHARD)]
    terms = read(SEARCH/'terms.json')
    df, mean = statistics(terms, paths)
    positions = {w:i for i,w in enumerate(terms)}
    all_queries = []
    batches = {}
    for name in SIZES:
        rows, sample_sig = get(name)
        batches[name] = [v['id'] for v in rows]
        all_queries.extend(rows)
    keyed(all_queries)
    weights = {}
    for r in all_queries:
        weights[r['id']] = [(positions[w], word_idf(N,df[w])*a, word_idf(N,df[w])*b)
                            for w,(a,b) in sorted(view(r['text']).items()) if df[w]]
    ranks = {name:defaultdict(list) for name in ('literal','topic')}
    for j, path in enumerate(paths):
        start = SHARD*j
        with np.load(path, allow_pickle=False) as data:
            length, off, packed = data['lengths']/mean, data['offsets'], data['packed']
        ties = tie(start,len(length))
        for qid, words in weights.items():
            raw, topic = np.zeros((2,len(length)),dtype='float64')
            for term, left, right in words:
                items = packed[off[term]:off[term+1]]
                if not len(items):
                    continue
                doc = items >> 12
                tf = (items & MASK).astype('float64')
                lengths = length[doc]
                if left:
                    raw[doc] += left * bm(tf, lengths, .75)
                topic[doc] += right * bm(tf, lengths, .25)
            for scores, name in ((raw,'literal'), (topic,'topic')):
                ids = take(scores, ties, DEPTH)
                entries = ranks[name][qid]
                entries.extend(zip(scores[ids].tolist(),ties[ids].tolist(),(start+ids).tolist()))
                entries.sort(key=lambda r:(-r[0], r[1]))
                del entries[DEPTH:]
        del packed
        print('shards ranked',j+1,flush=True)
    spec = dict(index=registered, sample=sample_sig, code=code('search.py','postings.py','lexicon.py','cohort.py'),
                design=sha(OUT/'RETRIEVAL.md'),depth=DEPTH,rerank=RERANK,
                df=save(RESULT/'frequencies.json',df,create),avg=mean,sections={})
    for name, ids in batches.items():
        doc = {qid:{k:[[i,s] for s,_,i in order[qid]] for k,order in ranks.items()} for qid in ids}
        need(all(2 <= len(q[a]) <= DEPTH for q in doc.values() for a in ranks), 'Insufficient candidates')
        spec['sections'][name] = save(RESULT/name/'order.json', doc, create)
    print('search',stamp(RESULT/'search.lock.json',spec,create),flush=True)


def ranking(name):
    spec, sig = locked(RESULT/'search.lock.json')
    rows, sample_sig = get(name)
    path = RESULT/name/'order.json'
    need(spec['sample']==sample_sig and sha(path)==spec['sections'][name]
         and spec['design']==sha(OUT/'RETRIEVAL.md'), 'Altered search or input')
    ranks = read(path)
    need(list(ranks)==[r['id'] for r in rows], 'Ranking not aligned')
    return rows,ranks,sig


def candidates(block):
    return list(dict.fromkeys(i for v in ('literal','topic') for i,_ in block[v][:RERANK]))


if __name__ == '__main__':
    ap = ArgumentParser()
    ap.add_argument('action', choices=('create','verify'))
    run(ap.parse_args().action=='create')
