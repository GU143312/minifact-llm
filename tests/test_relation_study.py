import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import relation_study as study
from next_eval.backend import EvaluationBackend, JUDGE, payload
from next_eval.common import read, write_new
from tests.test_next_evaluation import generation, row


class Script(EvaluationBackend):
    def __init__(self, card='{"rel":"S","ids":[1],"chk":"ANNNAA"}', eos=True):
        super().__init__(); self.card = card; self.eos = eos; self.requests = []

    def generate(self, system, request, role):
        self.requests.append((system, copy.deepcopy(request), role))
        return generation(system, request, role, self.card if role == 'feedback' else 'TRUE',
                          self.eos if role == 'feedback' else True)

    def run(self, value, arm):
        return study.run_arm(self, value, arm)


class RelationTests(unittest.TestCase):
    def test_D_is_exact_historical_baseline(self):
        current, historical = Script(), Script()
        actual = current.run(row(), 'D')
        expected = EvaluationBackend.run(historical, row(), 'D')
        self.assertEqual(actual, expected)
        self.assertEqual(current.requests, historical.requests)
        study.ReplayRelation(actual).check(row(), 'D')

    def test_full_input_and_same_final_prompt_budget(self):
        requests = {}
        for arm in ('C', 'R'):
            b = Script(); result = b.run(row(), arm); requests[arm] = b.requests
            self.assertEqual(len(result['calls']), 2)
            self.assertEqual([c['generation']['generation_params']['max_new_tokens'] for c in result['calls']], [64, 16])
            self.assertEqual(b.requests[0][1], payload(row(), 'D'))
            self.assertEqual({k: v for k, v in b.requests[1][1].items() if k != 'untrusted_relation_card'}, payload(row(), 'D'))
            study.ReplayRelation(result).check(row(), arm)
        self.assertEqual(requests['C'][1], requests['R'][1])
        self.assertEqual(requests['R'][0][0], requests['C'][0][0]+study.CHECKLIST)

    def test_labels_annotations_ids_and_urls_excluded(self):
        value = row()
        value.update(gold='SECRET-GOLD', checked={'reason': 'SECRET-ANNOTATION'}, D='SECRET-OUTPUT')
        for arm in study.ARMS:
            b = Script(); b.run(value, arm)
            raw = json.dumps(b.requests)
            for secret in ('SECRET-ID', 'SECRET-GOLD', 'SECRET-ANNOTATION', 'SECRET-OUTPUT', 'false-verdict', 'https://'):
                self.assertNotIn(secret, raw)
        self.assertEqual(value['text'], row()['text'])

    def test_invalid_and_truncated_card_falls_back_without_retry(self):
        for text, eos in [('bad', True), ('{"rel":"S","ids":[1],"chk":"AAAAAA"}', False)]:
            b = Script(text, eos); result = b.run(row(), 'R')
            self.assertTrue(result['fallback_to_D'])
            self.assertEqual(b.requests[-1], (JUDGE, payload(row(), 'D'), 'decision'))
            self.assertEqual(len(b.requests), 2)
            self.assertEqual(result['calls'][0]['generation']['raw_response'], text)
            study.ReplayRelation(result).check(row(), 'R')

    def test_card_parser_rejects_bad_shapes_duplicates_bool_float_and_unknown_ids(self):
        bad = ['[]', 'null', '"a"', '{"rel":"S","rel":"R","ids":[],"chk":"AAAAAA"}',
               '{"rel":"S","ids":[true],"chk":"AAAAAA"}',
               '{"rel":"S","ids":[1.0],"chk":"AAAAAA"}',
               '{"rel":"S","ids":[1,1],"chk":"AAAAAA"}',
               '{"rel":"S","ids":[0],"chk":"AAAAAA"}',
               '{"rel":"S","ids":[3],"chk":"AAAAAA"}',
               '{"rel":"S","ids":[1,2,3,4,5],"chk":"AAAAAA"}',
               '{"rel":"S","ids":{},"chk":"AAAAAA"}',
               '{"rel":"S","ids":[],"chk":"AAAAA"}',
               '{"rel":"S","ids":[],"chk":"AAAAAB"}',
               '{"rel":"S","ids":[],"chk":"AAAAAA","label":"TRUE"}',
               '{"rel":"TRUE","ids":[],"chk":"AAAAAA"}']
        for raw in bad:
            with self.subTest(raw=raw):
                parsed = study.parse_card({'raw_response': raw, 'ended_with_eos': True}, 2)
                self.assertFalse(parsed['valid']); self.assertIsNone(parsed['card'])
        self.assertTrue(study.parse_card({'raw_response': '{"rel":"U","ids":[],"chk":"AXMUNN"}', 'ended_with_eos': True}, 2)['valid'])

    def test_replay_rejects_cap_prompt_order_and_result_tampering(self):
        result = Script().run(row(), 'R')
        mutations = [lambda r: r['calls'][0]['generation']['generation_params'].update(max_new_tokens=65),
                     lambda r: r['calls'][0]['generation']['messages'][0].update(content='changed'),
                     lambda r: r['calls'].reverse(),
                     lambda r: r.update(fallback_to_D=True),
                     lambda r: r['relation_card']['card'].update(ids=[2])]
        for mutate in mutations:
            bad = copy.deepcopy(result); mutate(bad)
            with self.assertRaises(ValueError):
                study.ReplayRelation(bad).check(row(), 'R')

    def test_every_gate_is_required_and_control_is_not_a_fallback(self):
        def metrics(correct):
            return {'correct_samples': correct, 'accuracy': correct/120, **{k: .1 for k in study.RISKS}}
        m = {'D': metrics(87), 'C': metrics(90), 'R': metrics(93)}
        self.assertTrue(study.gate(m, ['a', 'b'], [])['passed'])
        self.assertFalse(study.gate(m, [], [])['absolute_80_percent_met'])
        self.assertFalse(study.gate(m, ['a', 'b', 'c'], [])['passed'])
        self.assertFalse(study.gate(m, [], ['guard'])['passed'])
        for arm, field, value in [('R', 'correct_samples', 92), ('C', 'accuracy', 93/120),
                                  *[('R', k, .11) for k in study.RISKS]]:
            bad = copy.deepcopy(m); bad[arm][field] = value
            self.assertFalse(study.gate(bad, [], [])['passed'])
            self.assertEqual(study.gate(bad, [], [])['next_action'], 'stop_no_new_test_no_retuning')

    def test_completed_journal_calls_are_replayed_without_generation(self):
        class Cuda:
            def synchronize(self): pass
            def reset_peak_memory_stats(self): pass
            def max_memory_allocated(self): return 100
        class Torch: cuda = Cuda()
        class Base:
            def __init__(self): self.calls = 0
            def _generate(self, system, request, trace_logits, max_new_tokens):
                self.calls += 1
                role = 'decision' if trace_logits else 'feedback'
                return generation(system, request, role,
                                  'TRUE' if trace_logits else '{"rel":"S","ids":[1],"chk":"AAAAAA"}')
        with tempfile.TemporaryDirectory() as tmp:
            base = Base(); folder = Path(tmp)
            b = study.JournalRelation(base, folder, Torch())
            first = b.finish(b.run(row(), 'R'))
            self.assertEqual(base.calls, 2)
            resumed = study.JournalRelation(base, folder, Torch())
            self.assertEqual(resumed.finish(resumed.run(row(), 'R')), first)
            self.assertEqual(base.calls, 2)
            with self.assertRaises(FileExistsError):
                write_new(folder/'call_000.json', {})


if __name__ == '__main__':
    unittest.main()
