"""A prespecified follow-up to trace. Only registered, dated notes go into a model."""
import argparse
from contextlib import contextmanager
import re

from direct_study.boundary import stamp
from direct_study.common import ROOT, put, read, require, sha
from evidence_study import measure
from evidence_study import numeric_data as q
from . import trace
from .core import OUT, PREP, RUN, code, lock, token
from .judge import running
from .packets import FOLDERS, packet

STAGE = 'remainder'
ROOT_DIR = RUN / STAGE
PAPER = ROOT / 'docs/RETRIEVAL_REMAINDER.md'
CARDS = OUT / 'sources_remainder.json'
DIGIT = re.compile(r'[0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?')


def mask(answers):
    return [DIGIT.sub('[number]', s) for s in answers]


def protocol():
    ids = re.findall(r'^\| ([0-9a-f]{6}) \| ([NUY]) \| (20\d\d-\d\d-\d\d) \| ([PM]) \|',
                     PAPER.read_text(encoding='utf-8'), re.M)
    require(len(ids) == len(set(t[0] for t in ids)) == 23, 'Missing follow-up case')
    return {k: dict(category=c, cutoff=s, basis=z) for k, c, s, z in ids}


def register_cards(materials):
    first, second = trace.protocol(), protocol()
    focused = {r['case'][:6]: r['reading']['O']['point'] for r in materials
               if r['panel'] == 'main' and r['reading']['O']['point'] in ('N', 'U', 'Y')
               and r['original']['C'] != r['truth']}
    extra = {k for k, v in first.items() if v['category'] == 'D'}
    require(len(focused) == 36 and len(extra) == 3 and not focused.keys() & extra
            and focused.keys() | extra == first.keys() | second.keys()
            and all(focused[k] == v['category'] for k, v in second.items()),
            'Records differ from the 36+3 list')
    items = {}
    for path, group, batch in [(trace.CARDS, first, 1), (CARDS, second, 2)]:
        cards = read(path)
        require({c['id'] for c in cards} == group.keys() and len(group) == len(cards), 'Card drift')
        for card in cards:
            k = card['id']
            require(card['grade'] in set('SRIA') and card['conditional'] in set('SRIA'),
                    'Unexpected relation')
            spec = group[k]
            answers = trace.within(card, spec['cutoff'])
            obscured = mask(answers)
            changed = len([1 for a, b in zip(answers, obscured, strict=True) if a != b])
            items[k] = dict(**spec, card=card, batch=batch, point=focused.get(k, 'D'),
                            n=len(answers), after=len(card['citations']) - len(answers),
                            changed=changed, answers=answers, masked=obscured)
    return items


def inputs():
    cards = register_cards(read(OUT / 'materials.json'))
    original = {}
    for row in read(PREP / 'quantity.json'):
        k = q.rank('anon', row['id'])[:6]
        if k in cards:
            require(k not in original, 'Ambiguous case prefix')
            original[k] = row
    mapping, extra = {}, {}
    first = read(trace.ROOT_DIR / 'links.json')
    for k, c in cards.items():
        row = original[k]
        x = packet(row['text'], c['answers']) if c['n'] else row
        y = packet(row['text'], c['masked']) if c['changed'] else x
        if c['batch'] == 1:
            require(first[k]['packet'] == x['id'] and first[k]['previous'] == row['id'],
                    'First round packet changed')
        elif c['n']:
            require(x['id'] not in extra, 'Duplicate note')
            extra[x['id']] = x
        if c['changed']:
            require(y['id'] not in extra and y['id'] != x['id'], 'Duplicate mask')
            extra[y['id']] = y
        mapping[k] = dict(previous=row['id'], packet=x['id'], masked=y['id'],
                          **{s: c[s] for s in ('point', 'batch', 'n', 'after', 'changed')})
    require(len(original) == len(mapping) == 39, 'Unexpected follow-up size')
    return sorted(extra.values(), key=lambda r: token('remainder', r['id'])), mapping


def identity(create=False):
    design = stamp(ROOT_DIR / 'design.lock.json', dict(before=sha(RUN / 'metrics.lock.json'),
                                                       paper=sha(PAPER)))
    return lock(ROOT_DIR, dict(design=design, first=trace.identity(), cards=sha(CARDS),
                               materials=sha(OUT / 'materials.json'),
                               code=code('packets', 'judge', 'trace', 'remainder')),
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
    require(read(ROOT_DIR / 'links.json') == mapping, 'Dated material or number mask changed')
    sig = identity(create)
    with stage(), running():
        base = measure.register(STAGE, docs, dict(protocol=sig), create)
        if create or action == 'inputs':
            return dict(lock=base, count=len(docs), replaced=sum(bool(x['n']) for x in mapping.values()),
                        changed=sum(bool(x['changed']) for x in mapping.values()))
        if action in measure.SIGNALS:
            _, recorded = measure.run(STAGE, action, True)
            _, replay = measure.run(STAGE, action, False)
            require(recorded == replay, 'Changed model signal')
            return recorded
        require(action in ('seal', 'verify'), 'No such action')
        return measure.reconstruct(STAGE, action == 'seal')[-1]


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=['prepare', 'inputs', *measure.SIGNALS, 'seal', 'verify'])
    print(execute(cli.parse_args().action))
