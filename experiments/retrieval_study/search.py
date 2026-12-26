"""Query-only retrieval. No reference mappings, labels or past predictions are used to rank."""
import argparse
from collections import Counter, defaultdict
from itertools import chain
import math
import os
import time

import numpy as np

from direct_study.common import put, read, require
from direct_study.overlap import COMMON, terms, words
from .core import DATA, MODELS, PREP, RUN, STUDIES, WEIGHTS, code, lock, verify_files
from .prepare import verify

PREFIX = 'Represent this sentence for searching relevant passages: '
K = 100
SEARCH = RUN / 'search'
RETAIN = {'not', 'only', 'no', 'more', 'less', 'than', 'after', 'before', 'most'}
STOP = COMMON - RETAIN


def lexical(value):
    return [w for w in words(value) if w not in STOP]


def admissible(text, doc):
    """Guard against exact/near-verbatim restatement, independent of rank and reference label."""
    x, y = words(text), words(doc)
    if not x or not y or len(terms(doc) - terms(text)) < 2:
        return False
    left, right = ' ' + ' '.join(x) + ' ', ' ' + ' '.join(y) + ' '
    if left in right or right in left:
        return False
    span = max(7, math.ceil(.70 * len(x)))
    return not any(' ' + ' '.join(x[i:i+span]) + ' ' in right for i in range(len(x) - span + 1))


def nonredundant(docs, addition):
    new = terms(addition)
    return all(len(new & old) < .65 * len(new | old) for old in map(terms, docs))


def choose(docs, ranked, count=3, start=(), blocked=()):
    """Use whole sentences only; no implicit cropping to satisfy a budget."""
    picked, shown = [], list(start)
    for i in ranked:
        doc = docs[i]
        if (len(doc.split()) + sum(len(s.split()) for s in shown) > 210 or
                len(doc) + sum(map(len, shown)) > 1260):
            continue
        if nonredundant([*shown, *blocked], doc):
            shown.append(doc)
            picked.append(i)
        if len(shown) == count:
            break
    return picked


def top(scores, cap, positive=False):
    """Complete ties at the boundary are resolved by stable ascending corpus position."""
    cut = np.partition(scores, -cap)[-cap] if cap < len(scores) else -np.inf
    ids = np.flatnonzero(scores >= cut)
    if positive:
        ids = ids[scores[ids] > 0]
    return ids[np.argsort(-scores[ids], kind='stable')[:cap]].tolist()


def bm25(docs, queries):
    # Build postings only for query terms, but use full document lengths and corpus size.
    keys = [sorted(set(lexical(s))) for s in queries]
    vocab = set(chain.from_iterable(keys))
    size = len(docs)
    lengths = np.zeros(size)
    idx, freq = defaultdict(list), defaultdict(list)
    for i, doc in enumerate(docs):
        seq = lexical(doc)
        lengths[i] = len(seq)
        for word, n in Counter(t for t in seq if t in vocab).items():
            idx[word].append(i)
            freq[word].append(n)
    norm = 1.2 * (.25 + .75 * lengths / max(1., lengths.mean()))
    scored = {}
    for word in sorted(idx):
        ids, tf = np.asarray(idx[word]), np.asarray(freq[word])
        value = math.log1p((size - len(ids) + .5) / (len(ids) + .5))
        scored[word] = (ids, value * 2.2 * tf / (tf + norm[ids]))
    for query in keys:
        scores = np.zeros(size)
        for w in query:
            if w in scored:
                ids, impact = scored[w]
                scores[ids] += impact
        yield top(scores, K, True)


def fuse(left, right, count=40):
    scores = Counter()
    for seq in (left, right):
        for rank, i in enumerate(seq, 1):
            scores[i] += 1 / (60 + rank)
    return sorted(scores, key=lambda i: (-scores[i], i))[:count]


def setup(name):
    os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG', ':4096:8')
    import torch
    from transformers import AutoTokenizer, AutoModel, AutoModelForSequenceClassification
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    options = dict(local_files_only=True, trust_remote_code=False)
    path = str(DATA / name)
    tok = AutoTokenizer.from_pretrained(path, **options, use_fast=True)
    factory = AutoModel if name == 'bge' else AutoModelForSequenceClassification
    model = factory.from_pretrained(path, **options, dtype=torch.float32,
                                    use_safetensors=True, attn_implementation='eager')
    return torch, tok, model.to('cuda:0').eval()


def compute(bundle, texts, pairs=False, report=50000):
    """FP32 normalized CLS embeddings or MS MARCO logits. No truncation."""
    torch, tok, model = bundle
    order = sorted(range(len(texts)), key=lambda i: len(texts[i][0]) + len(texts[i][1])
                   if pairs else len(texts[i]))
    output = np.empty(len(texts) if pairs else (len(texts), 384), dtype='float32')
    with torch.inference_mode():
        first = 0
        while first < len(order):
            w = texts[order[first]]
            lens = sum(map(len, w)) if pairs else len(w)
            batch = 128 if lens <= 270 else (64 if lens <= 510 else 16)
            select = order[first:first + batch]
            args = [texts[i] for i in select]
            args = tuple(map(list, zip(*args))) if pairs else (args,)
            inputs = tok(*args, padding=True, truncation=False, return_tensors='pt')
            require(inputs['input_ids'].shape[1] <= 512, 'Unexpected retrieval encoder overflow')
            value = model(**inputs.to('cuda:0'))
            tensor = (value.logits[:, 0] if pairs else
                      torch.nn.functional.normalize(value.last_hidden_state[:, 0], dim=1))
            output[select] = tensor.cpu().numpy()
            first += len(select)
            if first // report != (first-len(select)) // report:
                print('encoded', first, '/', len(order), flush=True)
    require(np.isfinite(output).all(), 'Non-finite retrieval output')
    return output


def embeddings(name, docs, queries):
    root = SEARCH / name
    root.mkdir(exist_ok=True, parents=True)
    path = root / 'vectors.npy'
    if not path.exists():
        bundle = setup('bge')
        ds = compute(bundle, docs)
        qs = compute(bundle, [PREFIX + s for s in queries])
        dest = root / 'building.npy'
        np.save(dest, np.concatenate([ds, qs]), allow_pickle=False)
        dest.replace(path)
    vectors = np.load(path, allow_pickle=False, mmap_mode='r')
    require(vectors.shape == (len(docs)+len(queries), 384) and vectors.dtype == np.float32,
            'Wrong representation size')
    return vectors[:len(docs)], vectors[len(docs):]


def dense_rank(ds, qs):
    for start in range(0, len(qs), 32):
        scores = qs[start:start+32] @ ds.T
        yield from (top(r, K) for r in scores)


def spec():
    from importlib.metadata import version
    return dict(code=code('prepare', 'search'), data=verify(), weights=WEIGHTS, models={k: list(v) for k, v in MODELS.items()},
                versions={k: version(k) for k in ('numpy', 'torch', 'transformers', 'tokenizers')})


def signature(name, create=False):
    return lock(SEARCH / name, spec(), ['vectors.npy', 'ranking.json'], create)


def screen(docs, query, left, right):
    allowed = {i for i in set(left) | set(right) if admissible(query, docs[i])}
    b = [i for i in left if i in allowed]
    d = [i for i in right if i in allowed]
    return dict(lexical=b, dense=d, fused=fuse(b, d), excluded=len(set(left) | set(right)) - len(allowed))


def search(name):
    verify_files(WEIGHTS)
    spec()
    docs = read(PREP / (name + '.pool.json'))
    rows = read(PREP / (name + '.json'))
    queries = [r['text'] for r in rows]
    start = time.perf_counter()
    ds, qs = embeddings(name, docs, queries)
    print(name, 'vectors ready', round(time.perf_counter() - start), flush=True)
    found = [screen(docs, text, b, d) for text, b, d in
             zip(queries, bm25(docs, queries), dense_rank(ds, qs), strict=True)]
    pairs = [(text, docs[i]) for text, row in zip(queries, found) for i in row['fused']]
    print(name, 'reranking', len(pairs), round(time.perf_counter() - start), flush=True)
    values = iter(compute(setup('mini'), pairs, True, 10000).tolist())
    result = {}
    for r, row in zip(rows, found, strict=True):
        scores = [next(values) for _ in row['fused']]
        ranked = sorted(zip(row['fused'], scores), key=lambda x: -x[1])
        result[r['id']] = dict(**row, relevance=[i for i, _ in ranked], logits=scores)
    require(next(values, None) is None, 'Extra reranker scores')
    put(SEARCH / name / 'ranking.json', result)
    print(name, 'time', round(time.perf_counter() - start), signature(name, True))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('name', choices=STUDIES)
    search(parser.parse_args().name)
