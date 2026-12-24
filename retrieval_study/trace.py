"""16 post-hoc dated evidence cards. Full model packets remain local."""
import argparse
import calendar
from contextlib import contextmanager
from datetime import date
import re

from direct_study.boundary import stamp
from direct_study.common import ROOT, put, read, require, sha
from evidence_study import measure
from evidence_study import numeric_data as q
from . import blind
from .core import OUT, PREP, RUN, code, lock, token
from .judge import running
from .packets import FOLDERS, packet

ROOT_DIR = RUN / 'trace'
PAPER = ROOT / 'docs/RETRIEVAL_RECORDS.md'
CARDS = OUT / 'sources.json'
STAGE = 'trace'


def period_end(s):
    parts = list(map(int, s.split('-')))
    if len(parts) == 1:
        parts.append(12)
    if len(parts) == 2:
        parts.append(calendar.monthrange(*parts)[1])
    return date(*parts)


def protocol():
    ids = re.findall(r'^\| ([0-9a-f]{6}) \| ([ABCD]) \| (20\d\d-\d\d-\d\d) \| ([PM]) \|',
                     PAPER.read_text(encoding='utf-8'), re.M)
    require(len(ids) == len(set(t[0] for t in ids)) == 16, 'Missing case plan')
    return {k: dict(category=c, cutoff=s, basis=z) for k, c, s, z in ids}


def within(card, end):
    result = []
    for x in card['citations']:
        require(x['url'].startswith('https://') and x['brief'].replace('–', '-').isascii() and
                not re.search(r'http|<\||\|>|\b(?:SUPPORTED|REFUTED|NOT_ENOUGH_INFO|false|true)\b',
                              x['brief'], re.I), 'No URL, verdict or special token in note')
        if period_end(x['date']) < date.fromisoformat(end):
            result.append(x['brief'])
    return result


def inputs():
    cards = read(CARDS)
    plan = protocol()
    require(set(plan) == {r['id'] for r in cards} and len(cards) == 16, 'Card selection changed')
    originals = {}
    for row in read(PREP / 'quantity.json'):
        prefix = q.rank('anon', row['id'])[:6]
        if prefix in plan:
            require(prefix not in originals, 'Ambiguous public prefix')
            originals[prefix] = row
    items, mapping = [], {}
    for card in cards:
        k = card['id']
        spec = plan[k]
        answers = within(card, spec['cutoff'])
        original = originals[k]
        if answers:
            row = packet(original['text'], answers)
            items.append(row)
        else:
            row = original
        mapping[k] = dict(**spec, previous=original['id'], packet=row['id'], n=len(answers),
                          after=len(card['citations'])-len(answers))
    return sorted(items, key=lambda r: token('trace', r['id'])), mapping


def identity(create=False):
    before = stamp(ROOT_DIR / 'design.lock.json', dict(spec=sha(PAPER), blind=blind.seal()))
    return lock(ROOT_DIR, dict(before=before, cards=sha(CARDS), parent=sha(PREP / 'lock.json'),
                                code=code('packets', 'trace', 'judge')), ['links.json'], create)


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
    require(read(ROOT_DIR / 'links.json') == mapping, 'Unexpected dates')
    sig = identity(create)
    with stage(), running():
        base = measure.register(STAGE, docs, dict(protocol=sig), create)
        if create:
            return dict(input=base, count=len(docs))
        if action in measure.SIGNALS:
            _, recorded = measure.run(STAGE, action, True)
            _, replay = measure.run(STAGE, action, False)
            require(recorded == replay, 'Signal drift')
            return recorded
        require(action in ('seal', 'verify'), 'Unknown action')
        return measure.reconstruct(STAGE, action == 'seal')[-1]


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=['prepare', *measure.SIGNALS, 'seal', 'verify'])
    print(execute(cli.parse_args().action))
