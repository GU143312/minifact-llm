import copy
import unittest
from pathlib import Path
from unittest.mock import patch

from next_eval.common import object_sha
from scripts.report_layer_study import validate_agent, public_paths, test_flow, ROOT


def example():
    case = {'id': 'sample', 'source': 'Ada won in May.',
            'evidence': [{'id': 'E1', 'question': 'When?', 'answer': 'May'}],
            'automatic_extraction': {'accepted': [{'claim': 'Ada won in May.', 'start_idx': 0, 'end_idx': 15}]},
            'checked_claims': [{'quote': 'Ada won in May.', 'start_idx': 0, 'end_idx': 15}],
            'automatic_evidence_ids': ['E1'], 'checked_evidence_ids': ['E1'],
            'inherited_label': 'SUPPORTED', 'pre_registered_ambiguity': 'clear',
            'outputs': {'AA': {'raw_label': 'TRUE'}}}
    case['input_sha256'] = object_sha(case)
    binding = {k: 'a'*64 for k in ('diagnostic_run_sha256', 'selection_run_sha256', 'reference_sha256')}
    item = {k: case[k] for k in ('id', 'automatic_evidence_ids', 'checked_evidence_ids',
                                'inherited_label', 'pre_registered_ambiguity')}
    item.update(automatic_evidence_sufficiency='sufficient', checked_evidence_sufficiency='sufficient',
                verdicts={'AA': 'TRUE'}, layer_findings=['no_residual_error'],
                reason='The question and answer match the stated month.', second_pass_note='Source and QA checked again.')
    review = {**binding, 'reviewer_type': 'agent', 'status': 'complete', 'evaluator': 'Test Agent',
              'model_version_limitation': 'No independent reviewer.', 'items': [item]}
    return {'cases': [case], **binding}, review


class LayerDeliveryTests(unittest.TestCase):
    def test_missing_or_duplicate_reviews_cannot_pass(self):
        packet, review = example()
        self.assertEqual(validate_agent(packet, review)['cases'], 1)
        for items in ([], review['items']*2):
            bad = {**review, 'items': items}
            with self.assertRaises(ValueError):
                validate_agent(packet, bad)

    def test_relabeling_or_changed_predictions_cannot_pass(self):
        packet, review = example()
        for key, value in (('inherited_label', 'REFUTED'), ('verdicts', {'AA': 'FALSE'}),
                           ('pre_registered_ambiguity', 'uncertain')):
            bad = copy.deepcopy(review); bad['items'][0][key] = value
            with self.assertRaises(ValueError):
                validate_agent(packet, bad)

    def test_wrong_span_is_rejected_even_with_rebound_packet_hash(self):
        packet, review = example(); case = packet['cases'][0]
        case['checked_claims'][0]['start_idx'] = 1
        case['input_sha256'] = object_sha({k: v for k, v in case.items() if k != 'input_sha256'})
        with self.assertRaises(ValueError):
            validate_agent(packet, review)

    def test_fabricated_qa_is_rejected_even_if_review_agrees(self):
        packet, review = example(); case = packet['cases'][0]
        case['checked_evidence_ids'] = ['E2']; review['items'][0]['checked_evidence_ids'] = ['E2']
        case['input_sha256'] = object_sha({k: v for k, v in case.items() if k != 'input_sha256'})
        with self.assertRaises(ValueError):
            validate_agent(packet, review)

    def test_public_view_redacts_machine_paths_in_keys_and_values(self):
        path = str(ROOT/'data/example.json')
        value = {path: ['E:\\MiniFact-LLM-runtime\\experiments\\study\\run.json', 'plain statement']}
        self.assertEqual(public_paths(value), {'repository/data/example.json': ['external/study/run.json', 'plain statement']})

    def test_wrong_abstention_to_false_positive_is_not_an_accuracy_change(self):
        h = {'verdict': 'REFUTED', 'candidate_verdict': 'REFUTED',
             'termination_reason': 'hidden_review_approved', 'decision_source': 'candidate',
             'evidence_review': {'approved': True}, 'fallback_to_D': False,
             'extraction': {'accepted': []}}
        run = {'results': [{'id': 'x', 'arms': {'D': {'verdict': 'NOT_ENOUGH_INFO'}, 'H': h}}]}
        metrics = {'prediction_ledger': [{'id': 'x', 'gold': 'SUPPORTED'}]}
        with patch('scripts.report_layer_study.read', side_effect=[run, metrics]), \
             patch('scripts.report_layer_study.sha', return_value='bound'):
            result = test_flow(Path('unused'))
        self.assertEqual(len(result['changed_verdicts']), 1)
        self.assertEqual(result['changed_correctness'], [])


if __name__ == '__main__':
    unittest.main()
