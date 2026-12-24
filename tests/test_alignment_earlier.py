"""Regression and integrity checks for the opt-in archive, independent of the raw files."""
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch
from alignment_study import ellipsis_analysis as a, earlier_source as src, check_claim as cc
from alignment_study.shared import T, F, U, read
from tests.test_alignment_check_claim import mock_release, JAN, DAY


class EarlierTests(TestCase):
    def test_separate_release_order_and_frozen_results(self):
        releases = src.releases()
        self.assertEqual(len(releases),7)
        self.assertEqual([t for t,_ in releases.values()],list(range(24288,24295)))
        data = read(a.DECISIONS)
        self.assertEqual(set(data),{'replay','archive'})
        for set_name, n in [('archive',55), ('replay',275)]:
            part = data[set_name]
            self.assertEqual(len(part),n)
            first = {r['release'] for r in part}
            self.assertEqual(n,len(first)*11)
            for r in part:
                for m in ['B','expanded']:
                    self.assertEqual((r['incomplete'][m],r['changed_gap'][m]),(U,U))
                    self.assertEqual(r['trace'][m],r['changed'][m]==F)
        a.verify()

    def test_cannot_clear_original_outcome_or_claim_unearned_location(self):
        data = read(a.DECISIONS)['archive']
        rows = deepcopy(data)
        r = next(x for x in rows if x['changed']['B']==F)
        r['changed']['expanded']=U
        with self.assertRaises(ValueError):
            a.summary(rows)
        v = next(x for x in data if x['changed']['expanded']==U)
        v['trace']['expanded']=True
        with self.assertRaises(ValueError):
            a.summary(data)

    def test_bad_indices_rejected(self):
        with self.assertRaises(ValueError):
            a.changed({'text':'abc'},[{'revised':[1,3]}],dict(checks=[dict(ok=False,positions=[[0,5]])]))

    def test_expansion_is_explicit_and_requires_date(self):
        text = ('Compared with December 2025, unemployment increased by 1 thousand '
                'both in the EU and in the euro area.')
        meta = dict(raw='x', url='https://example.org/edition', key='edition')
        with patch.object(cc,'editions',return_value={DAY:(JAN,meta)}), \
             patch.object(cc,'snapshot',return_value=b''), \
             patch.object(cc,'edition_table',return_value=mock_release()):
            self.assertEqual(cc.check(text,DAY)['verdict'],U)
            self.assertEqual(cc.check(text,expanded=True)['reason'],'unavailable_edition')
            answer = cc.check(text,DAY,expanded=True)
            self.assertEqual(answer['verdict'],T)
            self.assertTrue(answer['expanded'])
            self.assertEqual(len(answer['checks']),2)
            for entry in answer['checks']:
                self.assertEqual(entry['expected'],entry['actual'])
                self.assertTrue(all(p['quote']==text[p['start_idx']:p['end_idx']] for p in entry['positions']))
            self.assertEqual(cc.check(text,'2022-01-01',expanded=True)['reason'],'unavailable_edition')
