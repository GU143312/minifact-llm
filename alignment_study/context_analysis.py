"""Score controlled interventions without treating the original verdict as a decoy label."""
import argparse
from collections import Counter, defaultdict

import numpy as np

from . import context, context_check, stats
from .context_check import ALL, FOLDER, PHASE, READERS, SIMPLE
from .outcomes import clean_id
from .shared import T, F, U, OUT, SEED, sha, key, read, require, check

ALTS = ('changed', 'near', 'blank')


def assemble():
    context_check.access()
    receipt = read(FOLDER/'predictions.lock.json')
    require(receipt['design'] == sha(FOLDER/'design.json')
            and receipt['data'] == sha(FOLDER/'predictions.json'), 'Unsealed context run')
    primary = read(OUT/'decisions/claims_test.json')
    control = read(FOLDER/'predictions.json')
    lite = read(FOLDER/'simple.json')
    source = {clean_id(r['id']): r for r in key('claims_test')['rows']}
    decoys = {clean_id(r['id']): r for r in key(PHASE)['rows']}
    review = {}
    for f in (FOLDER/'notes').glob('*.json'):
        note = read(f)
        review[clean_id(note['id'])] = note['relation']
    require(len(primary) == len(source) == 881 and len(decoys) == 304 and len(review) == 60,
            'Incomplete control cohort')
    rows = []
    def merge(scores, k):
        return {**{m: scores[m] for m in READERS}, **lite[k]}
    for r in primary:
        sid = r['id']
        orig = source[sid]
        row = {k: r[k] for k in ('id', 'group', 'truth', 'extra', 'size')}
        require(orig['label'] == row['truth'] and orig['extra'] == row['extra'], 'Original key mismatch')
        row['main'] = merge(r['main'], orig['doc'])
        if not r['extra']:
            change = decoys[sid]
            require(change['original'] == orig['doc'] and change['before'] == row['size']
                    and not r['changed_overlap'], 'Changed control binding')
            row.update(after=change['after'], overlap=change['overlap'], donor=clean_id(change['donor']),
                       check=review.get(sid), changed=merge(r['changed'], orig['swap']))
            for v in ('near', 'blank'):
                k = change[v]
                row[v] = merge(control[k], k)
        rows.append(row)
    return rows


def interval(rows):
    grouped = defaultdict(list)
    for r in rows:
        grouped[r['group']].append(r)
    require(grouped and all(len(g) == 2 and {r['truth'] for r in g} == {T, F} for g in grouped.values()),
            'Must draw T/F pairs')
    rates = np.array([[sum(r['truth'] == r['main'][m] for r in g)/2. for m in SIMPLE]
                      for g in grouped.values()])
    rng = np.random.default_rng(SEED)
    draws = rng.integers(0, len(grouped), size=(10000, len(grouped)))
    lows, highs = np.quantile(rates[draws].mean(axis=1)-.5, [.025, .975], axis=0)
    return {m: dict(delta=float(rates[:, j].mean()-.5), ci95=[float(lows[j]), float(highs[j])])
            for j, m in enumerate(SIMPLE)}


def stability(rows, method, view):
    """Preservation/flip counts, including the two directions of classification errors."""
    a = [r['main'][method] for r in rows]
    b = [r[view][method] for r in rows]
    valid = (T, F)
    names = stats.VOTE
    require(set(a+b) <= set(names), 'Unknown verdict')
    matrix = Counter(zip(a, b))
    def hits(y):
        return sum(r['truth'] == r[view][method] == y for r in rows)
    def kept(y):
        return sum(r['truth'] == r[view][method] == r['main'][method] == y for r in rows)
    initial = sum(r['truth'] == r['main'][method] for r in rows)
    return dict(n=len(a), initial=initial, T=b.count(T), F=b.count(F), U=b.count(U), invalid=b.count(None),
                same=sum(matrix[x,x] for x in names), same_decision=sum(matrix[x,x] for x in valid),
                initial_decisions=sum(a.count(y) for y in valid), reversed=matrix[T,F]+matrix[F,T],
                lost=sum(matrix[x,z] for x in valid for z in [None,U]),
                gained=sum(matrix[z,x] for x in valid for z in [None,U]),
                coincident_true=hits(T), coincident_false=hits(F),
                previously_correct_unchanged=kept(T)+kept(F), kept_true=kept(T), kept_false=kept(F),
                transitions={names[x]: {names[z]: matrix[x,z] for z in names} for x in names})


def material(rows):
    return {v: {m: stability(rows, m, v) for m in ALL} for v in ALTS}


def report(rows, primary):
    old = {r['id']: r for r in primary}
    main = [r for r in rows if not r['extra']]
    extra = [r for r in rows if r['extra']]
    items = {r['id']: r for r in main}
    require(len(items) == len(main) == 304 and len(extra) == 577
            and len(old) == len(rows) and {r['id'] for r in rows} == set(old)
            and {r['donor'] for r in main} == set(items), 'Missing or repeated IDs')
    for r in rows:
        orig = old[r['id']]
        require(all(r[k] == orig[k] for k in ('group', 'truth', 'extra', 'size')), 'Wrong original mapping')
        for v in (('main',) if r['extra'] else ('main', *ALTS)):
            require(set(r[v]) == set(ALL) and set(r[v].values()) <= set(stats.VOTE)
                    and all(r[v][m] in (T,F) for m in SIMPLE), 'Missing method or invalid prediction')
            if v in ('main', 'changed'):
                require(all(r[v][m] == orig[v][m] for m in READERS), 'Inconsistent original judgment')
        if r['extra']:
            continue
        donor = items[r['donor']]
        require(r['donor'] != r['id'] and donor['size'] == r['after'] and r['overlap'] >= 1
                and (r['check'] is not None) == ('review' in orig)
                and r['check'] in {None, *context.readback.MAP.values()}, 'Invalid topic control')
        require(all(r[v]['claim_words'] == r['main']['claim_words'] for v in ALTS)
                and r['near']['source_words'] == donor['main']['source_words'],
                'One-sided baseline used the other side')
    require(len({r['blank']['source_words'] for r in main}) == 1, 'Placeholder drift')
    same = [r for r in main if r['after'] == r['size']]
    checked = [r for r in main if r['check']]
    insufficient = [r for r in checked if r['check'] == U]
    require(len(checked) == 60 and len(same) == 103, 'Review or matched panel count drift')
    by_size = {}
    for name, data in (('paired', main), ('extra', extra)):
        by_size[name] = {str(n): dict(T=sum(r['size'] == n and r['truth'] == T for r in data),
                                     F=sum(r['size'] == n and r['truth'] == F for r in data))
                         for n in sorted({r['size'] for r in data})}
    return dict(paired=stats.distributions(main, SIMPLE), ci_vs_half=interval(main),
                extra=stats.cohort(extra, ('D', *SIMPLE), 'D')['counts'], size=by_size,
                shared_words=dict(Counter(str(r['overlap']) for r in main)),
                interventions=material(main), same_size=material(same),
                check=dict(Counter(r['check'] for r in checked)),
                review=material(checked), reviewed_insufficient=material(insufficient))


def publish(create=False):
    rows = assemble()
    results = report(rows, read(OUT/'decisions/claims_test.json'))
    return dict(rows=check(OUT/'decisions/context_test.json', rows, create),
                metrics=check(OUT/'metrics/context_test.json', results, create))


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(publish(cli.parse_args().create))
