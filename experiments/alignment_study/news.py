"""Preserve all official news test cases. Split by related article, never by summary."""
import argparse
from collections import Counter, defaultdict
import json
import re

from direct_study.boundary import bind, stamp
from direct_study.overlap import terms, shingles, words
from .shared import (T, F, U, RAW, PREP, require, read, sha, packet, order, seal_inputs)

VERSION = 'c103204b9ce28d6bbad859304bf30de72b8ed8fe'
HASH = {
    'source_info': '0dffc26ea9f3c1c3d7c7e8336b56ef1646e3cec876edffcca3c9c624d12d578b',
    'response': 'e4c2e4ac24fff676d8984cc61c35d791612fadc58015335d97dd632375e18073',
}
FILES = ['alignment_study/' + f + '.py' for f in ['shared', 'news']] + [
    'docs/ALIGNMENT_NEWS.md', 'direct_study/overlap.py', 'evidence_study/numeric_data.py']
LABELS = {'Evident Conflict': F, 'Subtle Conflict': F,
          'Evident Baseless Info': U, 'Subtle Baseless Info': U}


def raw(name):
    path = RAW / 'rag/dataset' / (name + '.jsonl')
    require(sha(path) == HASH[name], 'Different benchmark version')
    with path.open(encoding='utf8') as file:
        for line in file:
            yield json.loads(line)


def paragraphs(text, target=165):
    """Word budget per passage; no missing punctuation/content even in long articles."""
    spans = list(re.finditer(r'\S+', text))
    chunks = []
    i = 0
    while i < len(spans):
        j = min(i + target, len(spans))
        if j < len(spans):
            for k in range(j - 1, i + target // 2, -1):
                if re.search(r'''[.?!]["')”’]*$''', spans[k][0]):
                    j = k + 1
                    break
        chunks.append(text[spans[i].start():spans[j - 1].end()])
        i = j
    require(' '.join(text.split()) == ' '.join(' '.join(chunks).split()), 'Loss at evidence boundary')
    return chunks


def annotate(row):
    spans = []
    for x in row['labels']:
        i, j = x['start'], x['end']
        require(0 <= i < j <= len(row['response']) and row['response'][i:j] == x['text'],
                'Gold text offset mismatch')
        spans.append(dict(lo=i, hi=j, kind=LABELS[x['label_type']], implicit=x['implicit_true'],
                          subtle=x['label_type'].startswith('Subtle')))
    label = F if any(p['kind'] == F for p in spans) else (U if spans else T)
    return label, spans


def components(articles, summaries):
    """Join article IDs for shared 10-grams, repeated summaries or close article vocabulary."""
    ids = sorted(articles)
    roots = dict(zip(ids, ids))
    signatures = {}
    content = {}
    counts = Counter()

    def root(k):
        while k != roots[k]:
            roots[k] = roots[roots[k]]
            k = roots[k]
        return k

    def join(a, b, why):
        l, r = sorted((root(a), root(b)))
        if l != r:
            roots[r] = l
            counts[why] += 1

    for k in ids:
        text = articles[k]['source_info']
        for sig in [*sorted(shingles(text)), *(('summary', *words(s['response'])) for s in summaries[k])]:
            join(k, signatures.setdefault(sig, k), 'verbatim')
        v = terms(text)
        for other, w in content.items():
            common = len(v & w)
            if common >= 12 and (100 * common >= 32 * (len(v) + len(w) - common)
                                 or 5 * common >= 3 * min(len(v), len(w))):
                join(k, other, 'similar')
        content[k] = v
    return {k: root(k) for k in ids}, dict(counts)


def history():
    from evidence_study import numeric_data
    from retrieval_study.core import RUN as older
    ix = numeric_data.prior()
    for split in ['fit', 'dev', 'new']:
        for s in numeric_data.get_rows(split):
            ix.add(s['text'], snippets=[x['answer'] for x in s['evidence']])
    for x in read(older / 'prepared/climate.json'):
        ix.add(x['text'])
    for text in read(older / 'prepared/climate.pool.json'):
        ix.evidence.update(shingles(text))
    return ix


def overlap(articles, groups, responses):
    # Short incidental containment in a hundred-word summary is not a shared event by itself.
    ix = history()
    flags = defaultdict(set)
    postings = defaultdict(list)
    for tokens in sorted(ix.texts):
        vs = frozenset(tokens)
        if len(vs) >= 8:
            for w in vs:
                postings[w].append(vs)
    for k, a in articles.items():
        g = groups[k]
        if ix.evidence.intersection(shingles(a['source_info'])):
            flags[g].add('shared10')
        for resp in responses[k]:
            seq = tuple(words(resp['response']))
            if seq in ix.texts:
                flags[g].add('same')
            # Jaccard 0.4 over all normalized words, including function words.
            vs = frozenset(seq)
            common = Counter(x for w in vs for x in postings[w] if 5 * len(x) >= 2 * len(vs))
            if any(5 * n >= 2 * (len(vs) + len(x) - n) for x, n in common.items()):
                flags[g].add('near')
    return flags


def allocate(groups, source_split, flags):
    test = {groups[k] for k in groups if source_split[k] == 'test'}
    parts = {}
    for g in set(groups.values()):
        if g in test or flags.get(g):
            continue
        v = int(order('role', g)[:8], 16) % 100
        parts[g] = 'fit' if v < 72 else 'dev' if v < 87 else 'reserve'
    return {k: ('test' if source_split[k] == 'test' else parts.get(g, 'excluded'))
            for k, g in groups.items()}


def match(rows):
    """Keep every conflict. Pair same article first, then same news collection, without replacement."""
    by = {r['id']: r for r in rows if r['label'] == T}
    pair = {}
    missing = []
    for x in sorted((r for r in rows if r['label'] == F), key=lambda r: order('negative', r['id'])):
        same = [r for r in by.values() if r['article'] == x['article']]
        if same:
            y = min(same, key=lambda r: order('within', r['id']))
            pair[x['id']] = by.pop(y['id'])['id']
        else:
            missing.append(x)
    for x in missing:
        y = min(by.values(), key=lambda r: (r['collection'] != x['collection'],
                                              order('rest', r['id'])))
        pair[x['id']] = by.pop(y['id'])['id']
    return pair


def make(create=False):
    src = {x['source_id']: x for x in raw('source_info') if x['task_type'] == 'Summary'}
    responses = defaultdict(list)
    labels = {}
    for x in raw('response'):
        if x['source_id'] in src:
            responses[x['source_id']].append(x)
            labels[x['id']] = annotate(x)
    splits = {k: {x['split'] for x in rows} for k, rows in responses.items()}
    require(len(src) == 943 and len(labels) == 5658 and all(len(v) == 1 for v in splits.values())
            and all(len(r) == 6 for r in responses.values()), 'Unexpected split or response count')
    groups, merges = components(src, responses)
    seen = overlap(src, groups, responses)
    allocation = allocate(groups, {k: next(iter(v)) for k, v in splits.items()}, seen)
    corpus = defaultdict(dict)
    meta = defaultdict(list)
    kept = Counter()
    for k, a in src.items():
        phase = allocation[k]
        kept[phase] += 1
        if phase == 'excluded':
            continue
        for x in responses[k]:
            if x['quality'] != 'good':
                require(phase != 'test', 'Do not exclude official test cases')
                continue
            item = packet(x['response'], paragraphs(a['source_info']))
            doc = item['id']
            require(item == corpus[phase].setdefault(doc, item), 'Packet collision')
            label, spans = labels[x['id']]
            meta[phase].append(dict(id=x['id'], doc=doc, article=k, group=groups[k],
                                    collection=a['source'], model=x['model'], label=label, spans=spans,
                                    overlap=sorted(seen.get(groups[k], ()))))
    phases = ['fit', 'dev', 'reserve', 'test']
    require(len(meta['test']) == 900, 'Test omissions')
    require(sum(len(corpus[p]) for p in phases) == len(set().union(*corpus.values())), 'Shared inputs')
    require(sum(len({r['group'] for r in meta[p]}) for p in phases) ==
            len({r['group'] for p in phases for r in meta[p]}), 'Cross-split article')
    stages = {}
    for p in phases:
        items = [corpus[p][d] for d in sorted(corpus[p])]
        rows = sorted(meta[p], key=lambda r: order('order', r['id']))
        m = match(rows)
        stages['news_' + p] = seal_inputs('news_' + p, items, dict(rows=rows, pairs=m), create)
        print(p, len(items), len(rows), len({r['group'] for r in rows}),
              Counter(r['label'] for r in rows), 'possible overlaps', sum(bool(x['overlap']) for x in rows))
    print('articles', kept, 'merges', merges)
    return stamp(PREP / 'news.lock.json', dict(source=VERSION, raw=HASH, stages=stages, sources=bind(FILES),
                                              articles=dict(kept), merges=merges), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(make(cli.parse_args().create))
