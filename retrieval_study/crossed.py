"""Within-claim evidence replacements, repetition and order, holding the judge fixed."""
import argparse
from collections import Counter

from direct_study.common import F, T, U, require
from .coverage import save, selected_both
from .metrics import basic, links, pair
from .mix import ARMS
from .supplement import opened

PANELS = ('E', 'R1', 'N1', *ARMS)
CONTRASTS = (('R1', 'RN'), ('R1', 'NR'), ('RN', 'NR'), ('R1', 'RR'), ('N1', 'NN'))


def effects(grid, n):
    # Totals are differences in original binary-label matches, NOT differences in proper NEI answers.
    rr, rn, nr, nn = (grid[k] for k in ARMS)
    first = ((rn - nn) + (rr - nr)) / 2
    second = ((nr - nn) + (rr - rn)) / 2
    require(first + second == rr - nn and first - second == rn - nr, 'Inconsistent contrasts')
    return dict(first=first/n, second=second/n, interaction=(rr - rn - nr + nn)/n)


def match(v, model, arm):
    return v['pred'][model + arm] == v['truth']


def appropriate(v, model, arm):
    return v['pred'][model + arm] == (U if arm in ('N1', 'NN', 'E') else v['truth'])


def compare(seq, m, before, after):
    outcome = links(seq, m+before, m+after)
    return dict(**outcome,
                from_correct_to_false=sum(match(v, m, before) and v['truth'] == T
                                          and v['pred'][m+after] == F for v in seq),
                from_correct_to_true=sum(match(v, m, before) and v['truth'] == F
                                         and v['pred'][m+after] == T for v in seq),
                fallback_changes=sum(v['values'][before]['fallback'] !=
                                     v['values'][after]['fallback'] for v in seq) if m == 'C' else None,
                more_appropriate=sum(appropriate(v, m, after) and not appropriate(v, m, before)
                                     for v in seq),
                less_appropriate=sum(appropriate(v, m, before) and not appropriate(v, m, after)
                                     for v in seq))


def review(seq, model):
    require(seq, 'Empty mechanism set')
    scores = {a: sum(match(v, model, a) for v in seq) for a in PANELS}
    proper = {a: sum(appropriate(v, model, a) for v in seq) for a in PANELS}
    positions = effects(scores, len(seq))
    calls = {a: dict(true=sum(v['pred'][model+a] == T for v in seq),
                     false=sum(v['pred'][model+a] == F for v in seq),
                     nei=sum(v['pred'][model+a] == U for v in seq),
                     invalid=sum(v['pred'][model+a] is None for v in seq)) for a in PANELS}
    return dict(n=len(seq), original=scores, as_labeled=proper, calls=calls,
                all_four=sum(all(appropriate(v, model, a) for a in ARMS) for v in seq),
                all_seven=sum(all(appropriate(v, model, a) for a in PANELS) for v in seq),
                stuck=sum(len({v['pred'][model+a] for a in ARMS}) == 1 for v in seq),
                stable_right=sum(all(match(v, model, a) for a in ('R1', 'RN', 'NR', 'RR')) for v in seq),
                effects=positions, transitions={a+'-'+b: compare(seq, model, a, b) for a, b in CONTRASTS})


def paths(rows):
    stats = {}
    for a in PANELS:
        def route(v):
            z = v['values'][a]
            if z['fallback']:
                return {T: 'pass_S', F: 'pass_R', U: 'pass_I', None: 'pass_invalid'}[z['D']]
            return 'force_S' if z['C'] == T else 'force_R'
        stats[a] = dict(route=dict(sorted(Counter(route(v) for v in rows).items())),
                        d_nei_c_true=sum(v['pred']['D'+a] == U and v['pred']['C'+a] == T for v in rows),
                        d_nei_c_false=sum(v['pred']['D'+a] == U and v['pred']['C'+a] == F for v in rows),
                        deferred=sum(v['values'][a]['deferred'] for v in rows),
                        deferred_rows=sum(v['values'][a]['deferred'] > 0 for v in rows))
    return stats


def score(pairs):
    result = {}
    for votes, n in ((0, 347), (2, 55), (3, 13)):
        seq = selected_both(pairs, votes)
        require(len(seq) == n, 'Unplanned vote subset')
        out = {}
        for model in ('D', 'C'):
            out[model] = dict(whole=review(seq, model),
                              **{y: review([v for v in seq if v['truth'] == y], model) for y in (T, F)})
        out.update(n=n, pathways=paths(seq))
        result[str(votes)] = out
    result['intervals'] = {m+a+'-'+m+b: pair(pairs, m+a, m+b)['pair']
                           for a, b in CONTRASTS[:3] for m in ('D', 'C')}
    result['original_keys'] = {m+a: basic(pairs, m+a) for a in PANELS for m in ('D', 'C')}
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    results = score(opened()[1])
    save('crossed.json', results, cli.parse_args().create)
    print('Matched evidence conditions', {m: results['0'][m]['whole']['all_four'] for m in ('D', 'C')})
