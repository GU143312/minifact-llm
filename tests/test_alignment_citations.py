"""Do not conflate the direction of a quotation, its evidential value and the story verdict."""
import unittest

from alignment_study.citations import budget, validate
from alignment_study.shared import T, F


class PassageAudit(unittest.TestCase):
    def test_matching_text_alone_is_not_sufficient(self):
        items = [dict(relation=T, vote=T, reason='assertion'),dict(relation=T,vote=T,reason='attribution')]
        rec = budget(items)
        self.assertEqual(rec['literal'],2)
        self.assertEqual(rec['stages'],{'no_basis':2})

    def test_disagreement_masks_positive_grounding(self):
        item = dict(relation=F,vote=T,reason='grounded')
        rec = budget([item])
        self.assertEqual(rec['contrary_sufficient'],1)
        self.assertEqual(rec['stages'],{'direction_unconfirmed':1})

    def test_entire_partition(self):
        rows = [dict(relation=k,vote=F,reason=r) for k,r in
                [(T,'assertion'), (F,'grounded'),(F,'attribution'),('partial','scope')]]
        rec = budget(rows)
        self.assertEqual(rec['n'], sum(rec['stages'].values()))
        self.assertEqual(rec['stages'],dict(direction_unconfirmed=2,grounded=1,no_basis=1))

    def test_missing_notes_rejected(self):
        with self.assertRaises(ValueError):
            validate('SG','')

    def test_incompatible_codes_rejected(self):
        for code in ['PG','XG','BG','SB','BX','AX','RC','PX','P','SSS']:
            with self.assertRaises(ValueError):
                validate(code,'Examples with inconsistent codes')
        for code in ['SG','RG','RA','SQ','PM','XX','BC']:
            validate(code,'Examples of valid forms')


if __name__ == '__main__':
    unittest.main()
