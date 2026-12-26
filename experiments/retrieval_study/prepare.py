"""Freeze two text-only search tasks and separate their reference keys."""
import argparse
from collections import Counter
import json
import re

from direct_study.common import F, T, U, put, read, require, sha
from direct_study.external import clean, cue, statement_reason
from direct_study.overlap import Index, shingles
from evidence_study import numeric_data as q
from .core import DATA, OUT, PREP, SOURCES, code, lock, token, verify_files

LABEL = {'SUPPORTS': T, 'REFUTES': F, 'NOT_ENOUGH_INFO': U}
DISALLOW = re.compile(
    r'fact[\W_]*check|fact[\W_]*file|\b(?:politifact|snopes|fullfact|truthorfiction|'
    r'factly|checkyourfact|lead stories|afp factuel|real or fake|myth busters?|'
    r'no evidence (?:for|to|that)|this is (?:an? )?(?:scam|myth)|deepfake|'
    r'we (?:found|investigated|verified|reviewed|looked into)|viral (?:claim|post|message)|'
    r'(?:claim|rumor|rumour) (?:says|states|that)|'
    r'ignore (?:all|the|prior|previous)|system prompt|disregard (?:the|previous))\b|'
    r'<\||\|>|[\x00-\x1f]|\[/?(?:INST|SYS)\]', re.I)
FILES = ['quantity.json', 'climate.json', 'quantity.pool.json', 'climate.pool.json',
         'climate.map.json', 'climate.key.json', 'counts.json']


def filter_doc(text, past):
    if not 5 <= len(text.split()) <= 120 or len(text) > 750:
        return 'length'
    if cue(text) or DISALLOW.search(text):
        return 'cue'
    if past.evidence.intersection(shingles(text)):
        return 'historic_passage'
    return None


def pool(texts, past):
    """Keep one representative per cleaned string; preserve distinctions in numbers."""
    counts = Counter()
    docs, ids = [], {}
    for raw in texts:
        counts['seen'] += 1
        text = clean(raw)
        key = text
        if key in ids:
            counts['duplicate'] += 1
            continue
        flag = filter_doc(text, past)
        if flag:
            counts[flag] += 1
            continue
        counts['kept'] += 1
        ids[key] = len(docs)
        docs.append(text)
    require(counts['seen'] == sum(counts.values()) - counts['seen'], 'Pool audit failed')
    return docs, ids, counts


def quantity(past):
    a, b = (read(DATA / name) for name in list(SOURCES)[:2])
    require(len(a) == 426740 and len(b) == 423320 and all(a[k] == v for k, v in b.items()),
            'English corpus does not extend unified')
    stats = dict(english=len(a), unified=len(b), intersection=len(set(a.values()) & set(b.values())),
                 distinct=len(set(a.values())))
    del b
    docs, ids, stats['screen'] = pool(a.values(), past)
    rows = q.get_rows('new')
    require(len(rows) == len({r['id'] for r in rows}) == 700, 'Unexpected regression cohort')
    stats['original_answers'] = sum(len(r['evidence']) for r in rows)
    stats['matched_to_screened_pool'] = sum(
        clean(e['answer']) in ids for r in rows for e in r['evidence'])
    return docs, rows, stats


def climate(past):
    records = [json.loads(s) for s in (DATA / 'climate-fever-dataset-r1.jsonl').read_bytes().splitlines()
               if s.strip()]
    require(len(records) == len({x['claim_id'] for x in records}) == 1535 and
            all(len(x['evidences']) == 5 for x in records), 'Climate release changed')
    values = sorted(set(e['evidence'] for r in records for e in r['evidences']))
    docs, ids, screen = pool(values, past)
    tally = Counter()
    candidates = []
    for i, x in sorted(enumerate(records), key=lambda pair: token('select', pair[1]['claim_id'])):
        s = clean(x['claim'])
        reason = ('examples' if i < 20 else 'disputed' if x['claim_label'] not in LABEL
                  else statement_reason(s) or ('unsafe' if DISALLOW.search(s)
                  else past.reason(s, snippets=[e['evidence'] for e in x['evidences']])))
        if reason:
            tally[reason] += 1
        else:
            candidates.append((s, x))

    fresh = Index()
    keep = {k: [] for k in LABEL.values()}
    for s, x in candidates:
        if fresh.reason(s):
            tally['within_climate'] += 1
            continue
        fresh.add(s)
        keep[LABEL[x['claim_label']]].append((s, x))
    n = min(200, len(keep[T]), len(keep[F]))
    require(n >= 150 and len(keep[U]) >= 160, 'Insufficient data')
    selected = keep[T][:n] + keep[F][:n] + keep[U][:160]
    selected.sort(key=lambda z: token('order', z[1]['claim_id']))
    rows, mapping, key = [], {}, {}
    for s, x in selected:
        sid = 'V-' + token('query', x['claim_id'])
        rows.append(dict(id=sid, text=s))
        refs = []
        for e in x['evidences']:
            label = LABEL[e['evidence_label']]
            # Only the exact original sentence can serve as an annotated hit.
            pos = ids.get(clean(e['evidence']))
            votes = [v for v in e['votes'] if v in LABEL]
            refs.append(dict(pos=pos, source=token('article', e['article']), verdict=label,
                             votes=len(votes), matching=votes.count(e['evidence_label'])))
        y = LABEL[x['claim_label']]
        require(set(e['verdict'] for e in refs) <= {y, U} and y in {e['verdict'] for e in refs},
                'Noncanonical aggregate label')
        key[sid] = dict(truth=y, publisher=refs[0]['source'], references=refs)
        mapping[sid] = sorted({e['pos'] for e in refs if e['pos'] is not None})
        require(all(len({e['verdict'] for e in refs if e['pos'] == pos}) == 1
                    for pos in mapping[sid]), 'Duplicate with ambiguous verdict')
    stats = dict(raw=len(records), screen=screen, rejected=tally,
                 available={k: len(v) for k, v in keep.items()},
                 selected=Counter(x['truth'] for x in key.values()))
    require(len(selected) == len(key) and sum(tally.values()) + sum(map(len, keep.values())) == 1535,
            'Climate sampling error')
    return docs, rows, mapping, key, stats


def spec():
    return dict(code=code('prepare'), earlier=q.manifest()['code'], sources=SOURCES,
                prior=sha(q.DATA / 'manifest.json'))


def verify():
    return lock(PREP, spec(), FILES)


def freeze(create):
    verify_files(SOURCES)
    historical = q.prior()  # deterministic exclusion only, never a model input
    items, rows, qs = quantity(historical)
    objects = {'quantity.pool.json': items, 'quantity.json': rows}
    for name in ('fit', 'dev', 'new'):
        for row in q.get_rows(name):
            historical.add(row['text'], snippets=[a['answer'] for a in row['evidence']])
    pool_cf, rows_cf, mapping, key, cs = climate(historical)
    stats = dict(quantity=qs, climate=cs)
    objects.update({'climate.pool.json': pool_cf, 'climate.json': rows_cf,
                    'climate.map.json': mapping, 'climate.key.json': key, 'counts.json': stats})
    for filename, obj in objects.items():
        if create:
            put(PREP / filename, obj)
        require(read(PREP / filename) == obj, 'Changed: ' + filename)
    sig = lock(PREP, spec(), FILES, create)
    info = dict(inputs=sig, stats=stats, **spec())
    if create:
        put(OUT / 'cohort.json', info)
    require(read(OUT / 'cohort.json') == info, 'Cohort changed')
    return stats


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(json.dumps(freeze(cli.parse_args().create), indent=2))
