"""Tests for compact call validation, reporting, and result-independent screening."""
import unittest
from copy import deepcopy

from accuracy_study.design import T, F, U
from accuracy_study.report import limits, movement, parse_call
from accuracy_study.verify import check_selection, check_totals


class StageAudit(unittest.TestCase):
    def setUp(self):
        self.reg = {'label_ids': {'TRUE': 17, 'FALSE': 18, 'UNKNOWN': 19}}
        self.item = dict(peak_bytes='100', input_tokens='10', generated_tokens='2', first_token='17',
                         eos='1', seconds='0.25', lp_TRUE='-0.15', lp_FALSE='-3', lp_UNKNOWN='-5',
                         generated_label_lp='-0.15', verdict=T)

    def test_score_reconstruction(self):
        self.assertEqual(parse_call(self.item.copy(), self.reg)['verdict'], T)
        for change in [dict(first_token='18'), dict(verdict=F), dict(eos='0'), dict(peak_bytes='0'),
                       dict(generated_tokens='17'), dict(lp_FALSE='nan'), dict(lp_UNKNOWN='-0.25'),
                       dict(generated_label_lp='-0.17')]:
            with self.assertRaises(ValueError):
                parse_call({**self.item, **change}, self.reg)
        x = {**self.item, 'eos': '0', 'verdict': 'INVALID', 'generated_label_lp': ''}
        self.assertIsNone(parse_call(x, self.reg)['verdict'])

    def test_loss_independent_of_confidence(self):
        self.assertEqual(movement(T, T, U), 'loss')
        self.assertEqual(movement(F, U, F), 'win')
        self.assertEqual(movement(F, T, None), 'both_incorrect')
        self.assertEqual(movement(F, F, F), 'both_correct')

    def test_hindsight_not_a_candidate(self):
        x = limits([U, F, T, F, None], [T, F, F, T, T],
                   [[T, F, U, F, None], [F, T, F, F, T]])
        self.assertEqual(x, dict(required_for_over_80=5, perfect_refute_only=2,
                                 perfect_abstentions_only=3, could_be_right_in_registered_menu=4))

    def test_independent_recount(self):
        rows = [dict(method='SAFE', benchmark=T, direct=U, predicted=U, delta_accuracy=0,
                     delta_strict=0, delta_missed=0, delta_fp=0),
                dict(method='SAFE', benchmark=F, direct=T, predicted=F, delta_accuracy=1,
                     delta_strict=-1, delta_missed=-1, delta_fp=0)]
        counts = dict(correct=1, n=2, strict=0, missed=0, abstain=1, fp=0, decided=1,
                      supported=1, refuted=1, invalid=0)
        self.assertEqual(check_totals(rows, counts), counts)
        altered = deepcopy(rows)
        altered[1]['delta_strict'] = 0
        with self.assertRaises(ValueError):
            check_totals(altered, counts)
        with self.assertRaises(ValueError):
            check_totals(rows, dict(counts, correct=2))
        self.assertIsNone(check_selection({'D': counts, 'SAFE': counts,
                                           'E': dict(counts, correct=2)}, ['SAFE']))
