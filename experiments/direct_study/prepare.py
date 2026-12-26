"""Construct once. A dry run prints only aggregate yield. No prediction access here."""
import argparse
from collections import Counter, defaultdict
from itertools import chain

from direct_study.cohorts import cohorts
from direct_study.common import DATA, F, T, ROOT, check_packet, digest, object_sha, put, require, sha
from direct_study.external import liar, quantemp
from direct_study.fetch import authors
from direct_study.overlap import Index

SPEC = ('common', 'prepare', 'external', 'cohorts', 'overlap', 'fetch')


def priority(x):
    return digest('rank/' + x['code'])


def unique(rows, index, log, name):
    counter = log.setdefault(name + '_dedup', Counter())
    selected = []
    for rec in sorted(rows, key=priority):
        duplicate = index.inspect(rec)
        if duplicate:
            counter[duplicate] += 1
            continue
        index.include(rec)
        selected.append(rec)
        counter[rec['label']] += 1
    return selected


def balanced(records, n, *, unit=2):
    groups = [[r for r in records if r['label'] == label] for label in (T, F)]
    take = (min(n, 2 * min(map(len, groups))) // unit) * unit // 2
    require(take > 0, 'No balanced sample')
    selected = [item for group in groups for item in group[:take]]
    rest = sorted([item for group in groups for item in group[take:]], key=priority)
    return selected, rest


def package(groups):
    """Store neutral IDs only. Panel IDs and all benchmark metadata stay in the key."""
    rows, key, strata = [], [], defaultdict(Counter)
    for name, group in groups.items():
        for r in group:
            sid = 'ND-' + digest('handle/' + r['code'])[:16]
            row = dict(id=sid, text=r['text'], context=r['context'], evidence=r['evidence'])
            check_packet(row)
            rows.append(row)
            key.append(dict(id=sid, panel=name, verdict=r['label'], source_code=r['code'],
                            input_sha256=object_sha(row), **r['extra']))
            strata[name][r['label']] += 1
    rows.sort(key=lambda r: digest('shuffle/' + r['id']))
    key.sort(key=lambda r: r['id'])
    ids = [x['id'] for x in rows]
    require(len(ids) == len(set(ids)), 'Nonunique packet IDs')
    entry = dict(n=len(rows), strata=dict(strata), inputs=object_sha(rows), answers=object_sha(key),
                 order=object_sha(ids))
    return rows, key, entry


def sample_for_review(key):
    # Draw before inference, independent of model verdict, abstention or correctness.
    draws = []
    for panel, n in [('liar', 30), ('av_risk', 20), ('quantemp', 10)]:
        for label in ([F] if panel == 'av_risk' else [T, F]):
            valid = [r['id'] for r in key if r['panel'] == panel and r['verdict'] == label]
            require(len(valid) >= n, 'Insufficient review cases')
            draws.extend(sorted(valid, key=lambda x: digest('review/' + x))[:n])
    return sorted(draws, key=lambda x: digest('mix/' + x))


def build(write=False, directory=DATA):
    original = authors()
    summary = {}
    former, supplement, neg, index = cohorts(summary)
    clean_neg = unique(neg, Index(), summary, 'av_negative')
    require(len(clean_neg) >= 180, 'Review negative budget before launch')
    added, _ = balanced(supplement, 120)
    train, held = liar(original, index, summary)
    # Prefer official test/validation over training when closely related candidates conflict.
    held = unique(held, index, summary, 'liar_held')
    train = unique(train, index, summary, 'liar_train')
    primary, _ = balanced(held, 500, unit=20)
    development, train = balanced(train, 320)
    fitting, train = balanced(train, 900)
    locked, _ = balanced(train, 500, unit=20)
    stress = unique(quantemp(index, summary), index, summary, 'quantemp')
    challenge, _ = balanced(stress, 200, unit=20)
    groups = dict(
        fit=dict(av=former['fit']+added, liar=fitting),
        dev=dict(av=former['dev'], liar=development),
        bridge=dict(av=former['history']),
        independent=dict(liar=primary, av_risk=clean_neg[:180], quantemp=challenge),
        reserve=dict(liar=locked, av_risk=clean_neg[180:]),
    )
    manifest = dict(schema=1, selection=summary, stages={},
                    files={name: sha(ROOT/'direct_study'/name) for name in
                           ['sources.json'] + [f'{k}.py' for k in SPEC]})
    staged, all_ids = {}, set()
    for stage, subset in groups.items():
        rows, key, entry = package(subset)
        codes = {r['source_code'] for r in key}
        require(len(codes) == len(rows) and not all_ids.intersection(codes), 'Duplicate source')
        all_ids.update(codes)
        staged[stage] = rows, key
        manifest['stages'][stage] = entry
        print(stage, entry['n'], {k: dict(v) for k, v in entry['strata'].items()}, flush=True)
    # A separate pass in evaluation order tests the same overlap invariant in both directions.
    verify_disjoint(groups)
    review = sample_for_review(staged['independent'][1])
    manifest['review'] = dict(n=len(review), ids=object_sha(review))
    if write:
        for stage, (rows, key) in staged.items():
            for suffix, payload in [('inputs', rows), ('answers', key)]:
                require(put(directory / f'{stage}.{suffix}.json', payload) ==
                        manifest['stages'][stage][suffix], 'Noncanonical JSON')
        put(directory/'review.ids.json', review)
        put(directory/'manifest.json', manifest)
    return manifest


def verify_disjoint(groups):
    ix = Index()
    for name in ('fit', 'dev', 'bridge', 'independent', 'reserve'):
        for rec in chain.from_iterable(groups[name].values()):
            if name in ('independent', 'reserve'):
                require(not ix.inspect(rec), 'Untouched panel overlaps an earlier event proxy')
            ix.include(rec)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--write', action='store_true')
    args = cli.parse_args()
    print('manifest', object_sha(build(args.write)))
