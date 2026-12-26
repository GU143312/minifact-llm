"""Additional blind reading: main numeric packets, hidden repeats and retrieval disagreements."""
import argparse
import sys

from direct_study.common import ROOT as REPO, U, put, read, require, sha
from evidence_study import numeric_data as q
from . import blind, packets
from .core import PREP, RUN, code, lock, token

ROOT = RUN / 'repeat'
PAPER = 'docs/RETRIEVAL_CROSSCHECK.md'
SIZES = {'quantity': ('J', 464), 'climate': ('K', 184)}
FILES = ['display.json', 'membership.json']


def dossier(name):
    tag, number = SIZES[name]
    links = read(packets.PLAN / name / 'arms.json')
    inputs = {r['id']: r for r in read(packets.FOLDERS / name / 'inputs.json')}
    todo = []
    if name == 'quantity':
        known = set(read(blind.ROOT / 'cards/membership.json').values())
        ids = [k for k in links if q.rank('anon', k)[:18] in known]
        subset = sorted(ids, key=lambda k: token('repeat', k))[:64]
        todo.extend((k, 'P') for k in ids)
        todo.extend((k, 'H') for k in subset)
    else:
        for k, ref in read(PREP / 'climate.key.json').items():
            if ref['truth'] == U:
                continue
            goals = {e['pos'] for e in ref['references'] if e['verdict'] == ref['truth']}
            if sum(bool(goals.intersection(links[k][a]['positions'])) for a in ('H', 'P')) == 1:
                todo.extend([(k, 'H'), (k, 'P')])
    require(len(todo) == len(set(todo)) == number, 'Unexpected additional reading count')
    cards, mapping = {}, {}
    for i, (k, a) in enumerate(sorted(todo, key=lambda z: token('independent-order', *z)), 1):
        sid = tag + '%03d' % i
        data = inputs[links[k][a]['packet']]
        cards[sid] = dict(text=data['text'], docs=[e['answer'] for e in data['evidence']])
        mapping[sid] = dict(id=k, arm=a)
    return cards, mapping


def card_lock(name, create=False):
    parent = packets.check(name)[1]
    body = dict(stage=name, paper=sha(REPO / PAPER), code=code('repeat', 'blind'),
                source=parent, before=blind.seal())
    return lock(ROOT / name / 'cards', body, FILES, create)


def prepare(name, create=False):
    for fn, content in zip(FILES, dossier(name), strict=True):
        path = ROOT / name / 'cards' / fn
        if create:
            put(path, content)
        require(read(path) == content, 'Different follow-up reading')
    return card_lock(name, create)


def add(name, lines):
    path = ROOT / name
    require(not (path / 'lock.json').exists(), 'Follow-up sealed')
    cards = read(path / 'cards/display.json')
    rows = [blind.parse(s, cards) for s in lines if s.strip()]
    require(rows and len({r['tag'] for r in rows}) == len(rows), 'Duplicate follow-up')
    for r in rows:
        put(path / 'notes' / (r['tag'] + '.json'), r)
    print(len(list((path / 'notes').glob('*.json'))), '/', len(cards))


def seal(name, create=False):
    path = ROOT / name
    sig = card_lock(name)
    cards = read(path / 'cards/display.json')
    files = ['notes/' + k + '.json' for k in cards]
    require(len(list((path / 'notes').glob('*.json'))) == len(files) == SIZES[name][1],
            'Missing follow-up readings')
    for k, f in zip(cards, files, strict=True):
        n = read(path / f)
        record = ' '.join([k, n['relation'] + n['point'], ''.join(map(str, n['refs'])) or '-',
                           ''.join(n['flags']) or '-', n['reason']])
        require(n == blind.parse(record, cards), 'Bad note ' + k)
    return lock(path, dict(cards=sig, reader='same_agent', n=len(cards)), files, create)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('name', choices=SIZES)
    parser.add_argument('action', choices=('prepare', 'show', 'append', 'seal', 'check'))
    parser.add_argument('start', type=int, nargs='?', default=1)
    parser.add_argument('count', type=int, nargs='?', default=10)
    args = parser.parse_args()
    if args.action == 'prepare':
        print(prepare(args.name, True))
    elif args.action == 'show':
        cards = read(ROOT / args.name / 'cards/display.json')
        for k, row in list(cards.items())[args.start-1:args.start-1+args.count]:
            print(k, row['text'])
            for i, s in enumerate(row['docs'], 1):
                print(str(i), s)
    elif args.action == 'append':
        add(args.name, sys.stdin)
    elif args.action == 'seal':
        print(seal(args.name, True))
    else:
        print(prepare(args.name), seal(args.name))
