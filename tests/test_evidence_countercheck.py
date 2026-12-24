"""Boundary examples for the optional one-direction numerical check. No model access."""
from collections import Counter
import unittest
from direct_study.common import F,T,U
from evidence_study.countercheck import inspect,conflict,cut
from evidence_study.revision_score import answer,pairs,validated,sign_test
from evidence_study.revision_data import kind_of


EXAMPLES = [
    ("In 2020, Elmwood recorded fewer than 40 cases.",
     "In 2020, Elmwood confirmed 40 cases.", True),
    ("In 2020, Elmwood recorded fewer than 40 cases.",
     "In 2021, Elmwood confirmed 40 cases.", False),
    ("Elmwood had more than 2 million residents.",
     "Elmwood has 1,500,000 residents.", True),
    ("Mapleton recorded at least 33 new jobs.",
     "Mapleton reported 33 new jobs.", False),
    ("Mapleton recorded more than 33 new jobs.",
     "Mapleton reported 33 new jobs.", True),
    ("Northdale had less than 23,500 meters of rail.",
     "Northdale had 23.5 km of rail.", True),
    ("The Westgate route is 1,100 meters long.",
     "The Westgate route is 1.1 km long.", False),
    ("Northdale counted 20 doses.",
     "Northdale counted 99 people.", False),
    ("Waterford used 500 tests.",
     "Waterford procured 10 test kits.", False),
    ("Oakview generated 20 MW.",
     "Oakview generated 42 MWh.", False),
    ("Oakview issued 10 ballots.",
     "Oakview counted 35 votes.", False),
    ("Millbridge road tolls reached $20 per person.",
     "Millbridge road tolls reached $50 per household.", False),
    ("Oakview used more than 40 doses.",
     "Oakview used 40 doses.", True),
    ("Oakview administered more than 40 doses.",
     "Oakview ordered 35 doses.", False),
    ("Oakview had more than 10 jobs.",
     "Redport had 8 jobs.", False),
    ("In 2020, Oakview has 8% of the population.",
     "In 2020, Oakview has 11% of the population.", True),
    ("In 2020, Oakview's share was 8%.",
     "In 2020, Oakview's share rose by 11 percentage points.", False),
    ("In 2020, Oakview's share was 8%.",
     "In 2020, Oakview's share was 11%.", True),
    ("Oakview Bridge was built before 1995.",
     "The Oakview Bridge was built in 1995.", True),
    ("Oakview Bridge was built after 1995.",
     "The Oakview Bridge was built in December 1995.", True),
    ("Oakview Bridge was built in 1995.",
     "A storm caused damage to Oakview Bridge in 1997.", False),
    ("Oakview Bridge was built in 1995.",
     "Oakview Bridge was built in 1989 and extended in 1995.", False),
    ("Oakview Bridge was built in 1995.",
     "Newspaper in 2021 reported when Oakview Bridge was built.", False),
    ("Oakview Bridge's length was 100 km in 1995.",
     "Oakview Bridge was built in 1999 and is 35 km long.", False),
    ("Mira Jones was born before January 3, 1987.",
     "Mira Jones was born in 1987.", False),
    ("Mira Jones was born before January 3, 1987.",
     "Mira Jones was born on 3 January 1987.", True),
    ("Mira Jones was born in 1987.",
     "Mira Jones died in 1988.", False),
    ("Larchwood had over 27 cases.",
     "Larchwood had at least 26 cases.", False),
    ("Leonard earned more than 12% of revenue.",
     "Leonard earned 10% of sales.", False),
    ("Hawthorn had fewer than 10 reviews.",
     "Hawthorn had no fewer than 10 reviews.", True),
    ("Hawthorn has over 10 million views.",
     "Hawthorn had over 9 million views.", False),
    ("Hawthorn has over 10 million views.",
     "Hawthorn had fewer than 9 million views.", True),
    ("Seabrook employed 22 women.",
     "Seabrook employed 33 men.", False),
    ("Seabrook counted 22 students.",
     "Seabrook counted 50 adults.", False),
    ("In 2022, Alderwood bought exactly 10 tonnes.",
     "In 2022, Alderwood bought 9,999 kilograms.", True),
    ("In 2022, Alderwood bought exactly 10 tonnes.",
     "In 2022, Alderwood sold 9,999 kilograms.", False),
    ("In 2022, Alderwood had 10 jobs.",
     "In 2022, Alderwood had 10 jobs and also 12 jobs.", False),
    ("Alderwood had 10 jobs.",
     "Alderwood had 15 jobs in 2017, down from 20 jobs in 2016.", False),
    ("Hawthorn has over 150 miles of rail tracks.",
     "Hawthorn has 190 km of rail tracks.", True),
    ("Oakview used at least 25 kits.",
     "Oakview only had 20 kits.", False),
    ("Elmwood had more than 2 million residents in 2001.",
     "In 2001, Elmwood had 1,980,000 residents.", True),
    ("Alderwood did not count over 25 jobs.",
     "Alderwood had just 23 jobs.", False),
    ("Oakview has more than 5-year-old toddlers.",
     "Oakview has 3 years as a city.", False),
    ("Northdale recorded 34 new cases.",
     "Northdale reported 100 total cases.", False),
    ("Oakview pollution fell by over 10% from 2015 to 2016.",
     "Oakview pollution was 20% in 2016.", False),
    ("Oakview annual coverage was 98% in 2019.",
     "Oakview annual coverage measured 91% in 2018.", False),
    ("Oakview made $200 in 2019.",
     "Oakview made €200 in 2019.", False),
    ("Elmwood admitted more than 20 students.",
     "Elmwood admitted 25 applicants.", False),
    ("In 2015, Oakview reported 25 jobs.",
     "In June 2015, Oakview reported 40 jobs.", False),
    ("The factory in Northdale was built before 1980.",
     "The factory in Northdale was built before 1975.", False),
    ("The factory in Northdale was built after 1990.",
     "The bridge in Northdale was built in 1982.", False),
    ("The River Hut in Northdale opened before 1995.",
     "The River Hut in Northdale was opened in 1982.", False),
    ("Mira Jones was born in 1987.",
     "Mira Jones was born in 1988.", True),
    ("Cedar had 23,000 residents.",
     "Cedar had 22,999 residents.", True),
    ("Cedar had about 23,000 residents.",
     "Cedar had 22,999 residents.", False),
    ("Larchwood had exactly 32 jobs.",
     "Larchwood had 32 permanent jobs and 14 temporary jobs.", False),
    ("Hawthorn Site had 50,000 visitors before 2018.",
     "Hawthorn Site had 80,000 visitors in 2018.", False),
    ("Northdale had fewer than 20 new cases in May 2014.",
     "Northdale had 55 new cases in June 2014.", False),
    ("In April 2007, Elmwood issued 5 permits.",
     "In 2007, Elmwood issued 40 permits.", False),
    ("Alto's share was 40%.",
     "Alto's share was 40 percentage points.", False),
    ("Northdale issued 22 construction permits.",
     "Northdale issued 33 construction applications.", False),
    ("Northdale counted 30 female students.",
     "Northdale counted 40 female employees.", False),
    ("The length of river channels in Westgate was 1,000 km.",
     "Westgate has 4 km of cycle lanes.", False),
    ("The Westgate company had 12 employees in 2001.",
     "In 2001, Westgate factory had 4 employees in total.", False),
    ("Oakview recorded 140 cases in 2020.",
     "Oakview recorded 110 cases since 2020.", False),
    ("Oakview recorded 140 cases per household.",
     "Oakview recorded 150 cases per worker.", False),
    ("Oakview had 150 cases.",
     "Oakview had between 125 and 180 cases.", False),
    ("In 2020, Elmwood had 1,020 residents.",
     "In 2020, Elmwood had 1.02 thousand residents.", False),
    ("Bluegate had 17% in 2019.",
     "Bluegate had 12% in 2020.", False),
    ("Oakview sold 12 million doses.",
     "Oakview shipped 3 million doses.", False),
    ("Northdale employed more than 40 people.",
     "Northdale had no more than 40 people on staff.", True),
]


class TestVeto(unittest.TestCase):
    def test_separate_condition_from_missing_data(self):
        expected=Counter()
        for claim,passage,veto in EXAMPLES:
            with self.subTest(claim=claim,evidence=passage):
                x = inspect(claim,[passage])
                self.assertIs(x['veto'],veto)
                if veto:
                    self.assertIn(x['kind'],['date','value'])
                    expected[x['kind']]+=1
                self.assertFalse(inspect(claim,[passage,'A second paragraph.'])['veto'])
        self.assertEqual(set(expected),{'date','value'})

    def test_open_end_and_start(self):
        for start,end,expected in (('lt','gt',True),('le','gt',True),('lt','ge',True),('ge','eq',False),
                                   ('le','ge',False),('lt','eq',True),('eq','eq',False)):
            x,y=cut(10,start),cut(10,end)
            self.assertEqual(conflict(x,y),expected)
            self.assertEqual(conflict(y,x),expected)
        self.assertFalse(conflict(cut(10,'ge'),cut(11,'le')))
        self.assertTrue(conflict(cut(10,'ge'),cut(9,'le')))

    def test_span_positions(self):
        t = 'Northdale reported less than 20 cases.'
        v = 'Northdale — Northdale reported 30 cases.'
        check = inspect(t,[v])['checks'][0]
        self.assertEqual(t[slice(*check['claim'])],'20 cases')
        self.assertEqual(v[slice(*check['evidence'])],'30 cases')
        self.assertTrue(check['conflict'])
        self.assertEqual(check['segment'],1)
        self.assertFalse(inspect(t,['Northdale reported 100 doses.'])['veto'])

    def test_cannot_add_a_miss(self):
        for base in (T,F,U,None):
            item = dict(kind='value',veto=True,D=base,C=base,literal_miss=True,truth=F,
                        panel='year',case='a'*18,event='b'*18)
            validated(item)
            for k in ('D_check','C_check','C_literal','C_date','C_value'):
                self.assertIn(answer(item,k),[base,F])
                if base!=T:
                    self.assertEqual(answer(item,k),base)
        item['kind']='none'
        with self.assertRaises(ValueError):
            validated(item)

    def test_control_panel(self):
        group = [dict(C=T,truth=y,panel='missing',event='e'*18,veto=y==U) for y in (T,U)]
        x = pairs(group,'C_check')
        self.assertEqual((x['correct'],x['nei_shift'],x['nei_to_false']),(1,1,1))
        self.assertEqual((x['pair_gain'],x['pair_loss']),(0,0))
        with self.assertRaises(ValueError):
            pairs(group[:1],'C_check')

    def test_mechanical_difference(self):
        self.assertEqual(kind_of('numeric','in 2000','in 2001'),'year')
        self.assertEqual(kind_of('numeric','2018 and 24','2019 and 25'),'number')
        self.assertEqual(kind_of('other','in 2000','in 2001'),'context')
        self.assertEqual(kind_of('missing','in 2000','in 2001'),'missing')
        self.assertEqual(sign_test(8,0),2/256)
        self.assertEqual(sign_test(3,3),1)


if __name__=='__main__':
    unittest.main()
