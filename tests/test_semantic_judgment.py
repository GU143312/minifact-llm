import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import torch
import semantic_judgment as method
from semantic_recheck_cases import fixtures
from relation_semantic_cases import fixtures as old_fixtures
from scripts.semantic_recheck import metrics, slots


class Tokenizer:
    def encode(self, text, add_special_tokens=False):
        return [ord(c) for c in text]

    def decode(self, ids):
        return ''.join(chr(i) for i in ids)

    def apply_chat_template(self, messages, add_generation_prompt=True, tokenize=True):
        text = '\n'.join(m['role']+': '+m['content'] for m in messages)+'\nassistant:\n'
        return self.encode(text) if tokenize else text


class ToyModel(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding = torch.nn.Embedding(128, 1)
        self.eval()

    def get_input_embeddings(self):
        return self.embedding

    def forward(self, input_ids, attention_mask, use_cache, logits_to_keep):
        assert logits_to_keep == 2 and not use_cache
        last = input_ids[0, -1].item()
        logits = torch.zeros(1, 2, 128)
        logits[0, 0, 65:68] = torch.tensor([4., 3., 2.])
        # A has the highest first-token likelihood but cannot properly terminate.
        logits[0, 1, 127] = -10. if last == 65 else 5.
        return SimpleNamespace(logits=logits)


class SemanticJudgmentTests(unittest.TestCase):
    def test_fresh_census_scope_and_isolation(self):
        rows, refs = fixtures()
        self.assertEqual(len(rows), 60)
        self.assertEqual(len({r['id'] for r in rows}), 60)
        primary = [r for r in refs if r['kind'] == 'primary']
        self.assertEqual(len(primary), 36)
        for label in method.RELATIONS:
            self.assertEqual(sum(r['relation'] == label for r in primary), 12)
        self.assertEqual(sum(r['novel_group'] for r in primary), 12)
        self.assertFalse({r['text'] for r in rows} & {r['text'] for r in old_fixtures()[0]})
        for row in rows:
            dirty = {**row, 'gold': 'SECRET', 'critical_condition': 'SECRET', 'reviewer': 'SECRET'}
            request = method.request_for(dirty)
            self.assertEqual(set(request), {'statement', 'context', 'evidence'})
            self.assertNotIn('SECRET', json.dumps(request))
            self.assertNotIn(row['id'], json.dumps(request))

    def test_perturbations_keep_target_and_decisive_evidence(self):
        rows, refs = fixtures()
        indexed = {r['id']:r for r in rows}
        for ref in refs:
            if ref['parent']:
                row, parent = indexed[ref['id']], indexed[ref['parent']]
                self.assertEqual(row['text'], parent['text'])
                self.assertTrue(any(ref['decisive_evidence'] in e['answer'] for e in row['evidence']))
                if ref['kind'] == 'evidence_order':
                    self.assertEqual(row['evidence'], parent['evidence'][::-1])

    def test_letter_mapping_ties_and_structural_output(self):
        scores = [{'letter': c, 'sequence_logprob': -i-1.} for i,c in enumerate('ABC')]
        for rotation, expected in enumerate(method.RELATIONS):
            result = method.choose(scores, rotation)
            self.assertEqual(result['relation'], expected)
            self.assertEqual(method.serialize(expected)['verdict'], method.CANONICAL[expected])
        self.assertEqual(method.choose([{'letter':c,'sequence_logprob':-1.} for c in 'ABC'], 0)['relation'], 'unresolved')
        with self.assertRaises(ValueError):
            method.serialize('invented')

    def test_truncated_analysis_is_not_consumed(self):
        truncated = {'consumed': False, 'generation': {'ended_with_eos': False, 'raw_response': 'unfinished'}}
        self.assertIsNone(method.consumed_analysis(truncated))
        self.assertNotIn('untrusted_analysis', method.request_for(fixtures()[0][0], method.consumed_analysis(truncated)))
        with self.assertRaises(ValueError):
            method.consumed_analysis({**truncated, 'consumed': True})

    def test_complete_candidate_scoring_and_replay_reject_tampering(self):
        row = fixtures()[0][0]
        base = SimpleNamespace(model=ToyModel(), tokenizer=Tokenizer())
        with patch('torch.cuda.synchronize'), patch('torch.cuda.reset_peak_memory_stats'), patch('torch.cuda.max_memory_allocated', return_value=0):
            value = method.score(base, 127, row, 0)
        self.assertEqual(value['selection']['letter'], 'B')
        self.assertEqual(value['selection']['relation'], 'contradicts')
        self.assertGreater(value['candidates'][0]['token_logprobs'][0], value['candidates'][1]['token_logprobs'][0])
        method.audit_score(value, base.tokenizer, 127, row, 0)
        changed = copy.deepcopy(value)
        changed['candidates'][0]['sequence_logprob'] += 1.
        with self.assertRaises(ValueError):
            method.audit_score(changed, base.tokenizer, 127, row, 0)
        changed = copy.deepcopy(value)
        changed['messages'][1]['content'] += ' gold=TRUE'
        with self.assertRaises(ValueError):
            method.audit_score(changed, base.tokenizer, 127, row, 0)

    def test_boundary_merge_is_rejected(self):
        class Merge(Tokenizer):
            def encode(self, text, add_special_tokens=False):
                ids = super().encode(text)
                if text.endswith('assistant:\nA'):
                    ids[-2:] = [120]
                return ids
        with self.assertRaises(ValueError):
            method.encode(Merge(), 'system', {}, 127)

    def test_selection_prefers_simpler_arm_only_after_equal_semantics(self):
        _, refs = old_fixtures()
        refs = [r for r in refs if r['kind'] == 'primary']
        results = [{'id':ref['id'], 'classifications': {a+str(i): {'selection': {'relation':ref['relation']}}
                   for a in ('S','G') for i in range(3)}, 'analysis': {'consumed':True,
                   'generation':{'ended_with_eos':True,'raw_response':'comparison'}}, 'baselines':{}} for ref in refs]
        reg = {'stage':'dev','expectations':refs,'selection_rule':'fixed'}
        run = {'registration_sha256':'hash','results':results,'counts':{}}
        self.assertEqual(metrics(run, reg)['selection']['arm'], 'S')
        results[0]['classifications']['S0']['selection']['relation'] = 'unresolved'
        self.assertEqual(metrics(run, reg)['selection']['arm'], 'G')
        self.assertEqual(len(slots('test', {'kind':'primary'}, 'G')), 4)
        self.assertEqual(len(slots('test', {'kind':'paraphrase'}, 'G')), 2)


if __name__ == '__main__':
    unittest.main()
