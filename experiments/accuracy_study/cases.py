"""Link changed decisions to earlier, independent-of-this-run QA notes, preserving their provenance."""
from collections import Counter

from accuracy_study.design import T, F, U
from accuracy_study.report import old_anchor, read_csv
from accuracy_study.trial import REPORT
from mechanism_study.history import immutable, table
from next_eval.common import ROOT, read, require, sha

# Agent assessment after seeing these two changes, never a replacement benchmark.
LATER = {
    'MFN-0300': 'E1 主要报告经济措施的评价，E2 概述防疫工作。两者都不能检验另一种应对能否完全阻止病毒进入纽约。',
    'MFN-2138': 'E4 涉及抽样水井的微生物检出。污染成因与水龙头流出可见粪便是不同命题，问答也没有排除原句。'
}


def review(folder=REPORT):
    earlier = ROOT/'reports/mechanism_20261213/qa_review.json'
    record = read(earlier)
    require(record['human_confirmed'] is False, 'Review provenance changed')
    anchor = old_anchor()[1]
    rows = read_csv(folder/'pairs.csv')
    calls = {(r['id'], r['reading']): r for r in read_csv(folder/'calls.csv') if r['stage'] == 'history'}
    changed, labels = {}, Counter()
    for row in rows:
        if row['stage'] != 'history' or row['method'] != 'RESCUE' or row['direct'] == row['predicted']:
            continue
        sid = row['id']
        early = anchor[sid]['diagnostic']
        require(row['direct'] == U and row['predicted'] in (T, F), 'Unexpected direction')
        if early:
            note = record['cases'][early]
            labels[note['label']] += 1
            provenance = 'earlier_agent_review'
        else:
            note = {'label': 'I', 'tag': 'scope', 'reason': LATER[sid]}
            provenance = 'posthoc_agent_review'
        changed[sid] = dict(reference=row['benchmark'], answer=row['predicted'], correct=row['transition']=='win',
                            old_id=early or None, review=note, provenance=provenance,
                            readings={k: calls[sid, k]['verdict'] for k in ('Q', 'L', 'B', 'Y', 'N')})
    require(set(LATER) == {k for k, a in changed.items() if not a['old_id']}, 'Missing case notes')
    require(len(changed) == 10 and sum(a['correct'] for a in changed.values()) == 9 and
            all(a['correct'] for a in changed.values() if a['old_id']), 'Case selection changed')
    return dict(older_qa_sha256=sha(earlier), older_labels=dict(labels), human_confirmed=False,
                note='Fixed QA only. Earlier Agent judgments were available before this run. '
                     'Posthoc assessments have seen the scored answers. No application to selection or relabeling.',
                cases=changed)


def remaining(folder=REPORT):
    """Separate earlier reviews and new diagnostics of all historical losses, never tune on these."""
    earlier = read(ROOT/'reports/mechanism_20261213/qa_review.json')['cases']
    later = read(folder/'posthoc_qa.json')
    require(not later['human_confirmed'], 'Do not describe this analysis as verified')
    older = old_anchor()[1]
    reasons = {r['id']:r['reason'] for r in read_csv(folder/'bounds.csv') if r['stage']=='history'}
    changed = review(folder)['cases']
    after = dict(later['cases'])
    for sid, entry in changed.items():
        if not entry['correct']:
            require(not entry['old_id'] and sid not in after, 'Unexpected overlap')
            after[sid] = entry['review']
    route = {(F, T): 'strict_miss', (F, U): 'refuted_abstain',
             (T, F): 'false_alarm', (T, U): 'supported_abstain'}
    result = []
    for row in read_csv(folder/'pairs.csv'):
        if row['stage'] != 'history' or row['method'] != 'RESCUE' or row['benchmark'] == row['predicted']:
            continue
        sid = row['id']
        old = older[sid]['diagnostic']
        note = earlier[old] if old else after.pop(sid)
        result.append(dict(id=sid, kind=route[row['benchmark'],row['predicted']],
                           benchmark=row['benchmark'], predicted=row['predicted'],
                           reviewer='Agent', human_confirmed=False, prior_id=old,
                           reviewed='earlier' if old else 'posthoc', qa=note['label'],
                           tag=note['tag'], reason=note['reason'], decision_path=reasons[sid]))
    require(not after and len(result) == len({r['id'] for r in result}) == 45, 'Incomplete gap analysis')
    return result


def conflicts(folder=REPORT):
    """Observed disagreement only. Do not replace the submitted score or test another cut."""
    calls = {(r['stage'], r['id'], r['reading']): r['verdict'] for r in read_csv(folder/'calls.csv')}
    outcome = []
    for r in read_csv(folder/'pairs.csv'):
        if r['method'] != 'RESCUE' or r['direct'] != T or r['invalid_readings']:
            continue
        votes = [calls[r['stage'], r['id'], k] for k in ('Q', 'L', 'B')]
        if votes != [F, F, F]:
            continue
        require(r['predicted'] == T and float(r['score']) > .35, 'Unexpected decision path')
        outcome.append(dict(stage=r['stage'], id=r['id'], benchmark=r['benchmark'], D=T,
                            Q=votes[0], L=votes[1], B=votes[2], fitted_score=r['score'], final=r['predicted']))
    return outcome


if __name__ == '__main__':
    data = review()
    immutable(REPORT/'change_review.json', data)
    print(data['older_labels'], len(data['cases']))
    errors = remaining()
    table(REPORT/'remaining_45.csv', errors)
    print(Counter((r['kind'],r['qa']) for r in errors), Counter(r['reviewed'] for r in errors))
    votes = conflicts()
    table(REPORT/'decision_conflicts.csv', votes)
    print(Counter((r['stage'], r['benchmark']) for r in votes))
