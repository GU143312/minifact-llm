"""Synthetic anti-leakage and temporal controls. All upstream documents and region names mocked."""
from fractions import Fraction
import importlib.util
import unittest
from unittest.mock import patch

from direct_study.common import T,F,U
from evidence_study.arithmetic import Observation
from evidence_study.annual import packet, unpack
from evidence_study.series_data import safe_fields, project, select, wanted
from evidence_study.series_solver import solve, annual_average

HAS_NP = bool(importlib.util.find_spec('numpy'))


class Projection(unittest.TestCase):
    def test_only_name_without_gold_intervals(self):
        v = dict(Claim='In 2014, 15% of residents in Lowdale used transit.',Date='May 03, 2018',
                 TimeSeries={'transit':[{'from':1900,'to':2000,'where':'Elsewhere'}]},
                 Verdict='first',Publisher='junk',Justifications='no')
        a = safe_fields(v)
        b = safe_fields(dict(v,TimeSeries={'transit':None},Verdict='second',Justifications='opposite'))
        self.assertEqual(a,b)
        self.assertEqual(a,dict(text=v['Claim'],series=['transit'],date='2018-05-03'))
        with self.assertRaises(ValueError):
            project('demo',dict(a,truth=T))

    def test_no_implicit_future_and_explicit_endpoints(self):
        records = {i:str(i) for i in range(1998,2028)}
        self.assertEqual(select(records,2014,[],9),[2011,2012,2013])
        self.assertEqual(select(records,2014,[2000,2005,2014],3),[2000,2005,2014])
        self.assertNotIn(2015,select(records,2014,[2015],10))
        self.assertEqual(wanted('Last year and in 2001',2020),[2001,2019])

    def test_country_is_not_taken_from_series_annotations(self):
        metadata = dict(title='Employment rate',unit='%',description='Annual survey.')
        with patch('evidence_study.series_data.locations',return_value=['AAA']), \
                patch('evidence_study.series_data.dictionary',return_value={'s':metadata}), \
                patch('evidence_study.series_data.names',return_value=({'AAA':['A']},{},None)), \
                patch('evidence_study.series_data.columns',return_value={'BBB':{2008:'90'}}):
            data,w = project('x',dict(text='In 2008 in A, 90% had jobs.',series=['s'],date='2010-01-01'))
            self.assertEqual(w['n_points'],0)
            self.assertTrue(w['absent_year'])
            self.assertEqual(unpack(data),[])
            self.assertIsNone(solve(data)['verdict'])

    def test_rate_converts_by_length_of_selected_year(self):
        a = [Observation('A','Fatalities',2000,'366','deaths'),Observation('A','Fatalities',2001,'366','deaths')]
        result = annual_average(a,'day','deaths')
        self.assertEqual([x.value for x in result],[1,Fraction(366,365)])
        self.assertIsNone(annual_average(a,'day','persons'))


@patch('evidence_study.series_solver.locations',return_value=['AAA'])
class AnnualTransfer(unittest.TestCase):
    def record(self,text,asof=2021,years=((2016,20),(2019,25))):
        obs = [Observation('Lowdale','Employment rate',i,str(v),'%') for i,v in years]
        return solve(packet('id','In Lowdale, '+text,str(asof)+'-08-30',obs))

    def test_query_types(self,region):
        self.assertEqual(self.record('employment rose by 5 percentage points from 2016 to 2019.')['verdict'],T)
        self.assertEqual(self.record('employment rose by 5 percent from 2016 to 2019.')['verdict'],F)
        self.assertEqual(self.record('employment rose by 25 percent from 2016 to 2019.')['verdict'],T)
        self.assertEqual(self.record('employment was 20% in 2019.')['verdict'],F)
        self.assertEqual(self.record('employment was 20% in 2016.')['verdict'],T)

    def test_implicit_year_robustness(self,region):
        s = 'the employment rate is over 21%.'
        self.assertEqual(self.record(s)['source'],'recent_proxy')
        self.assertEqual(self.record(s,years=((2018,18),(2019,24)))['reason'],'sensitive_to_year')
        self.assertIsNone(self.record(s,asof=2024)['verdict'])
        self.assertEqual(self.record('employment rose by 25% from 2015 to 2019.')['reason'],'missing_reference')
        self.assertEqual(self.record('employment was 25% in 2018.')['verdict'],U)

    def test_decline_unresolved_scope_and_compounds(self,region):
        for s in ['unemployment was 25% in 2019.','employment was the highest ever, at 25% in 2019.',
                  'employment was 25% in 2019, and 20% in 2016.',
                  'employment was 25% in 2019 because taxes fell.',
                  'the forecast for employment in 2020 was 25%.',
                  'employment among women was 25% in 2019.','employment did not rise by 25%.']:
            with self.subTest(s):
                self.assertIsNone(self.record(s)['verdict'])

    def test_multiple_locations_inhibit_automatic_path(self,region):
        region.return_value = ['AAA','BBB']
        self.assertEqual(self.record('the employment rate was 25% in 2019.')['reason'],'several_geographies')

    def test_implicit_rounding_vs_strict_boundary(self,region):
        self.assertEqual(self.record('employment was 25% in 2019.',years=((2019,'24.8'),))['verdict'],T)
        self.assertEqual(self.record('employment exceeded 25% in 2019.',years=((2019,25),))['verdict'],F)
        self.assertEqual(self.record('employment was at least 25% in 2019.',years=((2019,'24.99'),))['verdict'],F)

    @unittest.skipUnless(HAS_NP,'Requires NumPy')
    def test_transitive_components(self,region):
        from evidence_study.series_score import components
        idx = components([{'groups':x} for x in [['a'],['b','c'],['d'],['a','b']]])
        self.assertEqual(idx[0],idx[1])
        self.assertEqual(idx[0],idx[3])
        self.assertNotEqual(idx[0],idx[2])


if __name__=='__main__':
    unittest.main()
