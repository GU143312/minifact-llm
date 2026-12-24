"""Prepare and validate an input-first Agent audit; never run a model or change gold."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from next_eval.common import read, sha, object_sha, write_new, require, now

INPUTS = 'data/pipeline_repair_v1/test.inputs.json'
METRICS = 'reports/layer_study_20261201/test.metrics.json'
DIMS = ('entity', 'time', 'quantity_unit', 'negation', 'scope', 'attribution')
VALUES = ('aligned', 'mismatch', 'missing', 'uncertain', 'not_applicable')
RELATIONS = ('supports', 'contradicts', 'insufficient', 'ambiguous')


def prepare(output):
    rows = sorted(read(ROOT/INPUTS), key=lambda r: hashlib.sha256(
        ('minifact-evidence-audit-v1|42|'+r['id']).encode()).hexdigest())
    require(len(rows) == 120 and len({r['id'] for r in rows}) == 120, 'Wrong census')
    cases, mapping = [], []
    for n, row in enumerate(rows, 1):
        alias = f'EA{n:03d}'
        c = {'audit_id': alias, 'source': row['text'], 'context': row['context'],
             'evidence': [{'id': f'E{i+1}', 'question': q['question'], 'answer': q['answer']}
                          for i, q in enumerate(row['evidence'])]}
        c['input_sha256'] = object_sha(c)
        cases.append(c); mapping.append({'audit_id': alias, 'original_id': row['id']})
    packet = {'schema_version': 1, 'created_at_utc': now(), 'cases': cases,
              'scope': 'Input-first same-Agent review of all exposed cases; not independent blindness.'}
    write_new(output/'packet.json', packet)
    write_new(output/'mapping.json', mapping)
    registration = {'created_at_utc': now(), 'mode': 'audit_only_no_model_calls',
                    'reviewer_type': 'agent', 'independent_blind_review': False,
                    'packet_sha256': sha(output/'packet.json'), 'mapping_sha256': sha(output/'mapping.json'),
                    'repository_bindings': {p: sha(ROOT/p) for p in (INPUTS, METRICS,
                        'scripts/evidence_audit.py', 'docs/EVIDENCE_AUDIT_PROTOCOL.md')},
                    'cases': 120, 'review_dimensions': list(DIMS), 'relations': list(RELATIONS)}
    write_new(output/'registration.json', registration)
    return {'cases': len(cases), 'packet_sha256': registration['packet_sha256']}


def validate(packet, review):
    require(review['reviewer_type'] == 'agent' and review['independent_blind_review'] is False, 'False provenance')
    require(review['evaluator'] and review['model_version_limitation'], 'Missing evaluator limits')
    require(review['packet_sha256'] == object_sha(packet), 'Packet binding changed')
    cases = {c['audit_id']: c for c in packet['cases']}
    require(len(cases) == len(packet['cases']), 'Duplicate packet aliases')
    items = review['items']
    require(len(items) == len(cases) and {r['audit_id'] for r in items} == set(cases), 'Missing/duplicate reviews')
    for r in items:
        c = cases[r['audit_id']]
        require(c['input_sha256'] == object_sha({k: v for k, v in c.items() if k != 'input_sha256'}), 'Changed case')
        require(r['input_sha256'] == c['input_sha256'], 'Review case mismatch')
        require(r['relation'] in RELATIONS and r['reason'].strip(), 'Missing relation/reason')
        ids = r['evidence_ids']
        require(isinstance(ids, list) and len(ids) == len(set(ids)) and
                set(ids) <= {e['id'] for e in c['evidence']}, 'Invalid evidence IDs')
        require(r['relation'] not in ('supports', 'contradicts') or ids, 'Decisive relation without evidence')
        require(set(r['qualifier_checks']) == set(DIMS) and
                all(v in VALUES for v in r['qualifier_checks'].values()), 'Missing/invalid qualifier checks')
        require(isinstance(r['issue_tags'], list) and r['issue_tags'] and
                len(r['issue_tags']) == len(set(r['issue_tags'])), 'Missing/duplicate issue tags')
    return {'passed': True, 'cases': len(items),
            'relations': dict(Counter(r['relation'] for r in items)),
            'qualifier_checks': {d: dict(Counter(r['qualifier_checks'][d] for r in items)) for d in DIMS}}


def summarize(packet, review, mapping, metrics):
    checked = validate(packet, review)
    lookup = {r['original_id']: r['audit_id'] for r in mapping}
    require(len(lookup) == len(mapping) == len(packet['cases']) and
            set(lookup.values()) == {c['audit_id'] for c in packet['cases']}, 'Invalid mapping')
    rows = {r['audit_id']: r for r in review['items']}
    require({r['id'] for r in metrics['prediction_ledger']} == set(lookup) and
            len(metrics['prediction_ledger']) == len(lookup), 'Outcome census mismatch')
    ledger = []
    for r in metrics['prediction_ledger']:
        assessed = rows[lookup[r['id']]]; d = r['arms']['D']['verdict']; gold = r['gold']
        correct = d == gold
        kind = 'correct' if correct else 'abstention' if d in ('NOT_ENOUGH_INFO', 'INVALID') else 'false_positive' if gold == 'SUPPORTED' else 'false_negative'
        implied = {'supports': 'SUPPORTED', 'contradicts': 'REFUTED'}.get(assessed['relation'])
        bucket = ('decisive_matches_gold' if implied == gold else 'decisive_conflicts_gold') if implied else assessed['relation']
        ledger.append({'id': r['id'], 'audit_id': assessed['audit_id'], 'gold': gold, 'D': d,
                       'outcome': kind, 'evidence_bucket': bucket, 'agent_relation': assessed['relation'],
                       'candidate_repair_opportunity': not correct and implied == gold,
                       'reason': assessed['reason'], 'issue_tags': assessed['issue_tags']})
    outcomes = Counter(r['outcome'] for r in ledger)
    require(dict(outcomes) == {'correct': 87, 'abstention': 19, 'false_positive': 9, 'false_negative': 5}, 'Baseline counts changed')
    opportunities = [r['id'] for r in ledger if r['candidate_repair_opportunity']]
    return {'created_at_utc': now(), 'review_validation': checked,
            'packet_sha256': object_sha(packet), 'review_sha256': object_sha(review),
            'metrics_sha256': object_sha(metrics), 'outcomes': dict(outcomes),
            'by_outcome': {k: dict(Counter(r['evidence_bucket'] for r in ledger if r['outcome'] == k)) for k in outcomes},
            'candidate_repair_opportunities': len(opportunities), 'opportunity_ids': opportunities,
            'net_additional_correct_needed_for_80_percent': 9,
            'hypothetical_score_if_all_opportunities_fixed_and_no_harm': (87+len(opportunities))/120,
            'warning': 'Agent-assessed possibilities and conditional arithmetic, not achieved model accuracy or a capability ceiling.',
            'ledger': ledger}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=('prepare', 'validate', 'summarize'))
    p.add_argument('--directory', type=Path, required=True)
    p.add_argument('--review', type=Path)
    p.add_argument('--output', type=Path)
    a = p.parse_args()
    if a.command == 'prepare':
        value = prepare(a.directory)
    else:
        reg = read(a.directory/'registration.json')
        require(all(sha(ROOT/k) == v for k, v in reg['repository_bindings'].items()), 'Registered source/input changed')
        require(sha(a.directory/'packet.json') == reg['packet_sha256'] and sha(a.directory/'mapping.json') == reg['mapping_sha256'], 'Registered packet/mapping changed')
        packet, review = read(a.directory/'packet.json'), read(a.review)
        value = validate(packet, review) if a.command == 'validate' else summarize(packet, review, read(a.directory/'mapping.json'), read(ROOT/METRICS))
        if a.output:
            write_new(a.output, value)
    print(json.dumps({k: v for k, v in value.items() if k != 'ledger'}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
