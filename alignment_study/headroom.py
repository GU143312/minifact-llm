"""Post-hoc perfect-correction bounds. Label access here is for diagnosis only."""
from argparse import ArgumentParser
from collections import Counter

from .diagnose import AMBIG, minimum
from .shared import F, T, U, OUT, read, require, check
from .stats import table, summarize

RESULT = OUT / 'metrics' / 'headroom.json'


def report(claims, notes):
    rows = [r for r in claims if not r['extra']]
    pending = {r['id']: r for r in notes}
    require(len(rows) == len({r['id'] for r in rows}) and
            len(pending) == len(notes) and
            set(pending) == {r['id'] for r in rows if 'review' not in r},
            'Expected one reading per paired claim')
    baseline = summarize(rows, 'D')
    y = [r['truth'] for r in rows]
    votes = [r['main']['score'] for r in rows]
    require(set(y) == {T, F} and set(votes) <= {T, F}, 'Expected binary score comparison')
    eligible = {k: set() for k in ['observed', 'aligned', 'numeric', 'scope', 'not_missing']}
    causes = {T: Counter(), F: Counter()}
    for i, (row, truth, prediction) in enumerate(zip(rows, y, votes, strict=True)):
        item = row['review'] if 'review' in row else pending[row['id']]
        relation = item['relation']
        require(relation in (T, F, U, AMBIG) and isinstance(row['number'], bool),
                'Unknown relation or numeric marker')
        cause = item['reason'] if relation == U else (
            'ambiguous' if relation == AMBIG else 'aligned' if relation == truth else 'opposite')
        if truth != prediction:
            causes[truth][cause] += 1
        if row['number']:
            eligible['numeric'].add(i)
        if relation == truth:
            eligible['aligned'].add(i)
        if relation != U:
            eligible['not_missing'].add(i)
        elif cause == 'scope':
            eligible['scope'].add(i)
    for family in ['numeric', 'scope']:
        eligible[family + '_or_aligned'] = eligible[family] | eligible['aligned']
    bounds = {}
    for name, subset in eligible.items():
        corrected = [truth if i in subset else v for i, (truth, v) in enumerate(zip(y, votes, strict=True))]
        stats = table(y, corrected)
        fixed = sum(y[i] != votes[i] for i in subset)
        require(stats['correct'] == len(y) - sum(sum(d.values()) for d in causes.values()) + fixed,
                'Lost or double-counted an error')
        bounds[name] = dict(eligible=len(subset), fixed=fixed, correct=stats['correct'],
                            strict=stats['strict'], missed=stats['missed'], fp=stats['fp'],
                            remaining=minimum(stats, baseline))
    return dict(n=len(rows), errors={k: dict(c) for k, c in causes.items()}, scenarios=bounds)


def publish(create=False):
    result = report(read(OUT/'decisions/claims_test.json'), read(OUT/'decisions/basis.json'))
    require(result['n'] == 304 and
            result['scenarios']['observed']['remaining'] ==
            read(OUT/'diagnosis.json')['claims_test']['corrections']['score'],
            'Does not match original diagnosis')
    return check(RESULT, result, create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(publish(cli.parse_args().create))
