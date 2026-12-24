import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from scripts.review_source_spans import ROOT, build_packet, source_input


class SourceSpanReviewTests(unittest.TestCase):
    def setUp(self):
        self.row = {'id': 'item', 'text': '  Zoë left. Next day. Zoë left.',
                    'evidence': [{'question': 'Did she visit?', 'answer': 'No visit was recorded.'}],
                    'reference': {'private': 'HIDDEN_REFERENCE'}}
        spans = source_input(self.row)['claim']['units']
        self.fact = {'text': 'Invented name.', 'source_ids': ['S3', 'S1'], 'source': 'claim',
                     'selected_spans': [spans[0], spans[2]], 'question_context': None,
                     'quote': 'untrusted envelope'}
        self.record = {'id': 'item', 'arm': 'bounded_claim',
                       'output': {'complete': True, 'schema_valid': True, 'facts': [self.fact]}}

    def packet(self, records):
        return build_packet([self.row], {'outputs': records})['cases'][0]

    def test_source_only_is_identical_and_omits_reference(self):
        bare = build_packet([self.row])['cases'][0]
        paired = self.packet([self.record])
        self.assertEqual(bare['judgment_input'], paired['judgment_input'])
        self.assertEqual(bare['judgment_input']['answer']['text'], 'No visit was recorded.')
        self.assertNotIn('auxiliary_rewrites', bare)
        self.assertNotIn('HIDDEN_REFERENCE', json.dumps(paired))
        self.assertNotIn('Invented name.', json.dumps(bare))

    def test_discontinuous_repeated_units_retain_exact_offsets(self):
        case = self.packet([self.record])
        proposal = case['auxiliary_rewrites']['claim']['proposals'][0]
        spans = proposal['cited_source_spans']
        self.assertEqual([(s['id'], s['start_idx'], s['end_idx']) for s in spans],
                         [('S1', 2, 11), ('S3', 22, 31)])
        for span in spans:
            self.assertEqual(self.row['text'][span['start_idx']:span['end_idx']], span['text'])
        self.assertEqual(proposal['review_status'], 'pending_review')
        self.assertNotIn('untrusted envelope', json.dumps(case))

    def test_failures_have_distinct_status_and_keep_source(self):
        for complete, valid, expected in [(False, False, 'incomplete_output'),
                                          (True, False, 'invalid_output'), (True, True, 'no_facts')]:
            with self.subTest(expected=expected):
                record = dict(self.record, output={'complete': complete, 'schema_valid': valid, 'facts': []})
                case = self.packet([record])
                self.assertEqual(case['auxiliary_rewrites']['claim'], {'status': expected, 'proposals': []})
                self.assertEqual(case['auxiliary_rewrites']['evidence']['status'], 'missing_output')
                self.assertEqual(case['judgment_input']['claim']['text'], self.row['text'])

    def test_rejects_mismatched_audit_and_duplicate_ids(self):
        for field, value in [('source_ids', ['S4']), ('source_ids', ['S1', 'S1']),
                             ('selected_spans', []), ('source', 'E1.answer'), ('question_context', 'other')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                record = copy.deepcopy(self.record)
                record['output']['facts'][0][field] = value
                self.packet([record])
        with self.assertRaises(ValueError):
            self.packet([self.record, self.record])
        with self.assertRaises(ValueError):
            build_packet([self.row, self.row])
        with self.assertRaises(ValueError):
            build_packet([dict(self.row, evidence=self.row['evidence'] * 2)])

    def test_cli_refuses_to_overwrite_existing_packet(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            cases, output = path/'cases.json', path/'output.json'
            cases.write_text(json.dumps({'format': [self.row]}), encoding='utf-8')
            command = [sys.executable, str(ROOT/'scripts/review_source_spans.py'),
                       '--cases', str(cases), '--output', str(output)]
            subprocess.run(command, cwd=directory, check=True, capture_output=True)
            original = output.read_bytes()
            self.assertEqual(len(json.loads(original)['cases']), 1)
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(output.read_bytes(), original)
