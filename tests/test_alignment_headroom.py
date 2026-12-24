"""Check that post-hoc improvements count records only once and preserve both risk directions."""
from unittest import TestCase
from alignment_study import headroom
from alignment_study.shared import T, F, U


def example():
    def case(code, truth, vote, numeric, relation=None):
        r = dict(id=code, extra=False, truth=truth, main=dict(score=vote, D=U), number=numeric)
        if relation:
            r['review'] = dict(relation=relation, reason='evidence')
        return r
    rows = [case(1,T,F,True,T), case(2,F,T,True,F), case(3,T,T,False,T),
            case(4,F,T,False,T), case(5,T,F,False), case(6,F,T,True), dict(extra=True)]
    notes = [dict(id=5, relation=U, reason='scope'), dict(id=6, relation=U, reason='medium')]
    return rows, notes


class CorrectionTests(TestCase):
    def test_correct_only_eligible_cases_once(self):
        result = headroom.report(*example())
        self.assertEqual(result['n'], 6)
        self.assertEqual(result['errors'][F], dict(aligned=1, opposite=1, medium=1))
        self.assertEqual(result['errors'][T], dict(aligned=1, scope=1))
        bounds = result['scenarios']
        self.assertEqual(bounds['observed']['correct'], 1)
        self.assertEqual(bounds['aligned']['eligible'], 3)
        self.assertEqual(bounds['aligned']['fixed'], 2)
        self.assertEqual(bounds['numeric_or_aligned']['fixed'], 3)
        self.assertEqual(bounds['numeric_or_aligned']['correct'], 4)
        self.assertEqual(bounds['not_missing']['fixed'], 3)
        after = bounds['scope_or_aligned']
        self.assertEqual((after['strict'], after['missed'], after['fp']), (2, 2, 0))

    def test_reject_missing_duplicate_or_swapped_notes(self):
        rows, notes = example()
        for alternative in (notes[:1], notes + notes[:1], [*notes[:1], dict(notes[1], id=2)]):
            with self.assertRaises(ValueError):
                headroom.report(rows, alternative)

    def test_unresolved_prediction_is_not_an_error_of_the_two_class_scorer(self):
        rows, notes = example()
        rows[0]['main']['score'] = U
        with self.assertRaises(ValueError):
            headroom.report(rows, notes)
