"""Rank the top ten by a frozen symmetric entailment-or-contradiction score."""
import argparse
from itertools import chain
import math
from time import perf_counter

from direct_study.boundary import bind
from direct_study.common import object_sha, put, read, require, sha
from grounded_validation.nli import NliBackend, manifest
from .core import PREP, RUN, STUDIES, code, lock
from .search import SEARCH, admissible, compute, setup, signature

RANK = RUN / 'scored'
FILES = ['restricted.json', 'shortlist.json']


def spec(name):
    return dict(search=signature(name), code=code('rescore'), nli=object_sha(manifest('large')),
                runner=bind(['grounded_validation/nli.py', 'scripts/prepare_nli_models.py']))


def verify(name):
    return lock(RANK / name, spec(name), FILES)


def proposals(name, rows, docs, restricted):
    # This restricted experiment uses only the original candidate IDs, no evidence labels.
    if name == 'quantity':
        return {}
    mapping = read(PREP / 'climate.map.json')
    ids = {r['id']: [i for i in mapping[r['id']] if admissible(r['text'], docs[i])] for r in rows}
    if restricted is not None:
        require({k: list(map(int, v)) for k, v in restricted.items()} == ids, 'Wrong restricted set')
        return restricted
    pairs = [(r['text'], docs[i]) for r in rows for i in ids[r['id']]]
    vals = iter(compute(setup('mini'), pairs, True).tolist())
    results = {k: {str(i): next(vals) for i in v} for k, v in ids.items()}
    require(next(vals, None) is None, 'Unexpected restricted logits')
    return results


def rank_nli(indices, probs):
    def strength(i):
        vec = probs[str(i)]
        return -max(vec[:2]) if vec is not None else 1.
    return sorted(indices, key=strength)


def validate(probs, ids):
    require(set(probs) == set(map(str, ids)), 'Unexpected relevance candidates')
    for v in probs.values():
        require(v is None or (len(v) == 3 and all(0 <= p <= 1 for p in v)
                and abs(math.fsum(v)-1) < 1.e-6), 'Bad NLI scores')


def infer(backend, premise, claim):
    raw = backend.predict(premise, claim)
    if not raw['model_forward_executed']:
        return None
    p = dict(zip(raw['label_names'], raw['uncalibrated_class_probabilities'], strict=True))
    return [p['entailment'], p['contradiction'], p['neutral']]


def evaluate(name, create=False):
    conf = spec(name)
    root = RANK / name
    docs = read(PREP / (name + '.pool.json'))
    rows = read(PREP / (name + '.json'))
    full = read(SEARCH / name / 'ranking.json')
    start = perf_counter()
    path = root / 'restricted.json'
    limited = proposals(name, rows, docs, read(path) if path.exists() or not create else None)
    if create:
        put(path, limited)
    require(read(path) == limited, 'Different restricted ranking')
    digest = object_sha([conf, sha(path)])
    combined = {}
    backend = None
    expected = set()
    for r in rows:
        k = r['id']
        top = full[k]['relevance'][:10]
        rel = limited.get(k, {})
        short = sorted(map(int, rel), key=lambda i: -rel[str(i)])
        indices = list(dict.fromkeys(chain(top, short)))
        f = root / 'journal' / (k + '.json')
        expected.add(f)
        if not f.exists():
            require(create and not (root / 'lock.json').exists(), 'Incomplete sealed scoring')
            if backend is None:
                backend = NliBackend('large')
            probs = {str(i): infer(backend, docs[i], r['text']) for i in indices}
            put(f, dict(parent=digest, key=k, probs=probs))
        rec = read(f)
        require(rec['parent'] == digest and rec['key'] == k, 'Wrong journal entry')
        p = rec['probs']
        validate(p, indices)
        combined[k] = dict(nli=p, decisive=rank_nli(top, p), restricted=short,
                           local=rank_nli(short, p), receipt=sha(f))
        if create and len(combined) % 100 == 0:
            print(name, 'reranked', len(combined), round(perf_counter() - start), flush=True)
    require(set((root / 'journal').glob('*.json')) == expected, 'Unexpected receipts')
    if create:
        put(root / 'shortlist.json', combined)
    require(read(root / 'shortlist.json') == combined, 'Different final rankings')
    return lock(root, conf, FILES, create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('name', choices=STUDIES)
    cli.add_argument('--create', action='store_true')
    args = cli.parse_args()
    print(args.name, evaluate(args.name, args.create))
