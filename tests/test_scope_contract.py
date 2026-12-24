import json
import unittest
from collections import Counter
from scope_contract import interface as api, study
from scope_contract.cases import fresh
from math_task_comparison import FRESH


def generation(value, complete=True):
    return {'raw_response': json.dumps(value), 'ended_with_eos': complete}


class ScopeContractTests(unittest.TestCase):
    def test_census_and_information_boundaries(self):
        rows = fresh(); specs = study.specifications(FRESH, rows)
        self.assertEqual(Counter(x['reference']['relation'] for x in rows), dict(supports=6, contradicts=6, unresolved=6))
        self.assertEqual(len(specs), 169)
        self.assertEqual(len({(x['id'], x['arm']) for x in specs}), 169)
        for s in specs:
            self.assertNotIn('reference', s['request']); self.assertNotIn('reference_reason', s['request'])
            if s['arm'].endswith('_claim'):
                self.assertNotIn('question', s['request']); self.assertNotIn('answer', s['request'])
        for group in {x['group'] for x in rows}:
            pair = [x for x in rows if x['group'] == group]
            self.assertEqual(pair[0]['text'], pair[1]['text'])
            self.assertEqual(pair[0]['reference']['facts'], pair[1]['reference']['facts'])

    def test_relation_ablation_inputs(self):
        specs = study.specifications([], fresh())
        for row in fresh():
            arms = {s['arm']: s for s in specs if s['id'] == row['id']}
            self.assertEqual(arms['baseline']['request'], arms['guided']['request'])
            self.assertEqual(arms['guided_units']['request'], arms['dual']['request'])
            self.assertEqual(arms['guided']['system'], arms['guided_units']['system'])

    def test_quotes_unicode_and_repeated_source_positions(self):
        text = '  Zo said, "🗝 is here."  Zo said, "🗝 is here."'
        units = api.units(text)
        self.assertEqual(len(units), 2)
        for u in units: self.assertEqual(text[u['start_idx']:u['end_idx']], u['text'])
        row = dict(fresh()[0], text=text)
        parsed = api.parse_extraction(generation({'facts': [{'text': 'Zo said the key is here.', 'kind': 'reported_speech', 'source_ids': ['S2']}]}), row, 'claim')
        f = parsed['facts'][0]
        self.assertEqual(f['locator']['status'], 'ambiguous')
        self.assertEqual(f['envelope']['start_idx'], units[1]['start_idx'])

    def test_invalid_pointer_or_truncation_is_not_repaired(self):
        row = fresh()[0]
        for ids in [['S404'], ['S1', 'S1']]:
            out = api.parse_extraction(generation({'facts': [{'text': 'Invented', 'kind': 'event', 'source_ids': ids}]}), row, 'claim')
            self.assertFalse(out['schema_valid']); self.assertEqual(out['facts'], [])
        self.assertFalse(api.parse_extraction(generation({'facts': []}, False), row, 'claim')['complete'])

    def test_pointer_validity_does_not_certify_truth(self):
        row = fresh()[0]
        out = api.parse_extraction(generation({'facts': [{'text': 'The inspector won a race.', 'kind': 'event', 'source_ids': ['S1']}]}), row, 'claim')
        self.assertTrue(out['schema_valid'])
        self.assertEqual(out['facts'][0]['text'], 'The inspector won a race.')
        self.assertNotIn('semantically_valid', out)

    def test_entailment_truth_table_and_no_silent_unknown(self):
        row = fresh()[0]
        def side(value): return dict(established=value, source_ids=['S1'] if value else [], reason='Evidence check.')
        for a, b, label in [(True,False,'supports'),(False,True,'contradicts'),(False,False,'unresolved'),(True,True,'execution_failure')]:
            out = api.parse_relation(generation(dict(support=side(a), refutation=side(b))), row)
            self.assertEqual(out['label'], label)
        bad = dict(support=side(True), refutation=side(False)); bad['support']['source_ids'] = []
        self.assertEqual(api.parse_relation(generation(bad), row)['label'], 'execution_failure')
        bad['support'] = side(False); bad['refutation']['source_ids'] = ['S1']
        self.assertEqual(api.parse_relation(generation(bad), row)['label'], 'execution_failure')

    def test_decimal_and_scope_remain_in_original_units(self):
        text = 'All 3 pumps except one were tested at 2.5 bar. The other was not tested.'
        spans = api.units(text)
        self.assertEqual(len(spans), 2)
        self.assertIn('except one', spans[0]['text']); self.assertIn('2.5', spans[0]['text'])


if __name__ == '__main__': unittest.main()
