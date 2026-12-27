"""Choose one localizer on development only. The locked choice controls all holdout inference."""
import argparse
from collections import defaultdict

import numpy as np

from direct_study.boundary import bind, stamp
from evidence_study import measure
from .compare import select as experiment, execute as prepare
from .observe import MODELS, verify, LOGS, FILES as OBS_CODE
from .segments import WORK
from .shared import T, F, U, key, object_sha, require, sha, read, check

GRID = (.01, .025, .05, .1, .15, .2, .25, .3, .4, .5, .6, .7, .75, .8, .85, .9,
        .95, .975, .99, .995, .999)
CODE = list(dict.fromkeys(OBS_CODE + ['alignment_study/select.py', 'alignment_study/compare.py',
                                     'docs/ALIGNMENT_SELECTION.md']))


def priority(y, published):
    base = y['n'] // 2
    safe = y['strict'] <= published['strict'] and y['missed'] <= published['missed']
    okay = safe and 4*y['fp'] <= base and y['u'] >= published['u']
    point = (okay and 10*y['strict'] <= base and 20*y['missed'] <= 3*base
             and y['fp'] <= published['fp'] and 5*y['correct'] > 4*y['n']
             and 20*(y['correct']-published['correct']) >= y['n'])
    return 0 if point else 1 if okay else 2 if safe else 3


def ranking(item):
    return (item['tier'], -item['correct'], item['strict'], item['missed'], -item['u'], item['fp'])


def peak(part, col):
    k = col * 2
    p = part['p'][k]
    if part['tokens']:
        p = .65*p + .35*part['tokens'][col]['score']
    return p


def document(item):
    peaks = []
    for j in range(2):
        best = max(item['predictions'], key=lambda p: peak(p, j))
        tok = best['tokens'][j] if best['tokens'] else {}
        peaks.append(dict(score=peak(best, j), interval=best['interval'], top=tok.get('top'),
                          span=tok.get('span')))
    return peaks


def decide(peaks, rule):
    return F if peaks[0]['score'] >= rule['conflict'] else U if peaks[1]['score'] >= rule['unknown'] else T


def dev_rows():
    prepare('news_dev', 'inputs')
    with experiment('news_dev'):
        values, lock = measure.run('news_dev', 'baseline')
    published = {v['id']: v['verdict'] for v in values}
    m = key('news_dev')
    main = set(m['pairs']) | set(m['pairs'].values())
    rows = [x for x in m['rows'] if x['id'] in main or x['label'] == U]
    counts = tally(rows, [published[r['doc']] for r in rows])
    return rows, counts, lock


def tally(rows, predictions):
    cells = list(zip([r['label'] for r in rows], predictions, strict=True))
    return dict(n=sum(y != U for y, _ in cells), correct=sum(y == x != U for y, x in cells),
                strict=sum(y == F and x == T for y, x in cells), missed=sum(y == F and x != F for y, x in cells),
                fp=sum(y == T and x == F for y, x in cells), u=sum(y == x == U for y, x in cells),
                n_u=sum(y == U for y, _ in cells))


def grid(name, peaks, rows, published):
    pairs = [peaks[r['doc']] for r in rows]
    result = []
    for f in GRID:
        for u in GRID:
            rule = dict(model=name, conflict=f, unknown=u)
            y = tally(rows, [decide(p, rule) for p in pairs])
            result.append(dict(**rule, **y, tier=priority(y, published)))
    return result


def choose(create=False):
    dev, baseline, lock = dev_rows()
    all_results, selected = [], []
    provenance = {}
    for m in MODELS:
        scores = {v['id']: document(v) for v in verify('news_dev', m)}
        provenance[m] = sha(LOGS / 'news_dev' / m / 'lock.json')
        results = grid(m, scores, dev, baseline)
        selected.append(min(results, key=ranking))
        all_results.extend(results)
    best = min(selected, key=ranking)
    joint = min((s for s in selected if s['model'].startswith('joint')), key=ranking)
    basic = min((s for s in selected if s['model'].startswith('plain')), key=ranking)
    twin = 'plain' + joint['model'][-1]
    run = list(dict.fromkeys(['frozen', joint['model'], basic['model'], twin]))
    require(best['model'] in run, 'Unregistered winner')
    if create:
        print('D', baseline)
        for s in selected:
            print(s)
        print('winner', best['model'], 'passes point gates', sum(x['tier'] == 0 for x in all_results))
    log = check(WORK / 'grid.json', all_results, create)
    return stamp(WORK / 'choice.json', dict(sources=bind(CODE), development=provenance, baseline=baseline,
                baseline_seal=lock, selected=selected, main=best['model'], run=run, joint=joint['model'],
                plain=basic['model'], twin=twin, grid=log), create)


def choices():
    spec = read(WORK / 'choice.json')
    require(spec['sources'] == bind(CODE) and sha(WORK / 'grid.json') == spec['grid'], 'Altered plan')
    return spec


def projections(phase, names=None):
    spec = choices()
    candidates = {r['model']: r for r in spec['selected']}
    names = names or ([spec['main']] if phase not in ('news_test', 'news_reserve') else spec['run'])
    table = {}
    for m in names:
        by = {r['id']: document(r) for r in verify(phase, m)}
        table[m] = {k: dict(label=decide(peak, candidates[m]), peaks=peak) for k, peak in by.items()}
    return table


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(choose(cli.parse_args().create))
