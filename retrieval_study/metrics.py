"""Scoring, paired risk bounds and matched controls, computed only from the compact release."""
import argparse
from collections import Counter

from accuracy_study.design import counts
from direct_study.common import F, T, U, read, require
from direct_study.metrics import compare, risk_only
from .core import OUT
from .coverage import aligned, flip, focus, hit, save, selected_both, separate
from .outcomes import public

MODELS = ('D', 'C')
NEWS = ('O', 'B', 'H', 'P', 'M')
CLIMATE = ('B', 'H', 'P', 'H1', 'P1', 'Q1', 'L1', 'E')
CHANGE = (('B', 'H'), ('H', 'P'))


def method_names(arms):
    return [m + a for a in arms for m in MODELS]


def compact(rows, key):
    """An outcome table for any subset. Never infer accuracy from negative-only stress tests."""
    y = [r['truth'] for r in rows]
    v = [r['pred'][key] for r in rows]
    require(set(v) <= {T, F, U, None}, 'Invalid prediction')
    if set(y) == {F, T}:
        return counts(y, v)
    if set(y) == {F}:
        return risk_only(v)
    require(set(y) <= {U} or set(y) <= {T}, 'Mixed evaluation targets')
    return dict(n=len(v), returned_true=v.count(T), returned_false=v.count(F),
                abstain=v.count(U), invalid=v.count(None), decided=v.count(T)+v.count(F))


def basic(rows, key):
    table = compact(rows, key)
    if key != 'guard':
        table.update(fallback=sum(v['values'][key[1:]]['fallback'] for v in rows),
                     deferred=sum(v['values'][key[1:]]['deferred'] for v in rows))
    if 'correct' in table:
        table.update(true_correct=table['correct'] - table['refuted'] + table['missed'],
                     false_correct=table['refuted'] - table['missed'])
    return table


def pair(rows, before, after, *, group='publisher'):
    y = [r['truth'] for r in rows]
    d, c = ([r['pred'][k] for r in rows] for k in (before, after))
    safe = after == 'guard' and before == ('DO' if 'O' in rows[0]['chosen'] else 'DB')
    result = compare(y, d, c, [r[group] for r in rows], only_false=safe)
    result.update(reference=before, candidate_key=after, grouping=group)
    p = result['pair']
    for k in ('strict', 'missed'):
        delta = p['risk_changes'][k]
        delta['upper_row'] = p['delta_ci95_per_row'][k][1]
        delta['upper_group'] = p['delta_ci95'][k][1]
        result['checks'][k+'_uncertainty'] = delta['pointwise_guarantee'] or (
            delta['nonincrease_supported'] and delta['upper_row'] <= 0)
    if T in y:
        result['checks']['lower_row_positive'] = p['delta_ci95_per_row']['accuracy'][0] > 0
    result['all_numerical'] = all(result['checks'].values())
    return result


def links(rows, left, right):
    """Paired label changes, explicit wins and losses independent of total accuracy."""
    changes = flip(rows, lambda x: x['pred'][left] == x['truth'], lambda x: x['pred'][right] == x['truth'])
    changes.update(changed=sum(v['pred'][left] != v['pred'][right] for v in rows))
    return changes


def labels(rows, key):
    return {y: compact([v for v in rows if v['truth'] == y], key) for y in (T, F)}


def cells(rows, arm, model, available):
    key = model+arm
    result = flip(rows, lambda x: available(x, arm), lambda x: x['pred'][key] == x['truth'])
    return dict(n=result['n'], evidence_and_right=result['both'], evidence_but_wrong=result['lost'],
                right_without_match=result['gained'], neither=result['neither'])


def evidence_table(rows, arms, marker):
    out = {}
    for key in method_names(arms):
        model, a = key[0], key[1:]
        table = cells(rows, a, model, marker)
        table.update(by_truth={y: cells([r for r in rows if r['truth'] == y], a, model, marker)
                               for y in (T, F)})
        out[key] = table
    return out


def strata(rows, a, b, measure):
    out = {}
    for tag, bit in [('both', (True, True)), ('lost', (True, False)),
                     ('gained', (False, True)), ('neither', (False, False))]:
        seq = [x for x in rows if (measure(x, a), measure(x, b)) == bit]
        out[tag] = dict(n=len(seq), supported=sum(x['truth'] == T for x in seq),
                        methods={k: labels(seq, k) for k in method_names((a, b))},
                        changes={m: links(seq, m+a, m+b) for m in MODELS})
    require(sum(v['n'] for v in out.values()) == len(rows), 'Strata overlap')
    return out


def section(rows, origin, arms, group='publisher'):
    methods = {k: basic(rows, k) for k in [*method_names(arms), 'guard']}
    base = 'D' + origin
    contrasts = [(base, 'CP'), ('DP', 'CP'), (base, 'guard')]
    diagnostics = [(m+a, m+b) for a, b in CHANGE for m in MODELS]
    if origin == 'O':
        diagnostics.extend([('CO', 'CH'), ('CO', 'CM'), ('CO', 'CP')])
    else:
        diagnostics.extend([(m+'Q1', m+'L1') for m in MODELS])
        diagnostics.extend([(m+a+'1', m+a) for m in MODELS for a in ('H', 'P')])
    pairs = {a+'-'+b: pair(rows, a, b, group=group) for a, b in contrasts}
    side = {a+'-'+b: links(rows, a, b) for a, b in diagnostics}
    if set(r['truth'] for r in rows) == {F}:
        # Keep this a risk panel, even when the number of comparisons is small.
        side = {a+'-'+b: {kind: flip(rows, lambda x: bad(x['pred'][a]), lambda x: bad(x['pred'][b]))
                          for kind, bad in [('strict', lambda t: t == T), ('missed', lambda t: t != F)]}
                for a, b in diagnostics}
    return dict(n=len(rows), groups=len({v[group] for v in rows}), methods=methods, primary=pairs,
                diagnostic=side, both_bases_pass=all(pairs[k+'-CP']['all_numerical'] for k in (base, 'DP')))


def controls(rows):
    sets = {}
    for votes in (0, 2, 3):
        seq = selected_both(rows, votes)
        methods = method_names(('E', 'N1', 'R1', 'H1', 'P1', 'Q1', 'L1', 'B', 'H', 'P'))
        table = {k: compact(seq, k) for k in methods}
        diffs = {m+left+'-'+m+right: links(seq, m+left, m+right)
                 for m in MODELS for left, right in (('N1', 'R1'), ('E', 'R1'), ('P1', 'R1'))}
        # All branches see a single sentence except E, B, H and P.
        matched = {m: dict(
            neutral_abstain=sum(x['pred'][m+'N1'] == U for x in seq),
            empty_abstain=sum(x['pred'][m+'E'] == U for x in seq),
            both_right=sum(x['pred'][m+'N1'] == U and x['pred'][m+'R1'] == x['truth'] for x in seq),
            neutral_same_label=sum(x['pred'][m+'N1'] == x['truth'] for x in seq),
            true_when_refuted=sum(x['pred'][m+'R1'] == T and x['truth'] == F for x in seq),
            false_when_supported=sum(x['pred'][m+'R1'] == F and x['truth'] == T for x in seq))
                   for m in MODELS}
        sets[str(votes)] = dict(n=len(seq), truth=dict(Counter(v['truth'] for v in seq)),
                                methods=table, paired=diffs, neutral_checks=matched)
    seq = selected_both(rows)
    sets['paired'] = {m+left+'-'+m+'R1': pair(seq, m+left, m+'R1')['pair']
                      for left in ('E', 'N1') for m in MODELS}
    return sets


def regression(rows):
    old = [r for r in rows if focus(r)]
    fp = [r for r in rows if r['truth'] == T and r['original']['C'] == F]
    reverse = [r for r in rows if r['truth'] == F and r['original']['C'] == T]
    result = {}
    for group, seq in [('numeric', old), ('fp', fp), ('strict', reverse)]:
        result[group] = dict(
            n=len(seq), by_key={k: labels(seq, k) for k in [*method_names(NEWS), 'guard']},
            evidence=evidence_table(seq, ('O', 'H', 'P'), aligned))
    result['by_point'] = {}
    for point in sorted({x['reading']['O']['point'] for x in rows}):
        seq = [x for x in rows if x['reading']['O']['point'] == point]
        result['by_point'][point] = {k: labels(seq, k) for k in ('DO', 'CO', 'DP', 'CH', 'CP')}
    return result


def component_check(rows):
    size = Counter(r['cluster'] for r in rows)
    largest = size.most_common(1)[0][0]
    outside = [r for r in rows if r['cluster'] != largest]
    models = ('DB', 'DP', 'CP', 'CH', 'guard')
    return dict(n=len(rows), groups=len(size), maximum=size[largest],
                clustered={k: pair(rows, k, 'CP', group='cluster') for k in ('DB', 'DP')},
                excluding_largest=dict(n=len(outside), methods={k: compact(outside, k) for k in models},
                                       paired={k: pair(outside, k, 'CP', group='cluster')
                                               for k in ('DB', 'DP')}))


def score(rows):
    panel = separate(rows)
    main, extra, binary, nei = (panel[k] for k in ('main', 'extra', 'binary', 'nei'))
    u = {s: compact(nei, s) for s in [*method_names((*CLIMATE, 'N1')), 'guard']}
    news, negatives = (section(seq, 'O', NEWS) for seq in (main, extra))
    climate = section(binary, 'B', CLIMATE)
    news.update(joint=evidence_table(main, ('O', 'H', 'P'), aligned),
                gained_lost={a+b: strata(main, a, b, aligned)
                             for a, b in [('O', 'H'), ('O', 'P'), ('H', 'P')]},
                errors=regression(main))
    climate.update(joint=evidence_table(binary, [a for a in CLIMATE if a != 'E'], hit),
                   gained_lost={a+b: strata(binary, a, b, hit) for a, b in CHANGE},
                   controls=controls(binary), sensitivity=component_check(binary))
    return dict(main=news, extra=negatives, binary=climate, nei=u,
                news_numeric_pass=news['both_bases_pass'] and negatives['both_bases_pass'],
                climate_numeric_pass=climate['both_bases_pass'], promoted=False)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    stats = score(public())
    save('metrics.json', stats, cli.parse_args().create)
    print('P+C', {name: stats[name]['methods']['CP'] for name in ('main', 'extra', 'binary', 'nei')
                  if name != 'nei'})
