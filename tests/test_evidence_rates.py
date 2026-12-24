"""Independent checks on the denominator change and descriptive sensitivity analysis."""
from fractions import Fraction
from itertools import product
from unittest import TestCase

from evidence_study.rates import balanced, change_count, compute, sensitivity


class DenominatorTests(TestCase):
    def test_all_assignments_not_just_favorable_swaps(self):
        for n in range(2,9):
            for i in range(1,n):
                s = n-i
                for x,y in product(range(i+1),range(s+1)):
                    moving = [1]*x+[0]*(i-x)+[1]*y+[0]*(s-y)
                    flips = []
                    for mask in product((0,1),repeat=n):
                        if sum(mask) in (0,n):
                            continue
                        errors = sum(b*v for b,v in zip(mask,moving))
                        if errors*n <= sum(moving)*sum(mask):
                            flips.append(sum(v != (k<i) for k,v in enumerate(mask)))
                    self.assertEqual(change_count(i,x,s,y),min(flips))
        self.assertIsNone(change_count(0,0,1,1))
        self.assertIsNone(change_count(1,0,0,0))

    def test_ambiguous_extrema(self):
        # 2/3 under I vs 1/2 under aligned. All 16 placements must be in the envelope.
        base = [('s','N',key,e) for key,errors in [('I',[1,1,0]),('aligned',[0,1]),('A',[1,0,0,0])]
                for e in errors]
        gaps = []
        for a in product((0,1), repeat=4):
            gaps.append(Fraction(2+a[0],3+sum(a))-Fraction(2-a[0],6-sum(a)))
        self.assertEqual(sensitivity(base)['possible_gap_with_ambiguity'],[float(min(gaps)),float(max(gaps))])

    def test_overlap_and_weighting(self):
        # The two sites have equal weight after pooling points. At site a the
        # unpaired focus Y no longer contributes when also conditioning on focus.
        cases = [('a','N','aligned',1),('a','N','I',1),('a','Y','I',0),
                 ('b','Y','aligned',0),('b','Y','I',1),('c','Y','I',1),
                 ('b','Y','A',1)]
        site = balanced(cases,'site')
        self.assertEqual((site['sites'],site['weight'],site['insufficient_n'],site['aligned_n']), (2,2,3,2))
        self.assertEqual(site['gap'],0.25)
        self.assertEqual(site['leave_site_out'],[-0.5,1.0])
        both = balanced(cases,'site_focus')
        self.assertEqual(both['gap'],0.5)
        self.assertEqual(both['leave_site_out'],[0,1])
        self.assertIsNone(balanced(cases[:2],'site')['leave_site_out'])
        self.assertIsNone(balanced(cases[:1],'site'))
        self.assertEqual(balanced(list(reversed(cases)),'site'),site)

    def test_full_frame(self):
        result = compute()
        for group in ('true','false'):
            for m in 'DC':
                a = result[group][m]
                self.assertEqual(sum(d['n'] for d in a['counts'].values()),200)
                self.assertEqual(sum(d['invalid'] for d in a['counts'].values()),0)
                for x in a['counts'].values():
                    self.assertEqual(x['n'],x['T']+x['F']+x['U'])
                self.assertLessEqual(a['wrong']['site_focus']['weight'],a['wrong']['site']['weight'])
        self.assertEqual([result['true'][m]['wrong']['sensitivity']['minimum_reassignments']
                          for m in 'DC'],[5,13])
        self.assertEqual([result['false'][m]['wrong']['sensitivity']['minimum_reassignments']
                          for m in 'DC'],[0,2])
