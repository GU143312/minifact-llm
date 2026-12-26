"""Blinded H material reading. Publication never includes the private texts or reasons."""
import argparse
import re
import sys

from direct_study.common import put, read, require
from evidence_study import numeric_data as q
from .core import PREP, RUN, code, lock, token
from .search import SEARCH, choose, signature

ROOT = RUN / 'blind'
N = 400
FLAGS = 'VCX'
POINTS = 'NUYGQCLED'


def dossier():
    # Only membership is retained. The join with the previous grades happens after the notes seal.
    panel = {v['case'] for v in read(q.PUBLIC / 'news_cases.json') if v['panel'] == 'main'}
    sources = read(PREP / 'quantity.json')
    ranks = read(SEARCH / 'quantity/ranking.json')
    docs = read(PREP / 'quantity.pool.json')
    rows = []
    for row in sources:
        k = row['id']
        cid = q.rank('anon', k)[:18]
        if cid not in panel:
            continue
        pos = choose(docs, ranks[k]['relevance'])
        rows.append((cid, dict(text=row['text'], docs=[docs[i] for i in pos])))
    rows.sort(key=lambda pair: token('reading-H', pair[0]))
    require({cid for cid, _ in rows} == panel and len(rows) == len(panel) == N, 'Wrong reading set')
    tag = [f'Z{i+1:03d}' for i in range(N)]
    return dict(zip(tag, (x for _, x in rows))), dict(zip(tag, (cid for cid, _ in rows)))


def packet_lock(create=False):
    return lock(ROOT / 'cards', dict(code=code('blind'), source=signature('quantity')),
                ['display.json', 'membership.json'], create)


def prepare(create=False):
    cards, keys = dossier()
    for name, content in [('display', cards), ('membership', keys)]:
        p = ROOT / 'cards' / (name + '.json')
        if create:
            put(p, content)
        require(read(p) == content, 'Dossier has changed')
    return packet_lock(create)


def display(start, count):
    cards = read(ROOT / 'cards/display.json')
    for k, item in list(cards.items())[start-1:start-1+count]:
        print(k, item['text'])
        for i, text in enumerate(item['docs'], 1):
            print(f'{i}.', text)


def parse(line, cards):
    # Tag, relation+point, material positions, flags (-, V repeated allegation, C verdict phrasing,
    # X unresolved internal conflict), short Chinese note.
    fields = line.strip().split(maxsplit=4)
    require(len(fields) == 5, 'Expected five fields')
    k, mark, refs, flags, note = fields
    require(k in cards and len(mark) == 2 and mark[0] in 'SRIA' and mark[1] in POINTS,
            'Unknown reading ' + k)
    require((refs == '-' and mark[0] in 'IA') or (re.fullmatch('[123]{1,3}', refs) and
            len(set(refs)) == len(refs) and max(map(int, refs)) <= len(cards[k]['docs'])),
            'Bad citation ' + k)
    require(flags == '-' or (set(flags) <= set(FLAGS) and len(set(flags)) == len(flags)),
            'Bad flag ' + k)
    require(5 <= len(note) <= 180 and re.search('[一-龥]', note), 'Need a reason ' + k)
    return dict(tag=k, relation=mark[0], point=mark[1],
                refs=[] if refs == '-' else list(map(int, refs)),
                flags=[] if flags == '-' else sorted(flags), reason=note)


def append(lines):
    require(not (ROOT / 'lock.json').exists(), 'Already sealed')
    cards = read(ROOT / 'cards/display.json')
    notes = [parse(s, cards) for s in lines if s.strip()]
    require(notes and len({r['tag'] for r in notes}) == len(notes), 'Empty/duplicate batch')
    for row in notes:
        put(ROOT / 'notes' / (row['tag'] + '.json'), row)
    print(len(list((ROOT / 'notes').glob('*.json'))), '/', N)


def seal(create=False):
    sig = packet_lock()
    cards = read(ROOT / 'cards/display.json')
    entries = ['notes/' + k + '.json' for k in cards]
    require(len(entries) == len(list((ROOT / 'notes').glob('*.json'))) == N, 'Missing notes')
    rows = [read(ROOT / f) for f in entries]
    for k, n in zip(cards, rows, strict=True):
        line = ' '.join([k, n['relation'] + n['point'], ''.join(map(str, n['refs'])) or '-',
                         ''.join(n['flags']) or '-', n['reason']])
        require(n == parse(line, cards), 'Note mismatch ' + k)
    return lock(ROOT, dict(cards=sig, reader='one_agent', n=N), entries, create)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=('prepare', 'show', 'append', 'seal', 'check'))
    parser.add_argument('start', type=int, nargs='?', default=1)
    parser.add_argument('count', type=int, nargs='?', default=10)
    args = parser.parse_args()
    if args.action == 'prepare':
        print(prepare(True))
    elif args.action == 'show':
        display(args.start, args.count)
    elif args.action == 'append':
        append(sys.stdin)
    elif args.action == 'seal':
        print(seal(True))
    else:
        print(prepare(), seal())
