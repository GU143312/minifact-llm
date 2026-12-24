"""One-pass, bounded-RAM inverted index of exactly the terms needed for the questions."""
from argparse import ArgumentParser
from array import array
from collections import Counter, defaultdict
from importlib.metadata import version
import time
import numpy as np
from .core import N, code, dependency, key, locked, need, raw_check, read, sha, stamp, visit
from .lexicon import canonical, questions, SEARCH

SHARD = 32768
MASK = 4095


def make_matcher(terms):
    dependency()
    import ahocorasick
    need(ahocorasick.unicode and version('pyahocorasick') == '2.2.0', 'Incompatible search package')
    matcher = ahocorasick.Automaton(ahocorasick.STORE_INTS)
    for j, word in enumerate(terms):
        matcher.add_word(word, j)
    matcher.make_automaton()
    return matcher


def pack(slots, lengths, nterm):
    df = np.zeros(nterm, dtype='<i8')
    for j, v in slots.items():
        df[j] = len(v)
    offsets = np.cumsum(np.concatenate(([0], df)))
    values = np.empty(offsets[-1], dtype='<u4')
    for j, v in slots.items():
        values[offsets[j]:offsets[j+1]] = np.frombuffer(v, dtype=np.uint32)
    return np.asarray(lengths, dtype='<i4'), offsets, values


def shard_path(i):
    return SEARCH / ('post-%02d.npz' % i)


def signature(i, root, create=False):
    path = shard_path(i)
    return stamp(path.with_suffix('.lock.json'), dict(shard=i, spec=root, sha=sha(path)), create)


def spec(create):
    raw = raw_check()
    terms, rows, q = questions(create)
    args = dict(code=code('lexicon.py', 'postings.py'), raw=raw, size=SHARD, limit=MASK,
                queries=q, total=N, vocabulary=len(terms))
    return terms, stamp(SEARCH / 'build.lock.json', args, create)


def index(create):
    from grounding_study.worker import local_core
    from retrieval_study.judge import running
    terms, sig = spec(create)
    parts = (N + SHARD - 1) // SHARD
    done = [i for i in range(parts) if shard_path(i).with_suffix('.lock.json').exists()]
    need(done == list(range(len(done))), 'Noncontiguous checkpoint')
    for i in done:
        signature(i, sig)
    if len(done) != parts:
        need(create, 'Index incomplete')
        with running(), local_core():
            matcher = make_matcher(terms)
            start = time.perf_counter()
            slots = defaultdict(lambda: array('I'))
            lengths = []
            num = 0
            for ix, _, raw, _ in visit():
                need(ix == num, 'Nonsequential Parquet scan')
                num += 1
                if ix // SHARD < len(done):
                    continue
                s = canonical(raw)
                lengths.append(len(s) - s.count(' '))
                counts = Counter(v for _, v in matcher.iter(s))
                for j, f in counts.items():
                    slots[j].append(((ix % SHARD) << 12) | min(f, MASK))
                if num % 8192 == 0 or num == N:
                    print('documents', num, 'of', N, 'seconds', round(time.perf_counter()-start), flush=True)
                if num % SHARD == 0 or num == N:
                    path = shard_path(ix // SHARD)
                    a, b, c = pack(slots, lengths, len(terms))
                    if not path.exists():
                        with path.open('xb') as f:
                            np.savez(f, lengths=a, offsets=b, packed=c)
                    with np.load(path, allow_pickle=False) as data:
                        for k, v in zip(('lengths', 'offsets', 'packed'), (a, b, c)):
                            need(np.array_equal(data[k], v), 'Damaged index shard')
                    signature(ix // SHARD, sig, True)
                    del a, b, c
                    lengths.clear()
                    slots.clear()
            need(num == N, 'Incomplete document scan')
    seals = [signature(i, sig) for i in range(parts)]
    digest = stamp(SEARCH / 'ready.lock.json', dict(spec=sig, parts=seals), create)
    print('ready', len(terms), parts, digest, flush=True)
    return digest


if __name__ == '__main__':
    ap = ArgumentParser()
    ap.add_argument('action', choices=('build', 'verify'))
    index(ap.parse_args().action == 'build')
