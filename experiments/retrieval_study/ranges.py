"""Optimistic ceilings over existing automatic answers, never used to pick predictions."""
import argparse
from collections import Counter

from direct_study.common import F, T, U, require
from .coverage import aligned, flip, focus, hit, save, separate
from .metrics import MODELS, compact
from .outcomes import public


def ideal(y, answers):
    require(y in (T, F) and answers and set(answers) <= {T, F, U, None}, 'Need binary ground truth')
    if y in answers:
        return y
    if U in answers:
        return U
    if None in answers:
        return None
    return answers[0]


def range_for(rows, arms, models, references):
    keys = [m+a for m in models for a in arms]
    choices = [[x['pred'][k] for k in keys] for x in rows]
    labels = [ideal(x['truth'], seq) for x, seq in zip(rows, choices, strict=True)]
    ref = [x['truth'] for x in rows]
    n = len(rows)
    unavoidable = dict(strict=sum(y == F and set(a) == {T} for y, a in zip(ref, choices)),
                       missed=sum(y == F and F not in a for y, a in zip(ref, choices)),
                       fp=sum(y == T and set(a) == {F} for y, a in zip(ref, choices)))
    stats = compact([dict(truth=y, pred={'ideal': z}) for y, z in zip(ref, labels)], 'ideal')
    require(all(stats.get(k, 0) == v for k, v in unavoidable.items()), 'Bounds are not simultaneous')
    any_right = sum(y in x for y, x in zip(ref, choices))
    all_right = sum(set(x) == {y} for y, x in zip(ref, choices))
    same = sum(len(set(x)) == 1 for x in choices)
    result = dict(n=n, keys=keys, same=same, limits=stats)
    if T in ref:
        result.update(any_right=any_right, all_right=all_right, all_wrong=n-any_right,
                      needed=max(4*n//5+1, *[compact(rows, k)['correct']+(n+19)//20
                                             for k in references]))
    # Allow neither extra missed errors nor extra true-claim rejections vs either comparator.
    minima = {'strict': ref.count(F)//10, 'missed': 3*ref.count(F)//20}
    if T in ref:
        minima['fp'] = ref.count(T)//4
    ceilings = {k: min(v, *[compact(rows, key)[k] for key in references]) for k, v in minima.items()}
    result['caps'] = ceilings
    result['over_by'] = {k: max(0, stats[k] - v) for k, v in ceilings.items()}
    if T in ref:
        result['over_by']['accuracy_shortfall'] = max(0, result['needed'] - any_right)
    result['possible_points'] = not any(result['over_by'].values())
    return result


def marked(rows, arms, marker):
    possible = {v['case']: [a for a in arms if marker(v, a)] for v in rows}
    n = len(rows)
    out = dict(n=n, arms=list(arms), any_marked=sum(bool(v) for v in possible.values()),
               all_marked=sum(len(v) == len(arms) for v in possible.values()))
    for models in ('D', 'C', 'DC'):
        out[models] = sum(any(x['pred'][m+a] == x['truth']
                              for a in possible[x['case']] for m in models) for x in rows)
    return out


def direction(v, arm):
    score = v['first'][arm]
    return 'SRI'[score.index(max(score))] if score else '-'


def orientation(rows):
    out = {}
    for tag, seq in [('all', rows), *[(y, [x for x in rows if x['truth'] == y])
                                     for y in sorted({x['truth'] for x in rows})]]:
        data = dict(n=len(seq))
        for a in ('H', 'P'):
            data[a] = dict(Counter(direction(x, a) for x in seq))
        data['direction_pairs'] = dict(sorted(Counter(direction(v, 'H') + direction(v, 'P')
                                                     for v in seq).items()))
        data['rejections'] = {m: flip(seq, lambda v: v['pred'][m+'H'] == F,
                                       lambda v: v['pred'][m+'P'] == F) for m in MODELS}
        out[tag] = data
    return out


def turnover(rows, start):
    # Counts from the full population complement the gains-only numbers on old errors.
    result = {}
    for key in ('CH', 'CP'):
        risks = {}
        for label, y, bad in [('fp', T, lambda v: v == F), ('strict', F, lambda v: v == T),
                              ('missed', F, lambda v: v != F)]:
            seq = [v for v in rows if v['truth'] == y]
            if seq:
                risks[label] = flip(seq, lambda v: bad(v['pred'][start]), lambda v: bad(v['pred'][key]))
        result[key] = risks
    return result


def lost_and_gained(rows, measure):
    return {name: orientation([r for r in rows if measure(r, first) and not measure(r, last)])
            for name, first, last in [('lost', 'H', 'P'), ('gained', 'P', 'H')]}


def old_errors(rows):
    sub = [v for v in rows if v['original']['C'] != v['truth']]
    result = {}
    for point in sorted({v['reading']['O']['point'] for v in sub}):
        part = [v for v in sub if v['reading']['O']['point'] == point]
        info = {}
        for y in (T, F):
            seq = [v for v in part if v['truth'] == y]
            info[y] = dict(n=len(seq), **{a: flip(seq, lambda v: aligned(v, a),
                                 lambda v: v['pred']['C'+a] == y) for a in ('O', 'H', 'P')})
        result[point] = info
    return result


def score(rows):
    panels = separate(rows)
    result = {}
    for group in ('main', 'binary', 'extra'):
        seq = panels[group]
        news = group != 'binary'
        base = 'O' if news else 'B'
        all_arms = ('O', 'B', 'H', 'P', 'M') if news else ('B', 'H', 'P', 'H1', 'P1')
        bounds = {scope: {m: range_for(seq, arms, m, ['D'+base, 'DP']) for m in ('D', 'C', 'DC')}
                  for scope, arms in [('three', ('B', 'H', 'P')), ('expanded', all_arms)]}
        out = dict(n=len(seq), ranges=bounds, first=orientation(seq), turnover=turnover(seq, 'C'+base))
        if group != 'extra':
            marker = aligned if news else hit
            marker_arms = ('O', 'H', 'P') if news else all_arms
            out.update(marked={label: marked(sub, marker_arms, marker)
                               for label, sub in [('all', seq), (T, [r for r in seq if r['truth'] == T]),
                                                  (F, [r for r in seq if r['truth'] == F])]},
                       direction_change=lost_and_gained(seq, marker))
        if group == 'main':
            out['by_point'] = old_errors(seq)
            out['marked']['numeric'] = marked([v for v in seq if focus(v)], marker_arms, marker)
        result[group] = out
    return result


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    info = score(public())
    save('ranges.json', info, cli.parse_args().create)
    print({g: v['ranges']['expanded']['DC']['over_by'] for g, v in info.items()})
