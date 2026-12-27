"""A 60-row masked evidence check kept separate from predictions and public materials."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import bind, stamp
from .shared import F, T, U, RUN, PREP, sha, read, key, inputs, order, require, check

FOLDER = RUN / 'readback'
MAP = {'S': T, 'R': F, 'I': U, 'A': 'AMBIGUOUS'}
REASON = ('evidence', 'quotation', 'assertion', 'missing', 'medium', 'scope', 'unclear', 'conflict')
CODE = ['alignment_study/readback.py', 'alignment_study/shared.py', 'docs/ALIGNMENT_ROLES.md']


def assemble(create=False):
    all_keys = [r for r in key('claims_test')['rows'] if not r['extra']]
    sample = []
    for label in (T, F):
        sample.extend(sorted([r for r in all_keys if r['label'] == label],
                             key=lambda r: order('blind', r['id']))[:30])
    data = {r['id']: r for r in inputs('claims_test')}
    links = {}
    blind = []
    for i, r in enumerate(sorted(sample, key=lambda r: order('mix', r['doc'])), 1):
        ident = f'R{i:02d}'
        item = data[r['doc']]
        links[ident] = r['id']
        blind.append(dict(case=ident, statement=item['text'], passages=[e['answer'] for e in item['evidence']]))
    require(len(links) == len(set(links.values())) == 60, 'Lost review items')
    return stamp(FOLDER / 'spec.json', dict(source=sha(PREP / 'claims.lock.json'), code=bind(CODE),
                 cases=check(FOLDER / 'cases.json', blind, create),
                 links=check(FOLDER / 'links.json', links, create)), create)


def inspect(first, last):
    data = read(FOLDER / 'cases.json')
    for item in data[first-1:last]:
        print(item['case'], item['statement'])
        for j, r in enumerate(item['passages'], 1):
            print(f'  E{j}.', r)


def save_batch(first, batch):
    labels = read(FOLDER / 'cases.json')
    for i, (verdict, why, cites, note) in enumerate(batch, first):
        record = labels[i-1]
        require(verdict in MAP and why in REASON and len(note.strip()) >= 8 and cites
                and len(set(cites)) == len(cites) and min(cites) >= 1 and max(cites) <= len(record['passages']),
                f'Invalid note on item {i}')
        check(FOLDER / 'notes' / (record['case'] + '.json'),
              dict(case=record['case'], relation=MAP[verdict], reason=why, evidence=cites,
                   note=note, reviewer='single_agent'), True)


def complete(create=False):
    spec = assemble()
    notes = []
    for r in read(FOLDER / 'cases.json'):
        path = FOLDER / 'notes' / (r['case'] + '.json')
        item = read(path)
        require(item['case'] == r['case'] and item['relation'] in MAP.values() and
                item['reason'] in REASON and item['reviewer'] == 'single_agent' and item['evidence']
                and all(1 <= n <= len(r['passages']) for n in item['evidence']) and len(item['note']) >= 8,
                'Broken review')
        notes.append(sha(path))
    require(len(list((FOLDER / 'notes').glob('*.json'))) == len(notes) == 60, 'Missing/extra review')
    return stamp(FOLDER / 'lock.json', dict(spec=spec, records=notes), create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('action', choices=['prepare', 'seal', 'verify'])
    arg = cli.parse_args()
    print(assemble(True) if arg.action == 'prepare' else complete(arg.action == 'seal'))
