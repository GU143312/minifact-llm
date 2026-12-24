"""Counterfactual design checks. Do not load the fixed benchmark or the accelerator."""
import importlib.util
from fractions import Fraction
import unittest

from evidence_study.annual import packet
from evidence_study.arithmetic import Observation
from evidence_study.aids import change, convert, endpoints, expand_all, fmt, make_panels, Series, MASKS

HAS_NP = bool(importlib.util.find_spec('numpy'))


class Panels(unittest.TestCase):
    def test_both_differences_are_explicit(self):
        s = Series('E1','A','coverage','%',{2016:20,2019:25})
        text = change(s,(2016,2019))
        self.assertIn('5 percentage points',text)
        self.assertIn('Relative change 25%',text)
        self.assertIn('final/start 1.25',text)
        self.assertEqual(fmt(Fraction(-1,4)),'-0.25')
        s.data[2016] = 0
        self.assertIn('Nonpositive',change(s,(2016,2019)))

    def test_explicit_missing_never_substituted(self):
        self.assertIsNone(endpoints([2013,2014,2015],[2012,2015]))
        self.assertIsNone(endpoints([2013,2015],[]))
        self.assertEqual(endpoints([2012,2013,2014],[2012]),(2012,2014))

    def test_calendar_unit_and_magnitude(self):
        self.assertIn('1 per day',convert(366,'deaths',2020,'per day'))
        self.assertNotIn('1 per day',convert(366,'deaths',2019,'per day'))
        self.assertIn('1 per 400',convert('2.5','per 1,000 people',2020,'ratio'))
        self.assertIn('1.2 million',convert(1200000,'USD',2001,'million'))
        self.assertIn('2000 kg',convert(2,'tonnes',2001,'mass'))

    def test_zero_intervention_reuses_original(self):
        doc = packet('n','In 2016, did it increase?','2020-10-09',[])
        rows,index = expand_all([doc])
        self.assertEqual(rows,[])
        self.assertEqual(index,{'n':dict.fromkeys(MASKS,'n')})

    def test_only_supplement_changes(self):
        obs = [Observation('Lake','growth',t,qty,'%') for t,qty in [(2010,10),(2019,15),(2020,20)]]
        before = packet('v','It rose from 2016 to 2020.','2021-11-09',obs)
        notes = make_panels(before)
        self.assertIn('2016: absent',notes['Y'])
        self.assertNotIn('2016 to 2020',notes['N'])
        other,look = expand_all([before])
        self.assertEqual(len(other),7)
        by = {r['id']:r for r in other}
        for key in MASKS[1:]:
            x = by[look['v'][key]]
            self.assertEqual(x['text'],before['text'])
            self.assertEqual(x['context'],before['context'])
            self.assertEqual(x['evidence'][:1],before['evidence'])
            self.assertEqual([e['answer'] for e in x['evidence'][1:]],[notes[i] for i in key])

    @unittest.skipUnless(HAS_NP,'NumPy required for paired effects')
    def test_averaging_over_other_factors(self):
        from evidence_study.factorial_score import differences
        import numpy as np
        x = np.array([[[int('U' in k)*int('N' in k)] for k in MASKS]])
        benefit,full = differences(x,'U')
        self.assertEqual((benefit.item()/4,full.item()),(.5,1))
        benefit,full = differences(x,'Y')
        self.assertEqual((benefit.item(),full.item()),(0,0))


if __name__=='__main__':
    unittest.main()
