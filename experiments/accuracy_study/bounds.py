"""Conditional accuracy ceilings for the selected policy. These are not new predictions."""
from collections import Counter
from itertools import product
import argparse

from accuracy_study.design import F, T, U, READINGS, decide
from accuracy_study.trial import BASE, REPORT, packets
from mechanism_study.history import immutable
from next_eval.common import ROOT, now, read, require, sha, write_new

SOURCE = ['accuracy_study/bounds.py', 'tests/test_accuracy_bounds.py', 'docs/ACCURACY_BOUNDS.md']


def permitted(calls):
    """All verdicts reachable if the scalar score could vary arbitrarily case by case."""
    d = calls['D']['verdict']
    if d == F or any(calls[k]['verdict'] is None for k in READINGS):
        return {d}
    votes = Counter(calls[k]['verdict'] for k in ('Q', 'L', 'B'))
    counter = calls['N']['verdict'] == T
    conflict_only = counter and calls['Y']['verdict'] != T
    allowed = {d}
    if votes[F] >= 2 and (votes[F] == 3 or conflict_only or d == U):
        allowed.add(F)
    if d == U and votes[T] >= 2 and not counter:
        allowed.add(T)
    return allowed


def hypothetical_repairs(calls):
    """Allow each invalid *auxiliary* to return any legal label or leave the fallback intact."""
    require(calls['D']['verdict'] is not None, 'Cannot assume a decoded D')
    invalid = [k for k in READINGS if calls[k]['verdict'] is None]
    yield calls
    choices = [(T, F) if k == 'B' else (T, F, U) for k in invalid]
    if invalid:
        for labels in product(*choices):
            trial = calls.copy()
            for k, v in zip(invalid, labels):
                trial[k] = dict(calls[k], verdict=v)
            yield trial


def inspect_case(calls, y, model):
    d, v = calls['D']['verdict'], decide('RESCUE', calls, model)
    bad = any(e['verdict'] is None for e in calls.values())
    fixed = permitted(calls)
    require(v in fixed, 'Actual answer outside reachable set')
    with_format, both = set(), set()
    for variant in hypothetical_repairs(calls):
        with_format.add(decide('RESCUE', variant, model))
        both.update(permitted(variant))
    require({v} <= with_format <= both and fixed <= both, 'Unordered ceilings')
    if d == y:
        reason = 'retained' if v == y else 'lost'
    elif bad:
        reason = 'invalid_dependency'
    elif d == F:
        reason = 'protected_negative'
    elif y not in fixed:
        reason = 'vote_gate'
    elif v != y:
        reason = 'score_gate'
    else:
        reason = 'corrected'
    return dict(reason=reason, invalid=bad, baseline_correct=d == y, chosen_correct=v == y,
                potential_before_votes=d == y or (not bad and d != F), flexible_scores=y in fixed,
                flexible_format=y in with_format, flexible_both=y in both)


def breakdown(cases, gold, model):
    require(list(cases) == list(gold), 'Mismatched case keys')
    names = ('baseline_correct', 'chosen_correct', 'potential_before_votes',
             'flexible_scores', 'flexible_format', 'flexible_both')
    reports = {}
    for sid, case in cases.items():
        r = inspect_case(case['readings'], gold[sid], model)
        require((case['predictions']['RESCUE'] == gold[sid]) == r['chosen_correct'], 'Changed policy')
        reports[sid] = r
    classes = {}
    for y in ('all', T, F):
        values = [r for sid, r in reports.items() if y == 'all' or y == gold[sid]]
        classes[y] = dict(n=len(values), valid_auxiliaries=sum(not v['invalid'] for v in values),
                          reasons=dict(Counter(r['reason'] for r in values)),
                          **{key: sum(v[key] for v in values) for key in names})
    polarity = Counter()
    for case in cases.values():
        c = case['readings']
        polarity[str(c['Y']['verdict'])+'/'+str(c['N']['verdict'])] += 1
    fractions = {}
    for k in ('Q', 'B'):
        missing = [sid for sid, case in cases.items() if case['readings'][k]['verdict'] is None]
        fractions[k] = dict(n=len(missing), support=sum(gold[s] == T for s in missing),
                            refute=sum(gold[s] == F for s in missing))
    return dict(classes=classes, polarity=dict(polarity), missing=fractions), reports


def seal_plan():
    require(read(BASE/'dev'/'outcome.json')['winner'] == 'RESCUE' and
            not (BASE/'history'/'completed.json').exists(), 'Historical outputs no longer open for planning')
    plan = dict(created_at_utc=now(), stage='posthoc on dev, pre-score on exposed historical regression',
                study_sha256=sha(BASE/'registration.json'), dev_sha256=sha(BASE/'dev'/'outcome.json'),
                auxiliary_only=True, changes_decision=False, sources={f: sha(ROOT/f) for f in SOURCE})
    write_new(BASE/'bounds_plan.json', plan)
    return plan


def compute(folder=REPORT, export=False):
    from accuracy_study.report import read_csv, reassemble, scored_key
    from accuracy_study.design import fit, features
    from accuracy_study.trial import METHODS
    from mechanism_study.history import table
    reg = read(folder/'registration.json')
    logs, runs = read_csv(folder/'calls.csv'), read(folder/'runs.json')
    plan = read((BASE if export else folder)/'bounds_plan.json')
    require(plan['dev_sha256'] == runs['dev']['outcome_sha256'] and
            plan['study_sha256'] == sha(folder/'registration.json') and
            plan['sources'] == {f: sha(ROOT/f) for f in SOURCE}, 'Bound definitions changed')
    output, details = {}, []
    rows = packets()[0]
    model, seen = None, set()
    for stage in ('fit', 'dev', 'history'):
        methods = () if stage == 'fit' else METHODS if stage == 'dev' else ('D', 'RESCUE')
        cases, _ = reassemble(stage, logs, rows[stage], reg, runs[stage], list(READINGS), methods, model)
        gold = scored_key(stage, rows[stage], seen)
        if stage == 'fit':
            model = fit([features(cases[s]['readings']) for s in gold], list(gold.values()))
            continue
        output[stage], cases_review = breakdown(cases, gold, model)
        for sid, rec in cases_review.items():
            details.append({'stage':stage, 'id':sid, 'benchmark':gold[sid], **rec})
    if export:
        require(read(BASE/'history'/'journal'/rows['history'][-1]['id']/'D.json')['completed_at_utc'] >
                plan['created_at_utc'], 'Bound plan postdates final news prediction')
        immutable(folder/'bounds_plan.json', plan)
    else:
        require(all((folder/k).is_file() for k in ('bounds.json', 'bounds.csv')), 'Missing bounds')
    immutable(folder/'bounds.json', output)
    table(folder/'bounds.csv', details)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['seal', 'export', 'verify'])
    action = parser.parse_args().stage
    if action == 'seal':
        print(seal_plan())
    else:
        data = compute(export=action == 'export')
        print({s: d['classes']['all'] for s, d in data.items()})
