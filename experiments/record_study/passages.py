"""Choose continuous original character spans without using reference or metadata."""
from argparse import ArgumentParser
from collections import defaultdict
from functools import lru_cache
import re
import unicodedata
from .core import (N, RUN, OUT, code, dependency, ident, key, locked, need, read, save, sha,
                   stamp, visit)
from .cohort import SIZES
from .search import RESULT, candidates, ranking, view, word_idf
from .lexicon import canonical, grams

BUDGET = 300
BOUNDARY = re.compile(r'[。！？\n；]')


@lru_cache(maxsize=4096)
def anchors(text):
    dependency()
    import ahocorasick
    machine = ahocorasick.Automaton()
    for w, (_, weight) in sorted(view(text).items()):
        machine.add_word(w, (w, weight))
    machine.make_automaton()
    return machine


def strip_control(s):
    # Do not shift any offsets. Wide punctuation and letters map one-to-one.
    return s.translate(WIDE)


WIDE = {i: i-65248 for i in range(65281, 65375)}
WIDE.update({ord(x):ord(x.lower()) for x in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'})
WIDE.update({ord(x)+65248:ord(x.lower()) for x in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'})


def candidate_windows(doc):
    n = len(doc)
    if n <= BUDGET:
        return [(0,n)]
    starts = {0, n-BUDGET}
    cuts = [m.end() for m in BOUNDARY.finditer(doc)]
    j = 0
    for a in range(100,n-BUDGET,100):
        while j < len(cuts) and cuts[j] < a-32:
            j += 1
        start = cuts[j] if j < len(cuts) and cuts[j]<=a+32 else a
        starts.add(min(start,n-BUDGET))
    return [(a,a+BUDGET) for a in sorted(starts)]


def best(text, doc, freq):
    windows = candidate_windows(doc)
    scores = [0.]*len(windows)
    if len(windows)>1:
        weights = {}
        last = {}
        left = right = 0
        for end, (word, factor) in anchors(text).iter(strip_control(doc)):
            a = end-len(word)+1
            while left < len(windows) and end >= windows[left][1]:
                left += 1
            while right < len(windows) and windows[right][0] <= a:
                right += 1
            # The next match can start one character earlier when its token is longer.
            bound = right - int(right>0 and windows[right-1][0]>a)
            if word not in weights:
                weights[word] = factor * word_idf(N, freq.get(word, 0))
            for j in range(max(left,last.get(word,0)), bound):
                scores[j] += weights[word]
            last[word] = max(bound,last.get(word,0))
    winner = max(range(len(scores)),key=lambda j:(round(scores[j],8), -j))
    a,b = windows[winner]
    chunk = doc[a:b]
    if not chunk.strip():
        m = re.search(r'\S',doc)
        if not m:
            return None
        a = m.start()
        chunk = doc[a:a+BUDGET]
    a += len(chunk)-len(chunk.lstrip())
    s = chunk.strip()
    need(s and doc[a:a+len(s)]==s and len(s)<=BUDGET, 'Bad source coordinates')
    return dict(start=a, end=a+len(s), text=s)


def coverage(text, excerpt):
    q, w = grams(text,(2,)), grams(excerpt,(2,))
    return len(q & w)/max(1,len(q))


def novelty(a,b):
    # Symmetric overlap coefficient removes most repeated body copies, including shorter ones.
    if a==b:
        return 0.
    x,y = grams(a,(3,)),grams(b,(3,))
    return 1. - len(x&y)/max(1,min(len(x),len(y)))


def pick_two(order, data):
    need(len(order)>=2 and len(set(order))==len(order), 'Not enough candidate articles')
    first = order[0]
    for limit in (.35,.08,0.):
        for i in order[1:]:
            if novelty(data[first]['text'], data[i]['text']) >= limit:
                return [first,i]
    raise ValueError('No second passage')


def windowed(create):
    from grounding_study.worker import local_core
    from retrieval_study.judge import running
    bydoc = defaultdict(list)
    queries, ranks, allrows = {}, {}, {}
    for name in SIZES:
        rows, ranks[name], sig = ranking(name)
        allrows[name] = rows
        for x in rows:
            qid = x['id']
            queries[qid] = x['text']
            for d in candidates(ranks[name][qid]):
                bydoc[d].append(qid)
    freq = read(RESULT/'frequencies.json')
    need(sha(RESULT/'frequencies.json')==locked(RESULT/'search.lock.json')[0]['df'], 'DF drift')
    segments = defaultdict(dict)
    covered = set()
    print('source records to visit',len(bydoc), flush=True)
    with running(), local_core():
        for ix, _, raw, _ in visit(bydoc):
            need(ix not in covered, 'Repeated document')
            covered.add(ix)
            for qid in bydoc[ix]:
                entry = best(queries[qid], raw, freq)
                if entry:
                    segments[qid][ix] = dict(doc=ix, **entry)
            if len(covered)%5000==0:
                print('records visited',len(covered),flush=True)
    need(covered==set(bydoc), 'Missing physical source row')
    proofs = {}
    for name, rows in allrows.items():
        items = []
        for r in rows:
            qid = r['id']
            ranking0 = ranks[name][qid]
            lookup = segments[qid]
            order = [d for d in candidates(ranking0) if d in lookup]
            need(len(order)>=2, 'Fewer than two usable documents')
            initial = [d for d,_ in ranking0['literal'] if d in lookup]
            pair = pick_two(initial,lookup)
            items.append(dict(**r, literal=pair, passages=[lookup[i] for i in order]))
        proofs[name] = dict(data=save(RESULT/name/'spans.json',items,create),n=len(items),
                           fragments=sum(len(x['passages']) for x in items))
        print(name,proofs[name]['fragments'],flush=True)
    print('span receipt',stamp(RESULT/'spans.lock.json',dict(search=sig, parts=proofs,
          code=code('passages.py','lexicon.py','cohort.py','search.py'),
          max_chars=BUDGET, documents=len(covered)),create),flush=True)


def spans(name):
    x, sig = locked(RESULT/'spans.lock.json')
    rows, ranks, search = ranking(name)
    p = RESULT/name/'spans.json'
    need(x['search']==search and sha(p)==x['parts'][name]['data'], 'Wrong evidence selection')
    selected = read(p)
    for v, q in zip(selected, rows, strict=True):
        need(q['id']==v['id'] and q['text']==v['text'] and
             set(v)=={'id','text','literal','passages'}, 'Claim or metadata drift')
        for z in v['passages']:
            need(set(z)=={'doc','start','end','text'} and 0<len(z['text'])==z['end']-z['start']<=BUDGET,
                 'Malformed span or metadata field')
    return selected, sig


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('action', choices=('create','verify'))
    windowed(parser.parse_args().action=='create')
