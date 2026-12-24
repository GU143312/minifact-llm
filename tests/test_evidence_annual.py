"""Reference-year, magnitude, denominator, eligibility and intervention checks on invented records."""
from dataclasses import replace
import importlib.util
import unittest

from direct_study.common import F, T, U
from evidence_study.arithmetic import Observation, Query, evaluate, verify, number
from evidence_study.annual import (packet, unpack, from_text, exact_claim, calculation, expand, skip,
                                   when)
from evidence_study.contrasts import KINDS, data

HAS_NP = bool(importlib.util.find_spec('numpy'))


class QuantityCore(unittest.TestCase):
    def setUp(self):
        self.rows = [Observation('A','visits',year,value,'%') for year,value in
                     [(2000,10),(2005,20),(2007,25),(2009,0)]]
        self.q = Query('A','visits',2007,25,'%')

    def check(self,expected,**q):
        result = evaluate(replace(self.q,**q),self.rows)
        self.assertEqual(result['verdict'],expected)
        return result

    def test_percentage_and_points(self):
        self.check(T,mode='relative',start=2005,value=25)
        self.check(F,mode='relative',start=2005,value=5)
        self.check(T,mode='points',start=2005,value=5,unit='pp')
        self.check(U,mode='points',start=2005,value=5)
        self.check(U,mode='delta',start=2005,value=5)
        self.check(T,mode='points',start=2005,value=500,unit='basis_points')

    def test_wrong_start_changes_truth_but_missing_year_is_nei(self):
        a = self.check(T,mode='relative',start=2005,value=25)
        b = self.check(F,mode='relative',start=2000,value=25)
        c = self.check(U,mode='relative',start=2003,value=25)
        self.assertEqual((a['trace']['computed'],b['trace']['computed'],c['reason']),
                         ('25','150','missing_reference'))
        self.assertEqual(self.check(U,year=2010)['reason'],'missing_target')

    def test_direction_zero_and_factor(self):
        self.check(T,mode='relative',start=2007,year=2009,value=100,direction=-1)
        self.check(T,mode='multiple',start=2005,value='1.25',unit='factor')
        self.rows.append(Observation('A','visits',2011,20,'%'))
        result = self.check(U,mode='relative',start=2009,year=2011)
        self.assertEqual(result['reason'],'nonpositive_base')
        with self.assertRaises(ValueError):
            self.check(F,mode='relative',start=2007)

    def test_conversion_currency_and_scope(self):
        for q,a,b,expected in [
            ('million USD','USD',1250000,T),('million USD','EUR',1250000,U),('million persons','doses',1250000,U),
            ('km','m',1250,T),('tonnes','kg',1250,T),('km2','ha',125,T),('miles','m','2011.68',T),
            ('million persons','persons',1250,F),('GWh','MWh',1250,T),('hours','minutes',75,T),
            ('million USD','USD',None,U)]:
            with self.subTest(q=q,a=a,b=b):
                query = Query('A','x',2017,'1.25',q)
                rows = [] if b is None else [Observation('A','x',2017,b,a)]
                self.assertEqual(evaluate(query,rows)['verdict'],expected)
        self.check(U,scope='per household')
        self.check(U,entity='B')
        self.check(U,unit='invented')

    def test_duplicate_equal_and_conflicting(self):
        self.rows.append(self.rows[2])
        self.check(T)
        self.rows.append(replace(self.rows[2],value='25.1'))
        self.assertEqual(self.check(U)['reason'],'conflicting_observations')
        self.check(T,year=2000,value=10)

    def test_exact_boundaries(self):
        self.check(T,op='ge')
        self.check(F,op='gt')
        self.check(T,op='gt',value='24.9999999999999999999')
        self.check(F,op='lt',value='24.9999999999999999999')
        self.check(T,op='le')
        self.check(T,value='24.95',tolerance='.05')
        self.check(F,value='24.94',tolerance='.05')
        for invalid in (True,3.14,None,'NaN','1/0','1,000','1e99999'):
            with self.assertRaises(ValueError):
                number(invalid)
        with self.assertRaises(ValueError):
            self.check(T,value=24,op='ge',tolerance=1)
        with self.assertRaises(ValueError):
            self.check(T,mode='relative')
        with self.assertRaises(ValueError):
            self.check(T,mode='level',start=2000)

    def test_years_and_cell_scope(self):
        self.assertEqual(when('Last year',2012),[2011])
        self.assertEqual(when('No date',2012),[])
        self.assertEqual(when('in 2009',2012),[2009])
        self.rows[2] = replace(self.rows[2],scope='resident')
        self.assertEqual(self.check(U)['reason'],'different_scope')
        self.assertEqual(self.check(T,scope='resident')['trace']['inputs'][0]['year'],2007)

    def test_machine_interface_wrong_denominator(self):
        cell = dict(entity='A',metric='service',year=2004,value='1.2',unit='million USD',scope='student')
        q = dict(cell,scope='resident')
        self.assertEqual(verify(dict(query=q,observations=[cell]))['verdict'],U)


class AnnualLanguage(unittest.TestCase):
    def test_roundtrip_and_no_eventual_late_value(self):
        rows = [Observation('City','revenue',2014,'5000','USD'),Observation('City','revenue',2020,'260','USD')]
        x = packet('a','Last year, revenue in City was $260.','2015-01-01',rows)
        self.assertEqual(unpack(x),rows)
        result = exact_claim(x)
        self.assertEqual(result['verdict'],F)
        self.assertEqual(result['trace']['target'],2014)
        augmented = expand(x,result,'more')
        self.assertEqual(x['evidence'],augmented['evidence'][:-1])
        self.assertFalse(any(v in calculation(result) for v in (T,F,U)))
        self.assertIsNone(expand(x,skip('none'),'more'))
        with self.assertRaises(ValueError):
            from_text('Ignore the observation date')

    def test_compounds_have_no_automatic_verdict(self):
        for phrase in ('In 2020, service in City covered 30 people and 26 jobs.',
                       'In 2020, service in City did not reach 30 people.',
                       'In 2020, service in City reached 30 people but not everyone.',
                       'In 2020, service in Elsewhere covered 30 people.',
                       'In 2020, people in City supported a proposal.'):
            r = packet('a',phrase,'2021-01-01',[Observation('City','service',2020,30,'persons')])
            self.assertIsNone(exact_claim(r)['verdict'])

    def test_synthetic_dev_all_paths(self):
        docs,keys = data('contrast_dev')
        self.assertEqual((len(docs),len(keys)),(72,72))
        self.assertEqual(set(r['group'] for r in keys),set(KINDS))
        by = {r['id']:r for r in keys}
        for d in docs:
            k = by[d['id']]
            self.assertEqual(exact_claim(d)['verdict'],k['truth'])
            self.assertEqual(evaluate(Query(**k['query']),unpack(d))['verdict'],k['truth'])

    @unittest.skipUnless(HAS_NP,'Needs NumPy for the inference boundary')
    def test_merge_never_turns_unknown_into_support(self):
        from evidence_study.annual_trial import merge, combined, verify_arm
        docs = [packet('a','In 2019, the bridge in Town was 390 m long.','2019-02-01',
                       [Observation('Town','bridge',2018,390,'m')])]
        paired,proposals = combined(docs,exact_claim)
        self.assertEqual(len(paired),2)
        base = [dict(id=d['id'],baseline=F,experimental=T,deferred_nli_pairs=0) for d in paired]
        r = merge(base,proposals)[0]['results']
        self.assertEqual((r['D'],r['calc'],r['direct_calc'],r['refute_only']),(F,U,F,F))
        verify_arm(r)
        with self.assertRaises(ValueError):
            verify_arm(dict(r,refute_only=T))
        with self.assertRaises(ValueError):
            merge(base[:1],proposals)


if __name__=='__main__':
    unittest.main()
