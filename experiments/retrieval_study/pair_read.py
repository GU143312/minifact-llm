"""A separate single-reader cross-check of both sentences for the unanimous-pair subset."""
import argparse
from collections import Counter
import sys

from direct_study.common import F, T, U, ROOT, put, read, require, sha
from . import blind, mix
from .core import OUT, RUN, code, lock, token
from .coverage import save, selected_both, separate
from .packets import FOLDERS, PLAN, check

ROOT_DIR = RUN/'pairs'
PAPER = ROOT/'docs/RETRIEVAL_PAIR_READ.md'
LABEL = {T: 'S', F: 'R', U: 'I'}


def prepare(create=False):
    init = check('climate')[1]
    items = {r['id']: r for r in read(FOLDERS/'climate/inputs.json')}
    refs = read(PLAN/'climate/arms.json')
    pool = selected_both(separate(read(OUT/'materials.json'))['binary'], 2)
    jobs = [(v['case'], a) for v in pool for a in ('N1', 'R1')]
    require(len(set(jobs)) == len(jobs) == 110, 'Unexpected sample')
    work, key = {}, {}
    for i, (k, a) in enumerate(sorted(jobs, key=lambda j: token('pairs', *j)), 1):
        item = items[refs['V-'+k][a]['packet']]
        require(len(item['evidence']) == 1, 'Expected one sentence')
        tag = f'V{i:03d}'
        key[tag] = [k, a]
        work[tag] = dict(text=item['text'], docs=[item['evidence'][0]['answer']])
    for filename, content in [('work.json', work), ('key.json', key)]:
        path = ROOT_DIR/'input'/filename
        if create:
            put(path, content)
        require(read(path) == content, 'Review input drift')
    return lock(ROOT_DIR/'input', dict(paper=sha(PAPER), signed=init, mix=mix.identity(),
                materials=sha(OUT/'materials.json'), after=sha(RUN/'binding/lock.json'),
                code=code('pair_read', 'mix', 'coverage', 'blind')), ['work.json', 'key.json'], create)


def append(lines):
    require(not (ROOT_DIR/'lock.json').exists(), 'Already sealed')
    cards = read(ROOT_DIR/'input/work.json')
    rows = [blind.parse(line, cards) for line in lines if line.strip()]
    require(rows and len({r['tag'] for r in rows}) == len(rows), 'Duplicate note')
    require(all(not (ROOT_DIR/'notes'/(r['tag']+'.json')).exists() for r in rows), 'Already recorded')
    for row in rows:
        put(ROOT_DIR/'notes'/(row['tag']+'.json'), row)
    print(len(list((ROOT_DIR/'notes').glob('*.json'))), '/', len(cards))


def seal(create=False):
    base = prepare()
    cards = read(ROOT_DIR/'input/work.json')
    paths = ['notes/'+k+'.json' for k in cards]
    require(len(list((ROOT_DIR/'notes').glob('*.json'))) == len(paths), 'Missing note')
    for tag, path in zip(cards, paths, strict=True):
        v = read(ROOT_DIR/path)
        line = ' '.join([tag, v['relation']+v['point'], ''.join(map(str, v['refs'])) or '-',
                         ''.join(v['flags']) or '-', v['reason']])
        require(blind.parse(line, cards) == v, 'Bad single-sentence note')
    sig = lock(ROOT_DIR, dict(input=base, reader='one_agent'), paths, create)
    cases = {}
    for tag, (k, a) in read(ROOT_DIR/'input/key.json').items():
        v = read(ROOT_DIR/'notes'/(tag+'.json'))
        cases.setdefault(k, {})[a] = dict(relation=v['relation'], point=v['point'])
    save('pair_read.json', dict(seal=sig, cases=cases), create)
    return sig


def subset(rows, notes, votes):
    seq = selected_both(rows, votes)
    def note(v, a):
        return notes[v['case']][a]['relation']
    r = lambda v: note(v, 'R1') == LABEL[v['truth']]
    n = lambda v: note(v, 'N1') == 'I'
    report = dict(n=len(seq), same_r=sum(map(r, seq)), same_n=sum(map(n, seq)),
                  matrix={a: {y: dict(Counter(note(v, a) for v in seq if v['truth'] == y))
                              for y in (T, F)} for a in ('R1','N1')},
                  missing_on_r=dict(Counter(notes[v['case']]['R1']['point'] for v in seq if not r(v))))
    return report, [v for v in seq if r(v) and n(v)]


def score(pairs, notes):
    from .crossed import appropriate
    expected = {v['case'] for v in selected_both(pairs, 2)}
    require(notes.keys() == expected and len(notes) == 55 and
            all(set(x) == {'R1', 'N1'} and all(set(z) == {'relation', 'point'} and
                z['relation'] in set('SRIA') and z['point'] in blind.POINTS
                for z in x.values()) for x in notes.values()), 'Wrong single-sentence subset')
    out = {}
    for votes in (2, 3):
        info, both = subset(pairs, notes, votes)
        info.update(both=len(both), supported=sum(v['truth'] == T for v in both))
        for m in ('D', 'C'):
            def correct(arms):
                return sum(all(appropriate(v, m, a) for a in arms) for v in both)
            info[m] = dict(r=correct(['R1']), n=correct(['N1']), both=correct(['R1', 'N1']),
                           grid=correct(mix.ARMS))
        out[str(votes)] = info
    return out


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action', choices=('prepare', 'add', 'seal', 'check', 'summarize', 'verify'))
    action = cli.parse_args().action
    if action == 'prepare':
        print(prepare(True))
    elif action == 'add':
        append(sys.stdin)
    elif action in ('seal', 'check'):
        print(seal(action == 'seal'))
    else:
        from .supplement import opened
        result = score(opened()[1], read(OUT/'pair_read.json')['cases'])
        save('pair_report.json', result, action == 'summarize')
        print(result)
