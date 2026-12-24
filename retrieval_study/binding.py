"""Balanced probes of exact value-to-key binding. Only the two source values are used."""
import argparse
from collections import Counter
from contextlib import contextmanager
import re

from direct_study.boundary import stamp
from direct_study.common import F, T, U, ROOT, put, read, require, sha
from evidence_study import measure
from . import remainder
from .core import OUT, RUN, code, lock, token
from .judge import running
from .packets import FOLDERS, packet

STAGE = 'binding'
ROOT_DIR = RUN / STAGE
PAPER = ROOT / 'docs/RETRIEVAL_BINDING.md'
PAIRS = OUT / 'key_pairs.json'
CONDITIONS = ('X', 'AB', 'BA')
TRUTH = dict(Aa=T, Ab=F, Ba=F, Bb=T, Ca=U, Cb=U)


def design():
    return stamp(ROOT_DIR/'design.lock.json', dict(
        paper=sha(PAPER), after=sha(RUN/'counter/design.lock.json'),
        notes=[sha(OUT/s) for s in ['sources.json', 'sources_remainder.json']],
        date_rules=[sha(ROOT/'docs'/s) for s in ['RETRIEVAL_RECORDS.md', 'RETRIEVAL_REMAINDER.md']]))


def source_pairs():
    pairs = read(PAIRS)
    require(len({v['id'] for v in pairs}) == len(pairs) == 19 and
            Counter(v['kind'] for v in pairs) == {'time': 5, 'metric': 7, 'subject': 7},
            'Changed binding panel')
    items = remainder.register_cards(read(OUT/'materials.json'))
    for record in pairs:
        notes = items[record['id']]['answers']
        values, keys, template = record['values'], record['keys'], record['claim']
        require(len(values) == len(set(values)) == 2 and len(keys) == len(set(keys)) == 3
                and template.count('{key}') == template.count('{value}') == 1,
                'Malformed pair')
        for value in values:
            require(re.fullmatch(r'[0-9][0-9,.]*%?', value) and any(
                re.search(r'(?<![0-9])' + re.escape(value) + r'(?![0-9])', s) for s in notes),
                'Value not explicit in dated packet: ' + record['id'])
        require(keys[2].casefold() not in ' '.join(notes).casefold(), 'Check uncovered key')
        yield record, notes


def variants(record, notes):
    # No reference code, outer ID, condition marker or alternate key as input metadata.
    keys, values = record['keys'], record['values']
    lines = [f"{record['title']} | {k} = {v}" for k, v in zip(keys[:2], values, strict=True)]
    packages = {'X': notes, 'AB': lines, 'BA': lines[::-1]}
    for i, key in enumerate(keys):
        for j, value in enumerate(values):
            claim = record['claim'].format(key=key, value=value)
            slot = 'ABC'[i] + 'ab'[j]
            require(TRUTH[slot] == (U if i == 2 else T if i == j else F), 'Unexpected grid')
            yield slot, {k: packet(claim, answers) for k, answers in packages.items()}


def inputs():
    docs, links = [], {}
    for record, notes in source_pairs():
        group = {}
        for slot, arms in variants(record, notes):
            docs.extend(arms.values())
            group[slot] = {k: doc['id'] for k, doc in arms.items()}
        links[record['id']] = group
    require(len(docs) == len({v['id'] for v in docs}) == 342, 'Duplicated item')
    return sorted(docs, key=lambda r: token('binding', r['id'])), links


def identity(create=False):
    return lock(ROOT_DIR, dict(design=design(), keys=sha(PAIRS), pool=sha(OUT/'materials.json'),
                                code=code('binding', 'remainder', 'trace', 'judge', 'packets')),
                ['links.json'], create)


@contextmanager
def stage():
    old = measure.ALLOWED, measure.RUN
    try:
        measure.ALLOWED, measure.RUN = (STAGE,), FOLDERS
        yield
    finally:
        measure.ALLOWED, measure.RUN = old


def execute(action):
    docs, links = inputs()
    create = action == 'prepare'
    if create:
        put(ROOT_DIR/'links.json', links)
    require(read(ROOT_DIR/'links.json') == links, 'Binding grid changed')
    sig = identity(create)
    with stage(), running():
        base = measure.register(STAGE, docs, dict(protocol=sig), create)
        if create or action == 'inputs':
            return dict(protocol=base, packets=len(docs))
        if action in measure.SIGNALS:
            _, result = measure.run(STAGE, action, True)
            require(result == measure.run(STAGE, action, False)[1], 'Changed model reading')
            return result
        require(action in ('seal', 'verify'), 'Unknown action')
        return measure.reconstruct(STAGE, action == 'seal')[-1]


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=['prepare', 'inputs', *measure.SIGNALS, 'seal', 'verify'])
    print(execute(cli.parse_args().action))
