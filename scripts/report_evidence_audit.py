"""Verify the audit chronology and publish compact case-level evidence."""
import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from next_eval.common import read, sha, object_sha, write_new, require, now
from scripts.evidence_audit import validate, DIMS, INPUTS, METRICS


def verify(runtime):
    reg = read(runtime/'registration.json')
    require(all(sha(ROOT/p) == h for p, h in reg['repository_bindings'].items()), 'Audit source changed')
    packet, mapping = read(runtime/'packet.json'), read(runtime/'mapping.json')
    require(sha(runtime/'packet.json') == reg['packet_sha256'] and sha(runtime/'mapping.json') == reg['mapping_sha256'], 'Inputs changed')
    first, final = read(runtime/'first_pass.json'), read(runtime/'review.json')
    fz, rz, recheck = (read(runtime/p) for p in ('first_pass.freeze.json', 'review.freeze.json', 'recheck.json'))
    require(fz['review_sha256'] == sha(runtime/'first_pass.json') == final['first_pass_sha256'], 'First pass changed')
    require(rz['review_sha256'] == sha(runtime/'review.json') == recheck['final_review_sha256'], 'Final review changed')
    require(rz['recheck_sha256'] == sha(runtime/'recheck.json'), 'Recheck log changed')
    require(fz['registration_sha256'] == rz['original_registration_sha256'] == sha(runtime/'registration.json'), 'Registration changed')
    for p, h in fz['batches_sha256'].items(): require(sha(runtime/p) == h, 'Original batch changed')
    summary = read(runtime/'summary.json')
    times = [reg['created_at_utc'], first['created_at_utc'], fz['created_at_utc'],
             final['created_at_utc'], recheck['completed_at_utc'], rz['created_at_utc'], summary['created_at_utc']]
    require(times == sorted(times), 'Review was not frozen before outcome join')
    validate(packet, first); counts = validate(packet, final)
    require(recheck['cases_checked'] == 120 and not recheck['independent_reviewer'], 'Recheck provenance differs')
    before = {r['audit_id']: r for r in first['items']}
    changed = {r['audit_id']: r for r in recheck['changes']}
    require(len(changed) == len(recheck['changes']), 'Duplicate changes')
    for row in final['items']:
        clean = {k: v for k, v in row.items() if k != 'second_pass_note'}
        require(row['second_pass_note'], 'Missing recheck note')
        if clean != before[row['audit_id']]:
            require(row['audit_id'] in changed and changed[row['audit_id']]['before'] == before[row['audit_id']]
                    and changed[row['audit_id']]['after'] == clean, 'Unlogged review change')
        else: require(row['audit_id'] not in changed, 'Spurious review change')
    inputs = {r['id']: r for r in read(ROOT/INPUTS)}
    aliases = {m['audit_id']: m['original_id'] for m in mapping}
    for c in packet['cases']:
        original = inputs[aliases[c['audit_id']]]
        require(set(c) == {'audit_id', 'source', 'context', 'evidence', 'input_sha256'}, 'Unexpected packet fields')
        require(c['source'] == original['text'] and c['context'] == original['context'], 'Source changed')
        require(c['evidence'] == [{'id': f'E{i+1}', 'question': q['question'], 'answer': q['answer']}
                                  for i, q in enumerate(original['evidence'])], 'QA projection changed')
    # Recount original predictions and independent review labels, without summarize().
    decisions = {aliases[r['audit_id']]: r['relation'] for r in final['items']}
    outcomes = Counter(); grouped = {}; opportunities = set()
    metrics = read(ROOT/METRICS)
    ledger = {r['id']: r for r in summary['ledger']}
    require(len(ledger) == len(summary['ledger']) == 120 and
            set(ledger) == {r['id'] for r in metrics['prediction_ledger']}, 'Summary ledger census changed')
    original_reviews = {aliases[r['audit_id']]: r for r in final['items']}
    for r in metrics['prediction_ledger']:
        pred, gold = r['arms']['D']['verdict'], r['gold']
        kind = 'correct' if pred == gold else 'abstention' if pred in ('INVALID', 'NOT_ENOUGH_INFO') else 'false_positive' if gold == 'SUPPORTED' else 'false_negative'
        rel = decisions[r['id']]; target = {'supports': 'SUPPORTED', 'contradicts': 'REFUTED'}.get(rel)
        category = ('decisive_matches_gold' if target == gold else 'decisive_conflicts_gold') if target else rel
        expected = {'D': pred, 'gold': gold, 'outcome': kind, 'evidence_bucket': category,
                    'agent_relation': rel, 'candidate_repair_opportunity': pred != gold and target == gold,
                    'audit_id': original_reviews[r['id']]['audit_id'],
                    'reason': original_reviews[r['id']]['reason'], 'issue_tags': original_reviews[r['id']]['issue_tags']}
        require(all(ledger[r['id']][k] == v for k, v in expected.items()), 'Summary ledger row changed')
        outcomes[kind] += 1; grouped.setdefault(kind, Counter())[category] += 1
        if pred != gold and target == gold: opportunities.add(r['id'])
    require(dict(outcomes) == summary['outcomes'] and {k: dict(v) for k, v in grouped.items()} == summary['by_outcome'], 'Recount differs')
    require(set(summary['opportunity_ids']) == opportunities and summary['candidate_repair_opportunities'] == len(opportunities), 'Opportunity count differs')
    require(summary['packet_sha256'] == object_sha(packet) and summary['review_sha256'] == object_sha(final)
            and summary['metrics_sha256'] == object_sha(metrics), 'Summary bindings changed')
    historical = 0
    for name in ('pipeline_repair_20261130', 'pipeline_adjustments_20261130', 'review_diagnostic_run_20261130', 'evidence_selection_20261201', 'layer_study_20261201'):
        folder = ROOT/'reports'/name
        for p, h in read(folder/'publication.json')['artifacts_sha256'].items():
            require(sha(folder/p) == h, 'Historical artifact changed'); historical += 1
    frozen = read(ROOT/'reports/layer_study_20261201/registration.public.json')['registration']['sources_sha256']
    require(len(frozen) == 69 and all(sha(ROOT/p) == h for p, h in frozen.items()), 'Historical execution source changed')
    return {'checked_at_utc': now(), 'passed': True, 'review_census': counts['cases'],
            'source_qa_projection_exact': True, 'chronology_checked': times, 'review_changes_logged': len(changed),
            'independent_recount_passed': True, 'historical_execution_files_unchanged': len(frozen),
            'historical_public_artifacts_unchanged': historical, 'model_calls_this_phase': 0,
            'limits': 'Structural/hash/arithmetic checks do not prove Agent semantic judgments or independent blindness.'}


def publish(runtime, output):
    verification = verify(runtime)
    output.mkdir(parents=True, exist_ok=True)
    for name in ('registration.json', 'packet.json', 'mapping.json', 'first_pass.json', 'first_pass.freeze.json',
                 'review.json', 'recheck.json', 'review.freeze.json', 'summary.json'):
        write_new(output/name, read(runtime/name))
    write_new(output/'verification.json', verification)
    s = read(output/'summary.json'); p = {c['audit_id']: c for c in read(output/'packet.json')['cases']}
    terms = {'decisive_matches_gold': '候选修复点', 'decisive_conflicts_gold': '与原标签冲突',
             'insufficient': '证据不足', 'ambiguous': '有歧义'}
    lines = ['# D 的 33 条错误清单', '', '继承标签保持不变。以下证据类别来自同一 Agent 的输入优先评审，不是人工金标准；原始完整 QA 见 [packet](packet.json)，每项维度和证据 ID 见 [review](review.json)。', '']
    for row in s['ledger']:
        if row['outcome'] == 'correct': continue
        case = p[row['audit_id']]
        lines += [f"## {row['id']} / {row['audit_id']}", '', case['source'].replace('\n', ' '), '',
                  f"D：{row['D']}；继承标签：{row['gold']}；Agent：{terms[row['evidence_bucket']]}。", '', row['reason'], '']
    (output/'ERRORS.md').write_bytes('\n'.join(lines).encode('utf-8'))
    return {'output': str(output), 'cases_reviewed': 120, 'errors_documented': 33,
            'candidate_opportunities': s['candidate_repair_opportunities'], 'model_calls': 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    import json
    print(json.dumps(publish(args.runtime, args.output), indent=2))


if __name__ == '__main__': main()
