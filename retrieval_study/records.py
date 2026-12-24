"""Dated evidence, original packets and masks, with no adjudication of the source keys."""
import argparse
from collections import Counter

from direct_study.common import F, T, U, require
from .coverage import save
from .supplement import opened


LABEL = {T: 'S', F: 'R', U: 'I', None: '-'}
COLUMNS = ('O', 'H', 'P', 'X', 'Z')


def judgment(v, key='grade'):
    return v['record']['card'][key]


def tables(rows, key):
    identified = [v for v in rows if judgment(v, key) in ('S', 'R')]
    return dict(counts={t: sum(judgment(v, key) == t for v in rows) for t in 'SRIA'},
                direct=len(identified),
                agree=sum(judgment(v, key) == LABEL[v['truth']] for v in identified),
                conflict=[v['case'][:6] for v in identified if judgment(v, key) != LABEL[v['truth']]])


def distribution(rows, m, arm):
    correct = lambda v: v['pred'][m + arm] == v['truth']
    decisive = lambda v: judgment(v) in ('S', 'R')
    return dict(match=sum(correct(v) for v in rows),
                released_false=sum(v['truth'] == F and v['pred'][m+arm] == T for v in rows),
                missed_false=sum(v['truth'] == F and v['pred'][m+arm] != F for v in rows),
                rejected_true=sum(v['truth'] == T and v['pred'][m+arm] == F for v in rows),
                insufficient=sum(v['pred'][m+arm] == U for v in rows),
                invalid=sum(v['pred'][m+arm] is None for v in rows),
                agrees_with_dated_direction=sum(decisive(v) and
                    LABEL[v['pred'][m+arm]] == judgment(v) for v in rows),
                original_matches_in_unresolved=sum(not decisive(v) and correct(v) for v in rows))


def moves(rows, m, a, b):
    changed = [v for v in rows if v['pred'][m+a] != v['pred'][m+b]]
    tracks = Counter(LABEL[v['pred'][m+a]] + LABEL[v['pred'][m+b]] for v in changed)
    return dict(n=len(rows), changed=len(changed), directions=dict(sorted(tracks.items())),
                to_original_label=sum(v['pred'][m+b] == v['truth'] for v in changed),
                away_from_original_label=sum(v['pred'][m+a] == v['truth'] for v in changed),
                changed_on_decisive=sum(judgment(v) in 'SR' for v in changed),
                changed_conditional_only=sum(judgment(v) in 'IA' and
                    judgment(v, 'conditional') in 'SR' for v in changed))


def summary(rows):
    eligible = [v for v in rows if v['record']['n']]
    obscured = [v for v in rows if v['record']['changed']]
    info = dict(n=len(rows), supported=sum(v['truth'] == T for v in rows), refuted=sum(
        v['truth'] == F for v in rows), dated=len(eligible), affected=len(obscured),
        eligible_notes=sum(v['record']['n'] for v in rows),
        excluded_notes=sum(v['record']['after'] for v in rows),
        kept_original=[v['case'][:6] for v in rows if not v['record']['n']],
        grade=tables(rows, 'grade'), conditional=tables(rows, 'conditional'),
        grid=dict(sorted(Counter(judgment(v) + judgment(v, 'conditional') for v in rows).items())))
    result = {}
    for m in ('D', 'C'):
        result[m] = dict(all={a: distribution(rows, m, a) for a in COLUMNS},
                         replaced=moves(eligible, m, 'O', 'X'),
                         masked=moves(obscured, m, 'X', 'Z'))
        for a, b, t in [('O', 'X', 'replaced'), ('X', 'Z', 'masked')]:
            y = result[m]
            require(y['all'][b]['match'] - y['all'][a]['match'] ==
                    y[t]['to_original_label'] - y[t]['away_from_original_label'], 'Unexplained changes')
    return dict(**info, effects=result)


def score(dated):
    panels = dict(numeric='NUY', other='D', number='N', unit='U', year='Y')
    groups = {k: [v for v in dated if v['record']['point'] in points] for k, points in panels.items()}
    require([len(s) for s in groups.values()] == [36, 3, 13, 7, 16], 'Changed evidence stratum')
    groups.update({f'batch{n}': [v for v in dated if v['record']['batch'] == n] for n in (1, 2)})
    groups['dated_numeric'] = [v for v in groups['numeric'] if v['record']['n']]
    return {tag: summary(v) for tag, v in groups.items()}


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    result = score(opened()[0])
    save('records.json', result, cli.parse_args().create)
    print(result['numeric']['effects'])
