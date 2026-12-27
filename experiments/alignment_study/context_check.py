"""Pre-registered negative controls, trained only on original general-domain prompts.

No news labels, original claim decisions or source IDs are used to construct the controls.
The two original readouts and the evidence model stay frozen. Summaries are made separately.
"""
import argparse
from collections import Counter, defaultdict
import math
import re
import time
import unicodedata

import numpy as np

from direct_study.boundary import bind, stamp
from direct_study.learner import train, predict
from direct_study.overlap import words
from evidence_study import measure
from next_eval.common import now
from retrieval_study.judge import running
from . import compare, context, roles, verifier
from .context import FOLDER, PHASE
from .shared import PREP, T, F, U, check, inputs, key, object_sha, read, require, sha

CODES = sorted(set(context.FILES + verifier.CODE + ['alignment_study/context_check.py']))
SIMPLE = ('claim_words', 'source_words', 'shape')
READERS = ('D', 'C', *verifier.MODES)
ALL = (*READERS, *SIMPLE)


def content(d, k):
    require(k in SIMPLE[:2], 'Expected exactly one side')
    return d['text'] if k == 'claim_words' else ' '.join(e['answer'] for e in d['evidence'])


def vocabulary(texts):
    counts = Counter(w for doc in texts for w in set(words(doc)))
    vocab = sorted((w for w in counts if counts[w] >= 2), key=lambda w: (-counts[w], w))[:2048]
    return {w: (i, 1. + math.log((1. + len(texts))/(1. + counts[w]))) for i, w in enumerate(vocab)}


def vectorize(texts, vocab):
    x = np.zeros((len(texts), len(vocab)), dtype=np.float64)
    for i, doc in enumerate(texts):
        for w, n in Counter(words(doc)).items():
            if w in vocab:
                col, weight = vocab[w]
                x[i, col] = weight * (1. + math.log(n))
    norm = np.linalg.norm(x, axis=1, keepdims=True)
    return x / np.where(norm > 0, norm, 1.)


def style(text):
    tokens = re.findall('[a-zA-Z]+', text)
    length = max(1, len(text))
    return [len(text), sum(c.isdigit() for c in text)/length,
            sum(unicodedata.category(c).startswith('P') for c in text)/length,
            sum(w[0].isupper() for w in tokens)/max(len(tokens), 1)]


def shape(doc):
    return style(content(doc, SIMPLE[0])) + style(content(doc, SIMPLE[1])) + [len(doc['evidence'])]


def features(fit, evaluation, mode):
    require(mode in SIMPLE, 'Unexpected shortcut model')
    if mode == 'shape':
        return (np.asarray([shape(d) for d in fit]), np.asarray([shape(d) for d in evaluation]), None)
    x = [content(d, mode) for d in fit]
    y = [content(d, mode) for d in evaluation]
    vocab = vocabulary(x)
    return vectorize(x, vocab), vectorize(y, vocab), object_sha(vocab)


def shortcuts():
    fit = inputs('claims_fit')
    goal = {r['doc']: r['label'] for r in key('claims_fit')['rows']}
    labels = [goal[d['id']] for d in fit]
    require(len(fit) == len(goal) == 800 and labels.count(T) == labels.count(F) == 400,
            'Training imbalance')
    docs = inputs('claims_test') + inputs(PHASE)
    decisions = {d['id']: {} for d in docs}
    require(len(decisions) == len(docs) == 1185 + 608 and not goal.keys() & decisions.keys(),
            'Missing or repeated inputs')
    specs = {}
    for method in SIMPLE:
        x, y, vocab = features(fit, docs, method)
        head = train({method: x}, ['general'] * len(fit), labels)
        scores = predict({method: y}, head)
        specs[method] = dict(ridge=head['ridge'], dim=x.shape[1], vocab=vocab, threshold=0)
        for d, score in zip(docs, scores, strict=True):
            decisions[d['id']][method] = T if score > 0. else F
    return specs, decisions


def plan():
    roles.authorization('claims_test')
    config = read(roles.DIR/'choice.json')
    require(config['sources'] == bind(verifier.CODE) and config['readout'] == sha(roles.DIR/'heads.json')
            and config['grid'] == sha(roles.DIR/'grid.json'), 'Changed transfer rule')
    return dict(code=bind(CODES), choice=sha(roles.DIR/'choice.json'), review=context.complete(),
                cohort=sha(PREP/'context.lock.json'))


def register(create=False):
    spec = plan()
    models, simple = shortcuts()
    return stamp(FOLDER/'design.json', dict(**spec, models=models,
                 simple=check(FOLDER/'simple.json', simple, create)), create)


def access():
    spec = read(FOLDER/'design.json')
    prior = read(roles.DIR/'predictions.lock.json')
    require(all(spec[k] == v for k, v in plan().items())
            and spec['simple'] == sha(FOLDER/'simple.json') and spec['choice'] == prior['plan']
            and prior['data'] == sha(roles.DIR/'predictions.json') and spec['utc'] < prior['utc'],
            'Need the registered plan and sealed original decisions in that order')
    return sha(FOLDER/'design.json')


def worklist(view):
    require(view in roles.VIEWS, 'Unknown role')
    a, b, _ = roles.controls()
    def reading(doc, i, lo, hi):
        return dict(doc=doc['id'], number=i, lo=lo, hi=hi, statement=doc['text'],
                    reference=doc['evidence'][i]['answer'][lo:hi])
    controls = [reading(d, 0, 0, len(d['evidence'][0]['answer'])) for d in (a, b)]
    work = []
    for d in inputs(PHASE):
        for i, item in enumerate(d['evidence']):
            ref = item['answer']
            spans = [(0, len(ref))] if view == 'passage' else roles.fragments(d['text'], ref)
            require(spans and all(0 <= lo < hi <= len(ref) for lo, hi in spans), 'Invalid excerpt')
            work.extend(reading(d, i, lo, hi) for lo, hi in spans)
    return [*controls, *work, controls[0]]


def observe(view, create=False):
    receipt = access()
    source = roles.spec_for('q35_4')['revision'] if view == 'passage' else roles.manifest('large')['revision']
    origin = roles.DIR/'claims_test'/view
    require(source == read(origin/'spec.json')['model'], 'Original revision mismatch')
    folder = FOLDER/view
    work = worklist(view)
    spec = stamp(folder/'spec.json', dict(design=receipt, sequence=object_sha(work), view=view,
                 model=source, count=len(work)-3, primary=sha(origin/'lock.json')), create)
    files = [folder/'journal'/f'{i:05d}.json' for i in range(len(work))]
    left = [i for i, f in enumerate(files) if not f.exists()]
    if left:
        require(create and not (folder/'lock.json').exists(), 'Missing sealed measurement')
        replay = [i for i in (0, 1) if i not in left]
        with running(), roles.backend(view) as judge:
            for i in replay + left:
                then = time.perf_counter()
                y = judge(work[i])
                elapsed = time.perf_counter() - then
                roles.validate(y, view)
                if i in replay:
                    require(read(files[i])['values'] == y, 'Restart drift')
                    continue
                check(files[i], dict(spec=spec, item=object_sha(work[i]), values=y,
                                     seconds=elapsed, utc=now()), True)
                if i % 100 == 1 or i == len(work)-1:
                    print(PHASE, view, now(), i+1, '/', len(work), flush=True)
    require(set((folder/'journal').glob('*.json')) == set(files), 'Extra context measurement')
    values, timing = [], []
    for r, file in zip(work, files, strict=True):
        x = read(file)
        require(x['spec'] == spec and x['item'] == object_sha(r) and 0 < x['seconds'] < 86400,
                'Wrong context record')
        roles.validate(x['values'], view)
        values.append(x['values'])
        timing.append(x['seconds'])
    control = object_sha(values[:2])
    require(values[0] == values[-1] and control == read(origin/'lock.json')['control'], 'Control drift')
    seal = stamp(folder/'lock.json', dict(index=spec, control=control, seconds=math.fsum(timing[2:-1]),
                 records=object_sha([sha(p) for p in files])), create)
    return list(zip(work[2:-1], values[2:-1], strict=True)), seal


def predictions(create=False):
    receipt = access()
    compare.execute(PHASE, 'verify')
    with compare.select(PHASE):
        docs, blocks, dc, lock = measure.reconstruct(PHASE)
    seals = dict(compare=lock)
    by = {}
    for view in roles.VIEWS:
        readings, seals[view] = observe(view)
        by[view] = defaultdict(lambda: defaultdict(list))
        for r, value in readings:
            by[view][r['doc']][r['number']].append((r, value))
    ids = {d['id'] for d in docs}
    require(len(ids) == 608 and set(by['passage']) == ids == set(by['fragment']), 'Cohort mismatch')
    vectors, matrix = [], []
    for doc, output in zip(docs, dc, strict=True):
        k = doc['id']
        full, short = by['passage'][k], by['fragment'][k]
        require(k == output['id'] and set(full) == set(short) == set(range(len(doc['evidence'])))
                and all(len(v) == 1 for v in full.values()), 'Passage mismatch')
        vector, anchors = verifier.role(doc, {i: v[0] for i, v in full.items()}, short)
        vectors.append(vector)
        matrix.append(dict(doc=k, D=output['baseline'], C=output['experimental'], anchors=anchors))
    blocks['evidence'] = np.vstack(vectors)
    estimates = verifier.estimate(matrix, blocks, read(roles.DIR/'heads.json'))
    rules = read(roles.DIR/'choice.json')['selected']
    result = {}
    for r in estimates:
        values = {m: verifier.classify(r, m, spec)[0] for m, spec in rules.items()}
        result[r['doc']] = dict(D=r['D'], C=r['C'], **values)
    return stamp(FOLDER/'predictions.lock.json', dict(design=receipt, seals=seals,
                 data=check(FOLDER/'predictions.json', result, create)), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=['register', *roles.VIEWS, 'predict'])
    cli.add_argument('--create', action='store_true')
    opt = cli.parse_args()
    if opt.action in roles.VIEWS:
        print(observe(opt.action, opt.create)[1])
    else:
        print((register if opt.action == 'register' else predictions)(opt.create))
