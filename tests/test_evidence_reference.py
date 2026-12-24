"""No source data needed. Separate comparison, binding, time and coverage tests."""
from dataclasses import replace
import unittest

from direct_study.common import T,F,U
from evidence_study.annual import packet
from evidence_study.arithmetic import Observation,Query
from evidence_study.binding import solve
from evidence_study.bound_score import report
from evidence_study.period import every
from evidence_study.reference import Comparison,compare


def record(e='Northland',y=2018,v=5,u='%',scope=''):
    return Observation(e,'attendance',y,v,u,scope)


A = record()
B = record('Southland',v=10)
Q = Comparison('Northland','Southland','attendance',2018,'1/2','factor','multiple')


def check(s,rows=(A,B),rounded=False):
    return solve(packet('trial',s,'2021-03-01',rows),rounded=rounded)


class ComparisonTests(unittest.TestCase):
    def test_same_period(self):
        for changes in ({},{'mode':'share','unit':'%','value':50},
                        {'mode':'relative','unit':'%','value':50,'direction':-1},
                        {'mode':'points','unit':'pp','value':5,'direction':-1},
                        {'mode':'points','unit':'basis_points','value':500,'direction':-1}):
            self.assertEqual(compare(replace(Q,**changes),[A,B])['verdict'],T)
        self.assertEqual(compare(replace(Q,mode='points',value=5,unit='%'),[A,B])['verdict'],U)
        self.assertEqual(compare(replace(Q,mode='share',value=5,unit='%'),[A,B])['verdict'],F)
        self.assertEqual(compare(replace(Q,mode='relative',value=50,unit='%'),[A,B])['verdict'],F)

    def test_none_and_conflict(self):
        for vals,code in (([A],'missing_reference_series'),([B],'missing_target_series'),
                          ([A,replace(B,year=2019)],'missing_reference_year'),
                          ([A,replace(B,scope='students')],'different_scope'),
                          ([A,replace(B,value=0)],'nonpositive_base'),
                          ([A,B,replace(B,value=6)],'conflicting_observations')):
            out=compare(Q,vals)
            self.assertEqual((out['verdict'],out['reason']),(U,code))
        self.assertEqual(compare(Q,[A,A,B])['verdict'],T)
        with self.assertRaises(ValueError):
            compare(replace(Q,reference='northland'),[A])
        with self.assertRaises(ValueError):
            compare(replace(Q,op='lt',tolerance=1),[A,B])

    def test_units(self):
        for a,b in [('doses','persons'),('USD','EUR'),('C','C'),('rank','rank'),('W','Wh')]:
            self.assertEqual(compare(Q,[replace(A,unit=a),replace(B,unit=b)])['verdict'],U)
        self.assertEqual(compare(Q,[replace(A,unit='km'),replace(B,unit='m',value=10000)])['verdict'],T)
        q = replace(Q,value=4999,mode='delta',unit='m',direction=-1,op='gt')
        self.assertEqual(compare(q,[replace(A,unit='km'),replace(B,unit='m',value=10000)])['verdict'],T)
        self.assertEqual(compare(replace(q,value=5000),[replace(A,unit='km'),replace(B,unit='m',value=10000)])['verdict'],F)

    def test_each_year(self):
        q=replace(Q,year=2020)
        both=[A,B,replace(A,year=2020),replace(B,year=2020)]
        self.assertEqual(every(q,2018,both)['verdict'],U)
        missing=every(q,2018,both)['trace']['restricted_by']
        self.assertEqual(missing,[2019])
        self.assertEqual(every(q,2018,both+[replace(A,year=2019),replace(B,year=2019)])['verdict'],T)
        both[1]=replace(B,value=9)
        self.assertEqual(every(q,2018,both)['verdict'],F)
        with self.assertRaises(ValueError):
            every(q,2020,both)
        with self.assertRaises(ValueError):
            every(Query(A.entity,A.metric,2020,2,'%',mode='relative',start=2018),2018,both)


class LanguageTests(unittest.TestCase):
    def test_reference_variants(self):
        for condition in ('half of','about half','0.5 times','50% of','50% lower than',
                          '5 percentage points lower than','500 basis points lower than','lower than'):
            self.assertEqual(check("In 2018, Northland's attendance was "+condition+" Southland's.")['verdict'],T)
        for condition,y in (('at least half that of',T),('more than half of',F),('50% less than',T),
                            ('50% more than',F),('under half',F),('no more than 50% of',T)):
            self.assertEqual(check("In 2018, Northland's attendance was "+condition+" Southland's.")['verdict'],y)
        self.assertEqual(check("In 2018, Northland's attendance was 50%.")['verdict'],F)
        self.assertEqual(check("In 2018, Southland's attendance was double Northland's.")['verdict'],T)

    def test_do_not_borrow_a_year(self):
        for s in ('In 2017, Northland attendance was 5%.',"Last year, Northland's attendance was 5%."):
            self.assertEqual(check(s)['verdict'],U)
        for s in ("Northland's attendance is currently 5%.","Northland's attendance was 5%.",
                  "Northland's attendance was 5% five years ago.","Northland's attendance will be 5% in 2030.",
                  "In 2018, Northland's attendance was 5% for the past five years."):
            self.assertIsNone(check(s)['verdict'])
        self.assertEqual(check("Last year, Northland's attendance was 5%.",[replace(A,year=2020)])['verdict'],T)

    def test_resist_mistaken_reference_and_extra_clauses(self):
        for s in ("Northland's attendance was half the regional average in 2018.",
                  "Northland's attendance was half of Southland's in 2018.",
                  "Northland's attendance rose by 5% since 2018.",
                  "In 2018, Northland's attendance was 5%, a national record.",
                  "In 2018, Northland's attendance was 5% among farmers.",
                  "In 2018, Northland's attendance was 5% of Southland's.",
                  "In 2018, Northland's attendance was 5% and falling.",
                  "In 2018, Northland's attendance wasn't 5%."):
            self.assertIsNone(check(s,[A])['verdict'],s)
        self.assertEqual(check("The UK unemployment rate is about half the Eurozone average.",
                         [Observation('UK','unemployment rate',2016,5,'%')])['reason'],'unbound_reference')
        self.assertIsNone(check("In the last five years, life expectancy in Northland is going down.",
                          [Observation('Northland','life expectancy',2020,80,'years')])['verdict'])

    def test_comparative_year_binding(self):
        rows=[replace(A,value=4),replace(A,value=5,year=2020)]
        for action,y in [('grew by 25%',T),('grew by 1 percentage point',T),('grew by 25 percentage points',F),
                         ('grew to 5%',T),('grew by 5%',F),('fell by 1 percentage point',F),
                         ('doubled',F),('more than quadrupled',F)]:
            self.assertEqual(check("Northland's attendance "+action+" from 2018 to 2020.",rows)['verdict'],y,action)
        for x,y in [('4%',T),('3%',F)]:
            self.assertEqual(check("Northland's attendance rose from "+x+" in 2018 to 5% in 2020.",rows)['verdict'],y)
        self.assertEqual(check("Northland's attendance grew by 25% from 2017 to 2020.",rows)['verdict'],U)
        self.assertIsNone(check("Northland's attendance grew by 25% from 2020 to 2018.",rows)['verdict'])
        self.assertIsNone(check("Northland's attendance fell from 4% in 2018 to 5% in 2020.",rows)['verdict'])

    def test_annual_scope(self):
        s="Between 2018 and 2020, Northland's attendance remained below 6%."
        rows=[A,replace(A,year=2020)]
        self.assertEqual(check(s,rows)['verdict'],U)
        self.assertEqual(check(s,rows+[replace(A,year=2019)])['verdict'],T)
        self.assertEqual(check(s,rows+[replace(A,year=2019,value=6)])['verdict'],F)
        self.assertIsNone(check(s.replace('remained','was'),rows)['verdict'])

    def test_accuracy_contract(self):
        rows=[replace(A,value='5.1')]
        self.assertEqual(check("Northland attendance was 5% in 2018.",rows)['verdict'],F)
        self.assertEqual(check("Northland attendance was 5% in 2018.",rows,True)['verdict'],T)
        self.assertEqual(check("Northland attendance was exactly 5% in 2018.",rows,True)['verdict'],F)
        self.assertEqual(check("Northland attendance was below 5% in 2018.",rows,True)['verdict'],F)

    def test_score_non_intervention(self):
        base=dict(points=0,skips=0,legacy_reason='skip',explicit_reason='skip',C=F)
        s=report([dict(base,truth=y,D=d,legacy=F,explicit=x) for y,d,x in
                  [(T,T,None),(U,U,None),(F,U,F),(T,F,U)]])
        self.assertEqual(s['rules']['explicit']['binary'],1)
        self.assertEqual(s['counts']['explicit']['correct'],3)
        self.assertEqual(s['counts']['legacy']['correct'],1)
        self.assertEqual(s['change']['explicit']['removed_missed'],1)


if __name__=='__main__':
    unittest.main()
