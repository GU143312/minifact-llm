"""These summaries only inspect the counts and scores after the official comparison."""
import unittest

from direct_study.common import F,T,U,read
from transfer_study.diagnosis import REPORT,breakdown,diagnosis,fragility


class IndependentDiagnosis(unittest.TestCase):
    def test_approval_withdrawal(self):
        cases = [dict(truth=F,C=T,S=U)]*3+[dict(truth=T,C=T,S=T)]
        self.assertEqual(breakdown(cases),[dict(truth=F,old=T,new=U,n=3)])

    def test_crossing_and_existing_failure(self):
        self.assertEqual(fragility(4,18,190)['additional_new_to_cross_zero'],1)
        self.assertEqual(fragility(10,29,400)['additional_new_to_cross_zero'],2)
        self.assertEqual(fragility(4,13,190)['additional_new_to_cross_zero'],0)

    def test_against_archived_decisions(self):
        data = diagnosis()
        self.assertEqual(data,read(REPORT/'diagnosis.json'))
        self.assertEqual(sum(x['n'] for x in data['C_to_S']['time']),13)
        self.assertTrue(all(x['new']==U for x in data['C_to_S']['time']))
