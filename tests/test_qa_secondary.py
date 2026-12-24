import unittest

from direct_study.common import F,T,U
from qa_study.secondary import skipped,transitions
from qa_study.control import summarize


class Secondary(unittest.TestCase):
    def test_changed_and_filled(self):
        g = dict(labels=['D','C'],cases=[
            ['1','T','T','F'],['2','T','F','T'],['3','T','U','T'],
            ['4','F','U','T'],['5','F','T','F'],['6','F','F','F']])
        v = transitions(g)
        self.assertTrue(v['C']['gained_in_both'])
        self.assertFalse(v['C']['both_over_80'])
        self.assertEqual(v['C']['supported'],dict(n=3,correct=2,baseline=1,
                         repaired=1,lost=1,filled_correct=1,filled_wrong=0))
        self.assertEqual(v['C']['refuted']['filled_wrong'],1)
        self.assertEqual(v['D']['refuted']['repaired'],0)

    def test_skipped_only_nli(self):
        x = dict(truth=F,D=U,C=T,H=F,panel='extra',deferred=2,evidence_n=7)
        result = skipped([x])['extra']['at_least_one_over_limit']
        self.assertEqual((result['news'],result['questions'],result['bypassed']),(1,7,2))
        self.assertEqual(result['counts']['H']['correct_refuted'],1)
        self.assertEqual(result['counts']['C']['strict'],1)

    def test_substitution(self):
        x = dict(original=T,donor=F,D=[T,U],C=[F,T],W=[U,T])
        y = dict(original=T,donor=T,D=[F,F],C=[U,U],W=[T,F])
        v = summarize([x,y])
        self.assertEqual(v['D']['undecided'],1)
        self.assertEqual(v['C']['source'],1)
        self.assertEqual(v['W']['changed'],2)
        self.assertEqual(v['W']['binary_flip'],1)
