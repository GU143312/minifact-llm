import copy
import json
import unittest

import relation_format_v2 as fmt
import relation_semantic_diagnostic as diag
from relation_semantic_cases import fixtures
from next_eval.backend import payload


class CharacterTokenizer:
    def encode(self, text, add_special_tokens=False):
        return list(text.encode())

    def decode(self, ids):
        return bytes(ids).decode()


class SemanticDiagnosticTests(unittest.TestCase):
    def test_census_triplets_and_no_gold_in_payload(self):
        rows, refs = fixtures()
        self.assertEqual(len(rows), 40)
        self.assertEqual(sum(r['kind'] == 'primary' for r in refs), 24)
        self.assertEqual(len({r['id'] for r in rows}), 40)
        for row, ref in zip(rows, refs):
            self.assertEqual(row['id'], ref['id'])
            request = payload(row, 'D')
            self.assertEqual(set(request), {'statement', 'context', 'evidence'})
            self.assertNotIn(row['id'], json.dumps(request))
            self.assertNotIn(ref['rationale'], json.dumps(request))
        for group in {r['group'] for r in refs}:
            members = [r for r in refs if r['group'] == group and r['kind'] == 'primary']
            self.assertEqual({r['relation'] for r in members}, set(fmt.RELATIONS))
            selected = [r for r in rows if r['id'] in {x['id'] for x in members}]
            self.assertEqual(len({r['text'] for r in selected}), 1)
        calls = sum(sum(1 if a == 'D' or a.startswith('L') else 2 for a in diag.arms_for(r)) for r in refs)
        self.assertEqual(calls, 368)

    def test_perturbations_preserve_decisive_text_and_references(self):
        rows, refs = fixtures()
        lookup = {r['id']: r for r in rows}
        for ref in refs:
            if ref['parent']:
                row, parent = lookup[ref['id']], lookup[ref['parent']]
                self.assertEqual(row['text'], parent['text'])
                self.assertEqual(row['context'], parent['context'])
                self.assertTrue(any(ref['target_answer'] in e['answer'] for e in row['evidence']))
                if ref['kind'] == 'evidence_order':
                    self.assertEqual(row['evidence'], parent['evidence'][::-1])

    def test_original_prompts_identical_order_changes_only_enumeration(self):
        self.assertEqual(diag.mapper_prompt('C'), fmt.MAPPER)
        self.assertEqual(diag.mapper_prompt('R'), fmt.MAPPER+fmt.CHECKLIST)
        for i in (1, 2):
            enumeration = ', '.join(diag.ORDERS[i][:-1])+', or '+diag.ORDERS[i][-1]
            self.assertEqual(diag.mapper_prompt('R'+str(i)).replace(enumeration, 'supports, contradicts, or unresolved'),
                             diag.mapper_prompt('R'))

    def test_all_label_paths_allowed_and_early_eos_rejected(self):
        tok = CharacterTokenizer()
        grammar = diag.LabelGrammar(tok, 999)
        for relation in fmt.RELATIONS:
            tokens = tok.encode(relation+'\n')
            grammar.verify(tokens+[999])
            with self.assertRaises(ValueError):
                grammar.verify(tokens[:-1]+[999])
        with self.assertRaises(ValueError):
            grammar.verify([999])

    def test_stable_wrong_answers_not_counted_as_correct_invariance(self):
        rows, refs = fixtures()
        results = []
        for ref in refs:
            arms = {}
            for arm in diag.arms_for(ref):
                arms[arm] = {'relation': 'supports', 'verdict': 'SUPPORTED',
                    'relation_card': {'relation': 'supports', 'checks': {d:'aligned' for d in fmt.DIMENSIONS}},
                    'elapsed_seconds': 0, 'calls': []}
            results.append({'id': ref['id'], 'arms': arms})
        scores = diag.summarize(results, refs)
        self.assertEqual(scores['primary']['R']['complete_triplets']['correct'], 0)
        self.assertEqual(scores['order_controls']['R']['all_orders_agree']['correct'], 24)
        self.assertEqual(scores['order_controls']['R']['all_orders_correct']['correct'], 8)
        self.assertEqual(scores['invariance']['paraphrase']['R']['relation_unchanged']['correct'], 8)
        self.assertEqual(scores['invariance']['paraphrase']['R']['relation_both_correct']['correct'], 3)
        self.assertFalse(scores['diagnostic_gates']['R_each_relation_at_least_7_of_8'])


if __name__ == '__main__':
    unittest.main()
