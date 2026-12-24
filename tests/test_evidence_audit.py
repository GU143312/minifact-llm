import copy
import unittest
from scripts.evidence_audit import DIMS, validate, summarize
from next_eval.common import object_sha


def fixture():
    case = {'audit_id': 'EA001', 'source': 'Ada arrived in May.', 'context': {},
            'evidence': [{'id': 'E1', 'question': 'When did Ada arrive?', 'answer': 'May'}]}
    case['input_sha256'] = object_sha(case)
    packet = {'cases': [case]}
    row = {'audit_id': 'EA001', 'input_sha256': case['input_sha256'], 'relation': 'supports',
           'evidence_ids': ['E1'], 'qualifier_checks': {k: 'aligned' for k in DIMS},
           'reason': 'The QA identifies the same event and month.', 'issue_tags': ['none']}
    review = {'reviewer_type': 'agent', 'independent_blind_review': False, 'evaluator': 'Test Agent',
              'model_version_limitation': 'No independent reviewer', 'packet_sha256': object_sha(packet), 'items': [row]}
    return packet, review


class EvidenceAuditTests(unittest.TestCase):
    def test_omitted_or_duplicate_cases_rejected(self):
        p, r = fixture()
        self.assertTrue(validate(p, r)['passed'])
        for items in ([], r['items']*2):
            with self.assertRaises(ValueError): validate(p, {**r, 'items': items})

    def test_changed_input_or_unsupported_reference_rejected(self):
        p, r = fixture()
        changed = copy.deepcopy(p); changed['cases'][0]['source'] = 'Ada arrived in June.'
        with self.assertRaises(ValueError): validate(changed, r)
        for ids in ([], ['E2'], ['E1', 'E1']):
            bad = copy.deepcopy(r); bad['items'][0]['evidence_ids'] = ids
            with self.assertRaises(ValueError): validate(p, bad)

    def test_no_invented_independent_reviewer_or_missing_dimension(self):
        p, r = fixture()
        with self.assertRaises(ValueError): validate(p, {**r, 'independent_blind_review': True})
        del r['items'][0]['qualifier_checks']['time']
        with self.assertRaises(ValueError): validate(p, r)

    def test_uncertainty_and_label_disagreement_are_not_repair_gains(self):
        p, r = fixture(); cases = []; reviews = []; mapping = []; outcomes = []
        specs = [('SUPPORTED', 'SUPPORTED')]*37 + [('SUPPORTED', 'NOT_ENOUGH_INFO')]*14 + [('SUPPORTED', 'REFUTED')]*9
        specs += [('REFUTED', 'REFUTED')]*50 + [('REFUTED', 'NOT_ENOUGH_INFO')]*5 + [('REFUTED', 'SUPPORTED')]*5
        for n, (gold, pred) in enumerate(specs):
            alias = f'EA{n:03d}'; case = copy.deepcopy(p['cases'][0]); case['audit_id'] = alias
            case['input_sha256'] = object_sha({k: v for k, v in case.items() if k != 'input_sha256'}); cases.append(case)
            item = copy.deepcopy(r['items'][0]); item.update(audit_id=alias, input_sha256=case['input_sha256'], relation='insufficient')
            if n == 37: item['relation'] = 'supports'  # Recoverable abstention under the stated hypothesis.
            if n == 38: item['relation'] = 'contradicts'  # Conflicts with inherited gold; not a gain.
            reviews.append(item); mapping.append({'audit_id': alias, 'original_id': str(n)})
            outcomes.append({'id': str(n), 'gold': gold, 'arms': {'D': {'verdict': pred}}})
        packet = {'cases': cases}; review = {**r, 'items': reviews, 'packet_sha256': object_sha(packet)}
        result = summarize(packet, review, mapping, {'prediction_ledger': outcomes})
        self.assertEqual(result['candidate_repair_opportunities'], 1)
        self.assertEqual(result['by_outcome']['abstention']['decisive_conflicts_gold'], 1)
        self.assertEqual(result['by_outcome']['abstention']['insufficient'], 17)
        self.assertEqual(result['hypothetical_score_if_all_opportunities_fixed_and_no_harm'], 88/120)


if __name__ == '__main__': unittest.main()
