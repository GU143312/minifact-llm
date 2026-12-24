import re
import unittest
from collections import Counter
from datetime import datetime
from fractions import Fraction
from grounded_validation.fresh_cases import fixtures,boundaries,GROUPS
from model_format_cases import fixtures as exposed
from semantic_robustness_cases import fixtures as older


class FreshCorpusTests(unittest.TestCase):
    def test_new_statements_balanced_groups_and_separate_boundary_census(self):
        rows,refs=fixtures();old={r['text'] for r in exposed()[0]+older()[0]}
        self.assertFalse({r['text'] for r in rows}&old)
        self.assertEqual(len(rows),45)
        self.assertEqual(Counter(r['relation'] for r in refs if r['kind']=='primary'),dict.fromkeys(['supports','contradicts','unresolved'],12))
        self.assertEqual(Counter(r['group'] for r in refs if r['kind']=='primary'),dict.fromkeys([r[0] for r in GROUPS],3))
        self.assertEqual(len(boundaries()[0]),9)

    def test_independent_arithmetic_and_time_checks(self):
        groups={r[0]:r[3] for r in GROUPS}
        for v in (0,1):
            millilitres=int(re.search(r'exactly (\d+) millilitres',groups['volume_conversion'][v])[1])
            self.assertEqual(Fraction(6*millilitres,1000)==Fraction(24,10),v==0)
            count=int(re.search(r'exactly (\d+) passes',groups['strict_less'][v])[1])
            self.assertEqual(count<90,v==0)
            before,after=map(int,re.findall(r'exactly (\d+)',groups['percentage_increase'][v]))
            self.assertEqual(Fraction(after-before,before)==Fraction(1,5),v==0)
            pairs=[(Fraction(x),Fraction(y)) for x,y in re.findall(r'(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)',groups['inclusive_condition'][v])]
            self.assertEqual(all(vibration<=3 for speed,vibration in pairs if speed>=40),v==0)
            opening=re.search(r'doors opened at (\d\d:\d\d)',groups['clock_order'][v])[1]
            check=re.search(r'check finished at (\d\d:\d\d)',groups['clock_order'][v])[1]
            self.assertEqual(datetime.strptime(opening,'%H:%M')>datetime.strptime(check,'%H:%M'),v==0)
            start=re.search(r'(?:was|began on) (\d+ September \d{4})',groups['start_date'][v])[1]
            self.assertEqual(datetime.strptime(start,'%d %B %Y')==datetime(2040,9,12),v==0)

    def test_unknowns_do_not_receive_conversion_or_missing_baseline(self):
        groups={r[0]:r[3] for r in GROUPS}
        self.assertIn('credits',groups['volume_conversion'][2]);self.assertNotIn('millilitres',groups['volume_conversion'][2])
        self.assertIn('earlier stock count is unavailable',groups['percentage_increase'][2])
        self.assertIn('40/unknown',groups['inclusive_condition'][2])
        self.assertIn('July 2041',groups['strict_less'][2])


if __name__=='__main__':unittest.main()
