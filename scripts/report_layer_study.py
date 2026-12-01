"""Export compact results without changing the registered experiment or its scores."""
import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from next_eval.common import read, sha, object_sha, write_new, require, now
from scripts.report_pipeline_repair import independently_recount

STAGES = ('selection', 'diagnostic', 'test')


def public_paths(value):
    """Retain hashes, but replace machine-specific paths in public audit views."""
    if isinstance(value, dict):
        return {public_paths(k): public_paths(v) for k, v in value.items()}
    if isinstance(value, list):
        return [public_paths(v) for v in value]
    if isinstance(value, str):
        normal = value.replace('\\', '/')
        root = str(ROOT).replace('\\', '/') + '/'
        external = 'E:/MiniFact-LLM-runtime/experiments/'
        if normal.lower().startswith(root.lower()):
            return 'repository/' + normal[len(root):]
        if normal.lower().startswith(external.lower()):
            return 'external/' + normal[len(external):]
    return value


def diagnostic_packet(runtime):
    reg = read(runtime/'registration.json')
    run = read(runtime/'diagnostic.run.json')
    selected = {r['id']: r['arms']['Q']['selection'] for r in read(runtime/'selection.run.json')['results']}
    old = {r['id']: r for r in read(reg['prior_run'])['results']}
    inputs = {r['id']: r for r in read(ROOT/'data/pipeline_repair_v1/dev.inputs.json')}
    refs = {r['id']: r for r in read(ROOT/reg['reference_file'])['cases']}
    labels = {r['id']: r['gold']['verdict'] for r in read(ROOT/'data/pipeline_repair_v1/dev.dataset.json')['samples']}
    cases = []
    for row in run['results']:
        key = row['id']; original = inputs[key]; ref = refs[key]
        case = {
            'id': key, 'source': row['source'], 'context': original['context'],
            'evidence': [{'id': f'E{i+1}', 'question': q['question'], 'answer': q['answer']}
                         for i, q in enumerate(original['evidence'])],
            'automatic_extraction': old[key]['arms']['F']['extraction'],
            'checked_claims': ref['checked_claims'],
            'automatic_evidence_ids': selected[key]['evidence_ids'],
            'checked_evidence_ids': ref['checked_evidence_ids'],
            'verification_target': ref['verification_target'],
            'pre_registered_ambiguity': ref['ambiguity_flag'],
            'inherited_label': labels[key],
            'outputs': {a: {'raw_label': v['raw_label'], 'verdict': v['verdict'],
                           'mean_label_token_logprob': v['generation']['mean_label_token_logprob']}
                        for a, v in row['arms'].items()}}
        case['input_sha256'] = object_sha(case)
        cases.append(case)
    return {'schema_version': 1, 'cases': cases,
            'diagnostic_run_sha256': sha(runtime/'diagnostic.run.json'),
            'selection_run_sha256': sha(runtime/'selection.run.json'),
            'reference_sha256': sha(ROOT/reg['reference_file']),
            'limits': 'Labels/flags are report-only, never model inputs. Label-aware Agent assistance on exposed cases; not blind gold.'}


def validate_agent(packet, review):
    require(review['reviewer_type'] == 'agent' and review['status'] == 'complete', 'Missing Agent provenance')
    require(review['evaluator'] and review['model_version_limitation'], 'Missing evaluator limitations')
    for key in ('diagnostic_run_sha256', 'selection_run_sha256', 'reference_sha256'):
        require(review[key] == packet[key], 'Agent binding mismatch')
    cases = {r['id']: r for r in packet['cases']}
    require(len(cases) == len(packet['cases']), 'Duplicate packet cases')
    require(len(review['items']) == len(cases) and {r['id'] for r in review['items']} == set(cases), 'Missing/duplicate reviews')
    counts = {k: Counter() for k in ('automatic_evidence_sufficiency', 'checked_evidence_sufficiency')}
    spans = Counter()
    for item in review['items']:
        c = cases[item['id']]
        require(c['input_sha256'] == object_sha({k: v for k, v in c.items() if k != 'input_sha256'}), 'Packet changed')
        for key in ('inherited_label', 'pre_registered_ambiguity', 'automatic_evidence_ids', 'checked_evidence_ids'):
            require(item[key] == c[key], 'Agent case differs')
        require(item['verdicts'] == {a: v['raw_label'] for a, v in c['outputs'].items()}, 'Agent prediction mismatch')
        require(item['reason'] and item['second_pass_note'] and item['layer_findings'], 'Missing reasoning/recheck')
        for key in counts:
            require(item[key] in ('sufficient', 'insufficient', 'uncertain'), 'Unknown sufficiency value')
            counts[key][item[key]] += 1
        evidence_ids = {e['id'] for e in c['evidence']}
        for key in ('automatic_evidence_ids', 'checked_evidence_ids'):
            require(len(set(c[key])) == len(c[key]) and set(c[key]) <= evidence_ids, 'Invalid QA provenance')
            spans[key] += len(c[key])
        for key, field, claims in (
            ('automatic_claim_spans', 'claim', c['automatic_extraction']['accepted']),
            ('checked_claim_spans', 'quote', c['checked_claims'])):
            for f in claims:
                require(c['source'][f['start_idx']:f['end_idx']] == f[field], 'Invalid source provenance')
                spans[key] += 1
    return {'passed': True, 'cases': len(cases), 'reviewer_type': 'agent',
            'dimensions': {k: dict(v) for k, v in counts.items()}, 'provenance': dict(spans),
            'limits': 'Sufficiency concerns the complete original statement within provided QA. Counts are not independent human recall or semantic accuracy.'}


def test_review_packet(runtime):
    inputs = {r['id']: r for r in read(ROOT/'data/pipeline_repair_v1/test.inputs.json')}
    labels = {r['id']: r['gold']['verdict'] for r in read(ROOT/'data/pipeline_repair_v1/test.dataset.json')['samples']}
    cases = []
    for row in read(runtime/'test.run.json')['results']:
        h = row['arms']['H']
        if h['evidence_review'] is None:
            continue
        original = inputs[row['id']]
        case = {'id': row['id'], 'source': row['source'], 'context': original['context'],
                'evidence': [{'id': f'E{i+1}', 'question': q['question'], 'answer': q['answer']}
                             for i, q in enumerate(original['evidence'])],
                'inherited_label': labels[row['id']],
                'final_verdicts': {a: v['verdict'] for a, v in row['arms'].items()},
                'H': {k: h[k] for k in ('direct_verdict', 'candidate_verdict', 'extraction',
                     'evidence_review', 'termination_reason', 'decision_source')},
                'review_response': h['calls'][-1]['generation']['raw_response']}
        case['input_sha256'] = object_sha(case)
        cases.append(case)
    return {'cases': cases, 'test_run_sha256': sha(runtime/'test.run.json'),
            'scope': 'All invoked H reviews, including rejected/invalid reviews; post-run explanation only, never tuning or full-test semantic acceptance.'}


def test_flow(runtime):
    run = read(runtime/'test.run.json')
    metrics = read(runtime/'test.metrics.json')
    labels = {r['id']: r['gold'] for r in metrics['prediction_ledger']}
    ledger = []
    for row in run['results']:
        h, d = row['arms']['H'], row['arms']['D']
        ledger.append({'id': row['id'], 'gold': labels[row['id']],
                       'D': d['verdict'], 'H': h['verdict'], 'proposal': h['candidate_verdict'],
                       'termination_reason': h['termination_reason'], 'decision_source': h['decision_source'],
                       'review_invoked': h['evidence_review'] is not None,
                       'fallback_to_D': h['fallback_to_D'],
                       'accepted_claims': len(h['extraction']['accepted'])})
    return {'run_sha256': sha(runtime/'test.run.json'), 'samples': len(ledger),
            'termination_counts': dict(Counter(r['termination_reason'] for r in ledger)),
            'decision_sources': dict(Counter(r['decision_source'] for r in ledger)),
            'changed_verdicts': [r for r in ledger if r['D'] != r['H']],
            'changed_correctness': [r for r in ledger if (r['D'] == r['gold']) != (r['H'] == r['gold'])],
            'ledger': ledger,
            'limits': 'Observed control flow, not semantic cause attribution. Invalid extraction fallback may include partial accepted claims.'}


def prepare(runtime, out):
    require(not (out/'registration.public.json').exists(), 'Output already prepared; do not overwrite')
    out.mkdir(parents=True, exist_ok=True)
    reg = read(runtime/'registration.json')
    write_new(out/'registration.public.json', {
        'original_sha256': sha(runtime/'registration.json'),
        'public_view_only': True, 'executable_original': False,
        'path_mapping': 'repository/ is checkout root; external/ is the experiment artifact store. Original machine-path bytes remain external.',
        'registration': public_paths(reg)})
    recounts = {}
    for stage in STAGES:
        run, metrics, audit = (read(runtime/f'{stage}.{suffix}.json') for suffix in ('run', 'metrics', 'audit'))
        require(run['completed'] and audit['passed'] and audit['tokenizer_replayed'], 'Completed tokenizer-audited stage required')
        for key in ('run_sha256', 'freeze_sha256'):
            require(audit[key] == metrics['audit'][key], 'Audit and metrics mismatch')
        require(audit['run_sha256'] == sha(runtime/f'{stage}.run.json'), 'Raw run changed')
        for name, value in (('metrics', metrics), ('audit', audit)):
            write_new(out/f'{stage}.{name}.json', value)
        write_new(out/f'{stage}.freeze.public.json', {
            'original_sha256': sha(runtime/f'{stage}.freeze.json'), 'public_view_only': True,
            'executable_original': False, 'freeze': public_paths(read(runtime/f'{stage}.freeze.json'))})
        if stage != 'selection':
            recounts[stage] = independently_recount(metrics)
    test = read(runtime/'test.metrics.json')
    for half in test['halves']:
        subset = {'prediction_ledger': [r for r in test['prediction_ledger'] if r['id'] in half['ids']],
                  'arms': {a: {'classification': c} for a, c in half['classification'].items()},
                  'paired_comparisons': {'H-D': half['H_minus_D']}}
        recounts[f"half_{half['half']}"] = independently_recount(subset)
    write_new(out/'independent_recount.json', recounts)
    packet, review = diagnostic_packet(runtime), read(runtime/'diagnostic.agent_review.json')
    checked = validate_agent(packet, review)
    write_new(out/'diagnostic.packet.json', packet)
    write_new(out/'diagnostic.agent_review.json', review)
    write_new(out/'diagnostic.agent_metrics.json', checked)
    write_new(out/'test.review_packet.json', test_review_packet(runtime))
    write_new(out/'test.flow.json', test_flow(runtime))
    return {'output': str(out), 'diagnostic_cases': checked['cases'], 'test_samples': len(test['prediction_ledger']),
            'stability': test['stability']}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    args = p.parse_args()
    import json
    print(json.dumps(prepare(args.runtime, args.output), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
