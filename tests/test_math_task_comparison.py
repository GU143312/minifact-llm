import copy
import json
import unittest
import math_task_comparison as study
from scripts.minimal_claims_run import specifications as old_specifications


def records(row, facts):
    def record(side):
        parsed = study.api.parse({'ended_with_eos': True, 'raw_response': json.dumps({'facts': facts if side == 'claim' else []})}, row, side)
        return {'output': parsed, 'input_tokens': 10, 'output_tokens': 10, 'seconds': 1}
    return {'claim': record('claim'), 'evidence': record('evidence'),
            'direct': {'output': {'label': row['reference']['relation']}, 'input_tokens': 10, 'output_tokens': 1, 'seconds': 1}}


def review(matches=(), non_atomic=(), errors=(), extra=()):
    return {'matches': list(matches), 'non_atomic': list(non_atomic), 'introduced_errors': list(errors),
            'extra_claims': list(extra), 'note': 'Test alignment', 'evidence_review': 'No evidence items'}


class TaskComparisonTests(unittest.TestCase):
    def test_exact_rerun_inputs_and_reference_isolation(self):
        prior = {'cases': study.api.CASES, 'prompt': study.api.PROMPT, 'schema': study.api.SCHEMA}
        old = old_specifications(prior, '7b')
        new = [s for s in study.specifications(study.api.CASES) if s['cohort'] == 'rerun']
        for a, b in zip(old, new):
            self.assertEqual({k: a[k] for k in ('id', 'arm', 'system', 'request', 'cap', 'schema')},
                             {k: b[k] for k in ('id', 'arm', 'system', 'request', 'cap', 'schema')})
        poisoned = copy.deepcopy(study.api.CASES)
        for row in poisoned: row['reference'] = {'POISON': 'hidden answer'}
        self.assertEqual(study.specifications(poisoned), study.specifications(study.api.CASES))
        self.assertEqual(len(study.specifications(poisoned)), 51)

    def test_merged_facts_are_covered_but_not_independent(self):
        row = study.FRESH[0]; rec = records(row, [{'text': row['text'], 'quote': row['text']}])
        matches = [{'reference_index': i, 'automatic_index': 0, 'retained': [0]} for i in (0, 1)]
        t = study.score_case(row, rec, review(matches, [0]))
        self.assertEqual((t['identified_facts'], t['independently_identified_facts'], t['fully_faithful_facts']), (2, 0, 2))
        with self.assertRaisesRegex(ValueError, 'Merged facts'): study.score_case(row, rec, review(matches))

    def test_empty_and_truncated_remain_in_denominators(self):
        row = study.FRESH[0]; rec = records(row, [])
        rec['claim']['output'] = study.api.parse({'ended_with_eos': False, 'raw_response': '{}'}, row, 'claim')
        t = study.score_case(row, rec, review())
        self.assertEqual((t['reference_facts'], t['reference_qualifiers'], t['identified_facts'], t['claim_truncated']), (2, 2, 0, 1))

    def test_exact_quote_does_not_rescue_false_text(self):
        row = study.FRESH[1]; rec = records(row, [{'text': 'Pelan approved the permit.', 'quote': row['text']}])
        t = study.score_case(row, rec, review([{'reference_index': 0, 'automatic_index': 0, 'retained': []}],
                                             errors=[{'index': 0, 'note': 'Reversed negation'}]))
        self.assertEqual((t['claim_quotes_unique'], t['fully_faithful_facts'], t['introduced_wrong_claims']), (1, 0, 1))

    def test_repeated_quote_keeps_ambiguity(self):
        row = study.FRESH[4]; rec = records(row, [{'text': 'Taro said the hatch was sealed.', 'quote': 'The hatch is sealed.'}])
        t = study.score_case(row, rec, review([{'reference_index': 0, 'automatic_index': 0, 'retained': [0]}]))
        self.assertEqual(t['claim_quotes_ambiguous'], 1); self.assertEqual(t['claim_exact_candidates'], 2)
        self.assertEqual(t.get('claim_quotes_unique', 0), 0)

    def test_duplicate_reference_and_unreviewed_outputs_rejected(self):
        row = study.FRESH[0]; rec = records(row, [{'text': row['text'], 'quote': row['text']}])
        m = {'reference_index': 0, 'automatic_index': 0, 'retained': [0]}
        with self.assertRaisesRegex(ValueError, 'double counted'): study.score_case(row, rec, review([m, m], [0]))
        with self.assertRaisesRegex(ValueError, 'Unmatched'): study.score_case(row, rec, review())

    def test_old_reviews_recompute_existing_counts(self):
        from next_eval.common import ROOT, read
        prior = read(ROOT / 'reports/minimal_claims_20261203/summary.json')
        for model in prior['models'].values():
            for c in model['cases']:
                actual = study.score_case(c['input'], c['outputs'], c['review'])
                for key, value in c['metrics'].items():
                    self.assertEqual(actual.get(key, 0), value, (c['id'], key))


if __name__ == '__main__': unittest.main()
