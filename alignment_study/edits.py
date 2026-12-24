"""Freeze the two public SummEdits domains. Never pass a seed, a sibling, or a tag to a model."""
import argparse
from collections import Counter, defaultdict
from difflib import SequenceMatcher
import re

from direct_study.boundary import bind, stamp
from direct_study.overlap import shingles
from . import news
from .shared import (F, T, PREP, RAW, inputs, order, packet, read, require, seal_inputs, sha)

REVISION = 'ce0c479aaf59259abb6b67e42248b2f49004b7d5'
DIGEST = '21e34593330020d02b7d92f4651fdcc550f7d79a2f899392f106fd816c215a89'
PHASE = 'edits_test'
DOMAINS = ('news', 'ectsum')
SOURCE = RAW/'summedits/summedits.json'
FILES = ['alignment_study/'+p+'.py' for p in ('edits', 'news', 'claims', 'shared')] + [
    'docs/ALIGNMENT_SUPPORT.md', 'direct_study/overlap.py', 'transfer_study/materials.py',
    'evidence_study/numeric_data.py']
WORD = re.compile(r"\d+(?:[,.]\d+)*|[^\W\d_]+(?:['’][^\W\d_]+)*", re.UNICODE)


def changes(original, text):
    before = [m[0].casefold() for m in WORD.finditer(original)]
    after = [m[0].casefold() for m in WORD.finditer(text)]
    blocks = [x for x in SequenceMatcher(None, before, after, autojunk=False).get_opcodes()
              if x[0] != 'equal']
    if not blocks:
        return 'no_word_change', []
    if len(blocks) > 1:
        return 'multiple', []
    kind, a, b, c, d = blocks[0]
    if not d-c:
        return 'removed', []
    if max(b-a, d-c) > 5:
        return 'long', []
    return kind, [c, d]


def independent(index, docs, articles, groups):
    flags = defaultdict(set)
    for k, a in articles.items():
        if index.evidence & shingles(a['source_info']):
            flags[groups[k]].add('shared10')
    for row in docs:
        flag = index.reason(row['summary'])
        if flag:
            flags[groups[order('article', row['doc'])]].add(flag)
    return flags


def historical():
    from .claims import index
    data = index()
    for name in ['claims_fit', 'claims_dev', 'claims_test', 'records_test', 'wording_test', 'focus_test',
                 'legacy_check', 'rescue_test']:
        for x in inputs(name):
            data.add(x['text'], snippets=[e['answer'] for e in x['evidence']])
    return data


def match(rows):
    groups = defaultdict(list)
    for z in rows:
        if z['unique'] and not z['seed']:
            groups[z['article']].append(z)
    for k, records in sorted(groups.items()):
        # Neither the edit position, the seed, nor the verdict is used to sample saliency cases.
        for x in sorted(records, key=lambda r: order('drop', r['doc']))[:8]:
            x['probe'] = True
        by = {t: sorted([x for x in records if x['label'] == t],
                        key=lambda r: order('within', r['doc'])) for t in (T, F)}
        for a, b in zip(by[T], by[F]):
            a['pair'] = b['pair'] = order('partners', a['doc'], b['doc'])[:16]


def build(rows, index):
    overview, lookup, aliases = {}, defaultdict(list), {}
    articles, responses = {}, defaultdict(list)
    for i, entry in enumerate(rows):
        original = entry['doc']
        article = order('article', original)
        articles[article] = dict(source_info=original)
        responses[article].append(dict(response=entry['summary']))
        require(entry['label'] in (0, 1) and entry['id'] not in aliases, 'Malformed source row')
        doc = packet(entry['summary'], news.paragraphs(original))
        prior = overview.setdefault(doc['id'], doc)
        require(prior == doc, 'Input collision')
        aliases[entry['id']] = doc['id']
        lookup[doc['id']].append(i)
    groups, mergers = news.components(articles, responses)
    flags = independent(index, rows, articles, groups)
    output = []
    for i, entry in enumerate(rows):
        article = order('article', entry['doc'])
        doc = aliases[entry['id']]
        duplicates = lookup[doc]
        values = [rows[j] for j in duplicates]
        conflict = len({s['label'] for s in values}) > 1
        require(len({s['seed_summary'] for s in values}) == len({s['domain'] for s in values}) == 1,
                'Mismatched seed or domain')
        v = dict(id=order('entry', entry['id']), doc=doc, article=article, group=groups[article],
                 overlap=sorted(flags[groups[article]]), label=T if entry['label'] else F,
                 unique=i == duplicates[0] and not conflict, ambiguous=conflict,
                 seed=entry['summary'] == entry['seed_summary'], domain=entry['domain'],
                 types=sorted(set(t for s in values for t in s['edit_types'])),
                 digits=bool(re.search(r'\d', entry['summary'])), probe=False, pair=None, upstream=entry['id'])
        output.append(v)
    match(output)
    for k in articles:
        seeds = [r for r in output if r['article'] == k and r['seed'] and r['unique']]
        require(len(seeds) == 1 and seeds[0]['label'] == T, 'Need one positive seed per article')
    return ([overview[k] for k in sorted(overview)], sorted(output, key=lambda r: r['id']), mergers)


def make(create=False):
    require(sha(SOURCE) == DIGEST, 'Use the pinned SummEdits research snapshot')
    raw = read(SOURCE)
    rows = [x for x in raw if x['domain'] in DOMAINS]
    require(len(raw) == 6348 and Counter(x['domain'] for x in rows) == {'news': 819, 'ectsum': 668},
            'Wrong domains')
    data, clean, mergers = build(rows, historical())
    require(len(data) == 1472 and len({x['id'] for x in clean}) == len(rows), 'Unexpected input count')
    counts = {}
    for domain in DOMAINS:
        d = [r for r in clean if r['domain'] == domain]
        main = [r for r in d if r['pair']]
        counts[domain] = dict(all=len(d), unique=sum(x['unique'] for x in d),
                              seed=sum(x['seed'] and x['unique'] for x in d),
                              articles=len({x['article'] for x in d}), groups=len({x['group'] for x in d}),
                              paired=len(main), paired_isolated=sum(not x['overlap'] for x in main),
                              probes=sum(x['probe'] for x in d), ambiguous=sum(x['ambiguous'] for x in d))
    print(counts, flush=True)
    digest = seal_inputs(PHASE, data, dict(rows=clean), create)
    return stamp(PREP/'edits.lock.json', dict(sources=bind(FILES), stages={PHASE: digest},
                 release=REVISION, raw=DIGEST, counts=counts, merges=mergers), create)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--create', action='store_true')
    print(make(p.parse_args().create))
