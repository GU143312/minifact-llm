"""Build a source-first review packet from bounded-validation format cases."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from next_eval.common import require, write_new
from scope_contract.interface import units


def source_input(row):
    claim = row['text']
    evidence = row['evidence']
    require(isinstance(evidence, list) and len(evidence) == 1,
            f"{row['id']}: expected one question and answer")
    question, answer = evidence[0]['question'], evidence[0]['answer']
    require(all(isinstance(s, str) and s.strip() for s in (claim, question, answer)),
            f"{row['id']}: empty or invalid source text")
    return {
        'claim': {'text': claim, 'units': units(claim)},
        'question': question,
        'answer': {'text': answer, 'units': units(answer)},
    }


def rewrite_view(record, source, side, case_id):
    if record is None:
        return {'status': 'missing_output', 'proposals': []}
    output = record['output']
    if output['complete'] is False:
        return {'status': 'incomplete_output', 'proposals': []}
    if output['schema_valid'] is False:
        return {'status': 'invalid_output', 'proposals': []}
    require(output['complete'] is True and output['schema_valid'] is True
            and isinstance(output['facts'], list), f'{case_id}/{side}: invalid audit record')
    view = source['claim' if side == 'claim' else 'answer']
    lookup = {span['id']: span for span in view['units']}
    origin = 'claim' if side == 'claim' else 'E1.answer'
    question = None if side == 'claim' else source['question']
    proposals = []
    for fact in output['facts']:
        ids = fact['source_ids']
        require(isinstance(ids, list) and ids and all(isinstance(i, str) and i in lookup for i in ids)
                and len(set(ids)) == len(ids), f'{case_id}/{side}: invalid source IDs')
        spans = sorted((lookup[i] for i in ids), key=lambda s: s['start_idx'])
        require(fact['source'] == origin and fact['question_context'] == question
                and spans == fact['selected_spans'], f'{case_id}/{side}: audit/source mismatch')
        require(isinstance(fact['text'], str) and fact['text'].strip(),
                f'{case_id}/{side}: empty rewrite')
        proposals.append({'rewrite': fact['text'], 'cited_source_spans': spans,
                          'review_status': 'pending_review'})
    return {'status': 'available' if proposals else 'no_facts', 'proposals': proposals}


def build_packet(rows, audit=None, arm='bounded'):
    require(isinstance(rows, list) and rows, 'Expected nonempty format cases')
    cases = {}
    for row in rows:
        case_id = row['id']
        require(isinstance(case_id, str) and case_id.strip() and case_id not in cases,
                f'Invalid or duplicate case ID: {case_id}')
        cases[case_id] = {'id': case_id, 'judgment_input': source_input(row)}
    if audit is not None:
        require(arm in ('old', 'bounded'), 'Unknown extraction arm')
        records = {}
        for record in audit['outputs']:
            if record['arm'] not in (f'{arm}_claim', f'{arm}_evidence'):
                continue
            key = record['id'], record['arm']
            require(key[0] in cases and key not in records, f'Unexpected or duplicate audit entry: {key}')
            records[key] = record
        for case_id, case in cases.items():
            case['auxiliary_rewrites'] = {
                side: rewrite_view(records.get((case_id, f'{arm}_{side}')),
                                   case['judgment_input'], side, case_id)
                for side in ('claim', 'evidence')
            }
    return {'format': 'minifact-source-span-review-v1',
            'review_instruction': 'Use the original claim, question and answer for judgment. '
                                  'Check each optional rewrite for names, negation, attribution and dates. '
                                  'Leave unresolved reference or scope pending review.',
            'cases': list(cases.values())}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, required=True, help='Case JSON with a format array')
    parser.add_argument('--audit', type=Path, help='Optional archived extraction audit JSON')
    parser.add_argument('--arm', choices=('old', 'bounded'), help='Extraction arm (default with audit: bounded)')
    parser.add_argument('--output', type=Path, required=True, help='New review packet JSON')
    args = parser.parse_args()
    if args.arm and not args.audit:
        parser.error('--arm requires --audit')
    arm = args.arm or 'bounded'
    try:
        cases_bytes = args.cases.read_bytes()
        audit_bytes = args.audit.read_bytes() if args.audit else None
        audit = json.loads(audit_bytes) if audit_bytes is not None else None
        if args.audit:
            require(isinstance(audit, dict) and isinstance(audit.get('outputs'), list),
                    'Expected audit with an outputs array')
        packet = build_packet(json.loads(cases_bytes)['format'], audit, arm)
        packet['inputs'] = {'cases_sha256': hashlib.sha256(cases_bytes).hexdigest()}
        if args.audit:
            packet['inputs'].update(audit_sha256=hashlib.sha256(audit_bytes).hexdigest(),
                                    extraction_arm=arm)
        write_new(args.output, packet)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f'{parser.prog}: {exc}\n')


if __name__ == '__main__':
    main()
