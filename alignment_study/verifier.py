"""General-domain transfer, evidence role checks and separate ungrounded comparators."""
import argparse
from collections import defaultdict

import numpy as np

from direct_study.boundary import bind, stamp
from direct_study.learner import train, predict
from direct_study.overlap import terms
from evidence_study import measure
from .compare import select, execute as compare
from .roles import DIR, FILES as ROLE_FILES, VIEWS, execute
from .shared import PREP, T, F, U, key, check, sha, read, require, object_sha

CODE = ROLE_FILES + ['alignment_study/verifier.py', 'alignment_study/compare.py', 'direct_study/learner.py',
                     'docs/ALIGNMENT_CLAIM_SELECTION.md', 'evidence_study/measure.py']
LEVELS = (-.75, -.50, -.30, -.15, 0., .15, .30, .50, .75)
MODES = ('adapt', 'score', 'verify')


def soft(v):
    a = np.asarray(v, dtype=np.float64)
    x = np.exp(a - np.max(a))
    return (x / x.sum()).tolist()


def role_features(stance, basis, lexical):
    s, b, n = np.asarray(stance), np.asarray(basis), np.asarray(lexical)
    return np.concatenate((s, b, n, np.outer(s, b).ravel(), b[0] * n, n * s))


def role(doc, full, short):
    spans, vectors = [], []
    for i, e in enumerate(doc['evidence']):
        a, x = full[i]
        require(a['number'] == i and a['reference'] == e['answer'] and doc['text'] == a['statement'],
                'Full text link mismatch')
        partial = short[i]
        require(0 < len(partial) <= 2 and all(r['reference'] == e['answer'][r['lo']:r['hi']]
                and r['statement'] == doc['text'] for r, _ in partial), 'Lost span')
        stance = soft(x['stance'])
        basis = soft(x['basis'])
        local = [max(s['lexical'][j] for _, s in partial) for j in range(3)]
        vector = role_features(stance, basis, local)
        vectors.append(vector)
        for j, side in enumerate((T, F)):
            text, _ = max(partial, key=lambda u: u[1]['lexical'][j])
            mark = text if local[j] >= .50 else a
            competent = (stance[j] >= .55 or (stance[j] >= .20 and local[j] >= .80))
            spans.append(dict(side=side, paragraph=i, lo=mark['lo'], hi=mark['hi'],
                              basis=basis[0], stance=stance[j], fragment=local[j], unit=mark is not a,
                              eligible=stance[j] > stance[1-j] and competent,
                              strength=basis[0]*(.65*stance[j]+.35*local[j])))
    matrix = np.vstack(vectors)
    selected = [matrix.mean(axis=0), matrix.max(axis=0), matrix.min(axis=0)]
    for side in (T, F):
        best = max((s for s in spans if s['side'] == side), key=lambda s: s['strength'])
        selected.append(matrix[best['paragraph']])
    return np.concatenate(selected), spans


def assemble(phase):
    compare(phase, 'verify')
    with select(phase):
        docs, blocks, dc, lock = measure.reconstruct(phase)
    by, seals = {}, dict(compare=lock)
    for view in VIEWS:
        raw, digest = execute(phase, view)
        seals[view] = digest
        groups = defaultdict(lambda: defaultdict(list))
        for row, y in raw:
            groups[row['doc']][row['number']].append((row, y))
        by[view] = groups
    ids = [d['id'] for d in docs]
    require(set(by['fragment']) == set(ids) == set(by['passage']), 'Different cohorts')
    vectors, context = [], []
    for doc, output in zip(docs, dc, strict=True):
        sid = doc['id']
        full = by['passage'][sid]
        require(sid == output['id'] and len(full) == len(doc['evidence']) and
                all(len(v) == 1 for v in full.values()), 'Mismatched passage')
        x, spans = role(doc, {i: v[0] for i, v in full.items()}, by['fragment'][sid])
        overlap = any(terms(doc['text']) & terms(e['answer']) for e in doc['evidence'])
        vectors.append(x)
        context.append(dict(doc=sid, D=output['baseline'], C=output['experimental'], lexical=overlap,
                            anchors=spans, deferred=output['deferred_nli_pairs']))
    return context, dict(blocks, evidence=np.vstack(vectors)), seals


def blocks(matrix, variant):
    require(variant in ('adapt', 'score'), 'Invalid readout')
    return {k: v for k, v in matrix.items() if k != 'evidence' or variant == 'score'}


def estimate(context, matrix, heads):
    for name, head in heads.items():
        values = predict(blocks(matrix, name), head)
        for c, val in zip(context, values, strict=True):
            c[name] = float(val)
    return context


def anchor(row, threshold):
    candidates = [s for s in row['anchors'] if s['eligible'] and s['basis'] >= threshold]
    directions = set(s['side'] for s in candidates)
    if len(directions) != 1:
        return U, 'incompatible' if directions else 'insufficient', None
    best = max(candidates, key=lambda x: x['strength'])
    return best['side'], 'anchored', best


def classify(row, mode, rule):
    s = row['adapt' if mode == 'adapt' else 'score']
    if mode != 'verify':
        return (F if s <= rule['low'] else T if s > rule['high'] else U), 'prediction', None
    side, why, citation = anchor(row, rule['basis'])
    if side == U or rule['low'] is None:
        return side, why, citation
    if (side == T and s <= rule['high']) or (side == F and s > rule['low']):
        return U, 'score_disagreement', citation
    return side, why, citation


def risk(target, est, extra):
    truth = np.asarray(target)
    est = np.asarray(est, dtype=object)
    extra = np.asarray(extra)
    hit = est == truth
    a = (truth == F) & ~extra
    b = truth == T
    require(a.sum() == b.sum() and extra.sum() and (truth[extra] == F).all(), 'Unbalanced risk sets')
    def false_values(mask):
        return dict(n=int(mask.sum()), strict=int((est[mask] == T).sum()), missed=int((est[mask] != F).sum()))
    return dict(n=int((~extra).sum()), correct=int(hit[~extra].sum()), fp=int((est[b] == F).sum()),
                main=false_values(a), extra=false_values(extra))


def tier(y, d):
    keys = ('main', 'extra')
    safe = all(y[k][prop] <= d[k][prop] for k in keys for prop in ['strict', 'missed'])
    limit = all(10*y[k]['strict'] <= y[k]['n'] and 20*y[k]['missed'] <= 3*y[k]['n'] for k in keys)
    okay = safe and y['fp']*8 <= y['n']
    point = (okay and limit and 5*y['correct'] > 4*y['n'] and
             20*(y['correct']-d['correct']) >= y['n'] and y['fp'] <= d['fp'])
    return 0 if point else 1 if okay else 2 if safe else 3


def rank(row):
    return (row['tier'], -row['correct'], row['main']['strict'] + row['extra']['strict'],
            row['main']['missed'] + row['extra']['missed'], row['fp'], -row['basis'])


def grid(context, dev):
    items = {x['doc']: x for x in context}
    ordered = [items[x['doc']] for x in dev]
    y = [x['label'] for x in dev]
    extra = [x['extra'] for x in dev]
    baseline = risk(y, [x['D'] for x in ordered], extra)
    results, chosen = {}, {}
    for mode in MODES:
        options = []
        gate = mode == 'verify'
        pairs = [(a, b) for a in LEVELS for b in LEVELS if a <= b] + ([(None, None)] if gate else [])
        for floor in ((.25, .5, .75) if gate else (0.,)):
            for low, high in pairs:
                rule = dict(low=low, high=high, basis=floor)
                counts = risk(y, [classify(x, mode, rule)[0] for x in ordered], extra)
                options.append(dict(**rule, **counts, tier=tier(counts, baseline)))
        results[mode] = options
        chosen[mode] = min(options, key=rank)
    return baseline, results, chosen


def develop(create=False):
    fit, x, a = assemble('claims_fit')
    y = {r['doc']: r['label'] for r in key('claims_fit')['rows']}
    goal = [y[v['doc']] for v in fit]
    require(len(goal) == 800 and goal.count(T) == goal.count(F) and len(y) == 800, 'Training imbalance')
    heads = {k: train(blocks(x, k), ['general']*len(goal), goal) for k in MODES[:2]}
    file = DIR / 'heads.json'
    if create:
        check(file, heads, True)
    saved = read(file)
    for k, obj in heads.items():
        require(np.allclose(saved[k]['beta'], obj['beta'], atol=1e-8, rtol=1e-8) and
                abs(saved[k]['intercept'] - obj['intercept']) < 1e-8 and
                saved[k]['normalization'] == obj['normalization'], 'Regression replay changed')
    ctx, x, b = assemble('claims_dev')
    estimates = estimate(ctx, x, saved)
    dev = key('claims_dev')['rows']
    baseline, results, winners = grid(estimates, dev)
    for mode in MODES:
        print(mode, winners[mode])
    return stamp(DIR / 'choice.json', dict(sources=bind(CODE), cohort=sha(PREP / 'claims.lock.json'),
                 fit=a, dev=b, readout=sha(file), grid=check(DIR / 'grid.json', results, create),
                 estimates=check(DIR / 'development.json', estimates, create),
                 baseline=baseline, selected=winners), create)


def apply(create=False, *, supplement=False):
    plan = read(DIR / 'choice.json')
    require(plan['sources'] == bind(CODE) and sha(DIR / 'heads.json') == plan['readout'] and
            sha(DIR / 'grid.json') == plan['grid'], 'Changed news rule')
    phase = 'rescue_test' if supplement else 'claims_test'
    output = DIR / 'rescue_test' if supplement else DIR
    if supplement:
        require(read(DIR/'predictions.lock.json')['data']==sha(DIR/'predictions.json'),
                'Original study predictions must be sealed first')
    ctx, x, seals = assemble(phase)
    predictions = []
    for r in estimate(ctx, x, read(DIR / 'heads.json')):
        y = {}
        for mode, spec in plan['selected'].items():
            result, explanation, cite = classify(r, mode, spec)
            if mode == 'verify':
                require(result == U or (cite is not None and cite['side'] == result), 'Unanchored decision')
                y.update(reason=explanation, cite=cite, anchor=anchor(r, spec['basis'])[0])
            y[mode] = result
        predictions.append(dict(input=r, outcome=y))
    return stamp(output / 'predictions.lock.json', dict(plan=sha(DIR / 'choice.json'), seals=seals,
                 data=check(output / 'predictions.json', predictions, create)), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('phase', choices=['develop', 'apply', 'recover'])
    cli.add_argument('--create', action='store_true')
    opt = cli.parse_args()
    print(develop(opt.create) if opt.phase=='develop' else apply(opt.create, supplement=opt.phase=='recover'))
