"""Cross two existing, blinded sentences, one in each position. No new selections."""
import argparse
from contextlib import contextmanager

from direct_study.boundary import stamp
from direct_study.common import ROOT, put, read, require, sha
from evidence_study import measure
from . import remainder
from .core import OUT, RUN, code, lock, token
from .coverage import selected_both, separate
from .judge import running
from .packets import FOLDERS, PLAN, packet

STAGE = 'mix'
ROOT_DIR = RUN / STAGE
PAPER = ROOT / 'docs/RETRIEVAL_MIX.md'
ARMS = ('RR', 'RN', 'NR', 'NN')


def crossed(text, reference, neutral):
    require(reference != neutral and reference.strip() and neutral.strip(), 'Need two different texts')
    options = {'R': reference, 'N': neutral}
    return {a: packet(text, [options[c] for c in a]) for a in ARMS}


def inputs():
    panel = separate(read(OUT / 'materials.json'))
    selected = selected_both(panel['binary'])
    require(len(selected) == 347, 'Different control population')
    assigned = read(PLAN / 'climate/arms.json')
    items = {r['id']: r for r in read(FOLDERS / 'climate/inputs.json')}
    records, mapping = [], {}
    for row in selected:
        k = row['case']
        links = assigned['V-' + k]
        source, neutral = (items[links[a]['packet']] for a in ('R1', 'N1'))
        require(source['text'] == neutral['text'] and not source['context'] and not neutral['context']
                and len(source['evidence']) == len(neutral['evidence']) == 1
                and row['chosen']['R1'] == '+' and row['chosen']['N1'] == '?',
                'Unpaired controls')
        cases = crossed(source['text'], source['evidence'][0]['answer'], neutral['evidence'][0]['answer'])
        for a, doc in cases.items():
            require(doc['evidence'] == [(source if c == 'R' else neutral)['evidence'][0] for c in a],
                    'Evidence modified')
        records.extend(cases.values())
        mapping[k] = {a: r['id'] for a, r in cases.items()}
    require(len(records) == len({r['id'] for r in records}) == 1388, 'Duplicate cross')
    return sorted(records, key=lambda r: token('mix', r['id'])), mapping


def identity(create=False):
    design = stamp(ROOT_DIR / 'design.lock.json', dict(paper=sha(PAPER), after=remainder.identity(),
                                                         control=sha(PLAN / 'climate/lock.json')))
    return lock(ROOT_DIR, dict(design=design, inputs=sha(FOLDERS / 'climate/input.lock.json'),
                               code=code('remainder', 'trace', 'packets', 'coverage', 'judge', 'mix')),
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
    docs, mapping = inputs()
    create = action == 'prepare'
    if create:
        put(ROOT_DIR / 'links.json', mapping)
    require(read(ROOT_DIR / 'links.json') == mapping, 'Sentence crossover changed')
    sig = identity(create)
    with stage(), running():
        base = measure.register(STAGE, docs, dict(protocol=sig), create)
        if create or action == 'inputs':
            return dict(inputs=base, pairs=len(mapping), packets=len(docs))
        if action in measure.SIGNALS:
            _, recorded = measure.run(STAGE, action, True)
            _, replay = measure.run(STAGE, action, False)
            require(recorded == replay, 'Changed model signal')
            return recorded
        require(action in ('seal', 'verify'), 'Unknown action')
        return measure.reconstruct(STAGE, action == 'seal')[-1]


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=['prepare', 'inputs', *measure.SIGNALS, 'seal', 'verify'])
    print(execute(cli.parse_args().action))
