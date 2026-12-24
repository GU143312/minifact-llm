"""Unit tests for preregistered study decisions without a model or an answer key."""
import itertools
import json
import math
from pathlib import Path
import tempfile
import unittest

from accuracy_study.design import (CANDIDATES, FEATURES, F, READINGS, T, U, choose,
                                   counts, decide, eligible, features, fit, headline, request, score)
from accuracy_study.trial import (METHODS, confidence, packets, projection, score_type,
                                  sealed, thresholds, verify_projection)
from next_eval.backend import JUDGE, payload
from next_eval.common import write_new


def reading(label, margin=0):
    return dict(verdict=label, first_label_lp={'TRUE': -12+margin/2, 'FALSE': -12-margin/2,
                                              'UNKNOWN': -8}, label_lp=-.15)


def fixed(p):
    return dict(features=list(FEATURES), weights=[math.log(p/(1-p)), 0, 0, 0, 0, 0, 0])


class AccuracyStudy(unittest.TestCase):
    def test_key_uses_public_projection(self):
        context = {'speaker': 'staff', 'location_ISO_code': 'GB', 'claim_date': '2021-02-03'}
        item = {'id': 'demo', 'text': 'The shop closed.', 'context': context, 'evidence': []}
        data = {**item, 'context': {**context, 'reporting_source': 'private'},
                'upstream_record': {'questions': []}}
        verify_projection([item], [data])
        for changed in ({'text': 'The shop opened.'}, {'id': 'other'}, {'evidence': [{}]},
                        {'context': {**context, 'speaker': 'someone else'}}):
            with self.assertRaises(ValueError):
                verify_projection([{**item, **changed}], [data])

    def test_same_packet(self):
        row = {'id': 'private', 'text': 'A full statement.', 'gold': 'forbidden',
               'context': {'speaker': 'speaker', 'claim_date': 'day'},
               'evidence': [{'question': f'what {i}?', 'answer': f'reply {i}',
                             'url': 'https://hidden'} for i in (1, 2)]}
        prior = payload(row, 'D')
        self.assertEqual(request(row, 'D'), (JUDGE, prior))
        self.assertEqual(list(request(row, 'D')[1]), list(prior))
        self.assertEqual(request(row, 'E'), (JUDGE, prior))
        self.assertEqual(list(request(row, 'E')[1]), ['evidence', 'context', 'statement'])
        for key in READINGS:
            system, data = request(row, key)
            s = json.dumps(data)
            for part in ('forbidden', 'private', 'https://hidden'):
                self.assertNotIn(part, s + system)
            for part in ('what 1?', 'what 2?', 'reply 1', 'reply 2', 'A full statement.', 'day'):
                self.assertIn(part, s)

    def test_stage_integrity(self):
        rows, meta = packets()
        self.assertEqual([len(r) for r in rows.values()], [80, 56, 200])
        self.assertEqual(sum(m['n'] for m in meta.values()), 336)
        self.assertEqual(projection('fit'), (list(READINGS), {}, None))
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)
            write_new(p/'fit'/'outcome.json', {'model': {}})
            write_new(p/'dev'/'outcome.json', {'winner': None})
            with self.assertRaises(ValueError):
                projection('history', p)
            with self.assertRaises(FileNotFoundError):
                sealed('dev', p)

    def test_guard_for_all_outputs(self):
        keys = ('D', 'Y', 'N', 'Q', 'B', 'L')
        for labels in itertools.product((T, F, U, None), repeat=len(keys)):
            calls = {k: reading(v) for k, v in zip(keys, labels)}
            new = decide('SAFE', calls)
            self.assertTrue(new != T or labels[0] == T)
            self.assertTrue(labels[0] != F or new == F)
            calls['E'] = reading(T)
            for p in (.1, .5, .9):
                v = decide('RESCUE', calls, fixed(p))
                self.assertTrue(labels[0] != F or v == F)
                if None in labels:
                    self.assertEqual((new, v), (labels[0], labels[0]))

    def test_policies(self):
        c = {k: reading(T) for k in READINGS}
        self.assertEqual(decide('PAIR', c), U)
        self.assertEqual(decide('VOTE', c), T)
        c.update(D=reading(U), N=reading(F))
        self.assertEqual(decide('RESCUE', c, fixed(.8)), T)
        self.assertEqual(decide('RESCUE', c, fixed(.6)), U)
        self.assertEqual(decide('SAFE', c), U)
        self.assertEqual(decide('CAL', c, fixed(.5)), U)
        c.update(Y=reading(F), N=reading(T), L=reading(F), B=reading(F))
        self.assertEqual(decide('PAIR', c), F)
        self.assertEqual(decide('VOTE', c), F)
        self.assertEqual(decide('SAFE', c), F)
        self.assertEqual(decide('RESCUE', c, fixed(.1)), F)
        c['N'] = reading(None)
        self.assertIsNone(decide('CAL', c, fixed(.8)))
        self.assertIsNone(decide('VOTE', c))
        self.assertEqual(decide('SAFE', c), U)

    def test_only_held_fit_labels(self):
        calls = {k: reading(T, x) for k, x in zip(READINGS, [14, -14, 4, -4, 0, 2, -2])}
        self.assertEqual(features(calls), [2, -2, 1, -1, 0, .5])
        x = [features(calls), [-i for i in features(calls)]]*20
        result = fit(x, [T, F]*20)
        self.assertGreater(score(calls, result), .8)
        calls['B']['first_label_lp']['TRUE'] = float('nan')
        with self.assertRaises(ValueError):
            features(calls)
        with self.assertRaises(ValueError):
            fit(x, [T]*len(x))

    def test_scores_separate_and_ties(self):
        self.assertEqual(thresholds([None]+list(range(10))), {'0': 0, '10': 1, '20': 2})
        self.assertEqual(set(thresholds([None]).values()), {None})
        self.assertEqual(thresholds([1, 1, 1, 2, 3])['20'], 1)
        self.assertNotEqual(score_type('CAL'), score_type('D'))
        c = {k: reading(T) for k in READINGS}
        self.assertIsNone(confidence('PAIR', c, None, T))
        self.assertIsNone(confidence('D', c, None, U))
        self.assertEqual(confidence('D', c, None, T), -.15)
        self.assertEqual(confidence('VOTE', c, None, T), .8)

    def test_strict_target_and_risks(self):
        result = counts([T, T, T, F, F, F, F], [T, F, None, U, T, F, None])
        self.assertEqual((result['correct'], result['strict'], result['missed'],
                          result['fp'], result['decided'], result['invalid']), (2, 1, 3, 1, 4, 2))
        b = dict(n=200, refuted=100, supported=100, correct=144, strict=12, missed=31, fp=13)
        self.assertFalse(headline(dict(b, correct=160), b)['over_80'])
        self.assertTrue(all(headline(dict(b, correct=161, strict=10, missed=15), b).values()))
        for key in ('strict', 'missed', 'fp'):
            self.assertFalse(eligible(b, {**b, 'correct': 166, key: b[key]+1}))
        with self.assertRaises(ValueError):
            counts([T, F], [T])

    def test_screens_no_post_hoc_control(self):
        self.assertEqual(len(CANDIDATES), 7)
        m = {k: dict(correct=35, n=56, refuted=28, supported=28, strict=4, missed=9,
                     fp=4, seconds=2) for k in METHODS}
        m['E']['correct'] = 55
        m['B']['correct'] = 56
        self.assertIsNone(choose(m))
        m['Q'].update(correct=39, seconds=1)
        m['VOTE'].update(correct=40)
        self.assertEqual(choose(m), 'VOTE')
        m['Q'].update(correct=40)
        self.assertEqual(choose(m), 'Q')
        m['VOTE']['missed'] = 8
        self.assertEqual(choose(m), 'VOTE')
        m['VOTE']['fp'] += 1
        self.assertEqual(choose(m), 'Q')
