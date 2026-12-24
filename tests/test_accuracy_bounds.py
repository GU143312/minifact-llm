"""The ceilings must contain the observed answer without changing the scored policy."""
import itertools
import unittest

from accuracy_study.bounds import hypothetical_repairs, inspect_case, permitted
from accuracy_study.design import F, T, U, FEATURES, READINGS, decide


def model(b):
    return {'features': list(FEATURES), 'weights': [b]+[0.]*6}


def calls(values):
    return {k: {'verdict': v, 'first_label_lp': {'TRUE': -1., 'FALSE': -1., 'UNKNOWN': -4.}}
            for k, v in zip(READINGS, values)}


class BoundTests(unittest.TestCase):
    def test_extremes_cover_all_reachable_decisions(self):
        for values in itertools.product((T, F, U), repeat=len(READINGS)):
            c = calls(values)
            actual = {decide('RESCUE', c, model(b)) for b in (-3., 0., 3.)}
            self.assertEqual(permitted(c), actual)

    def test_invalid_auxiliary_repaired_only_in_hindsight(self):
        c = calls([U, T, None, T, None, T, F])
        self.assertEqual(len(list(hypothetical_repairs(c))), 7)
        result = inspect_case(c, T, model(3.))
        self.assertEqual(result['reason'], 'invalid_dependency')
        self.assertFalse(result['flexible_scores'])
        self.assertTrue(result['flexible_format'])
        self.assertIsNone(c['B']['verdict'])
        self.assertEqual(decide('RESCUE', c, model(3.)), U)

    def test_fixed_protection_and_votes(self):
        protected = calls([F, T, T, T, T, T, F])
        self.assertFalse(inspect_case(protected, T, model(3.))['flexible_both'])
        absent = calls([U, T, T, F, T, T, T])
        self.assertEqual(inspect_case(absent, T, model(3.))['reason'], 'vote_gate')
        weak = calls([U, T, T, T, T, T, F])
        self.assertEqual(inspect_case(weak, T, model(0.))['reason'], 'score_gate')
        self.assertEqual(inspect_case(weak, T, model(3.))['reason'], 'corrected')
