"""Entirely synthetic tests. No access to original claims, answers, model weights or the GPU."""
import json
from fractions import Fraction
import importlib.util
import unittest

from direct_study.common import F,T,U,QUESTION
from evidence_study.quantities import amounts, year_roles
from evidence_study.alignment import compatibility, consistent, inspect, quantity, lexical
from evidence_study.forms import render, pair, validate

NP = importlib.util.find_spec('numpy') is not None
if NP:
    import numpy as np
    from evidence_study.audit import parse
    from evidence_study.diagnosis import counts, path, support_gap, SIZES
    from evidence_study.readout import choose, constrained, develop, apply
    from direct_study.learner import decide


def sample(text,ev,sid='abc'):
    return dict(id=sid,text=text,evidence=[dict(question=QUESTION,answer=e) for e in ev],context={})


class Spotter(unittest.TestCase):
    def test_measure_scales(self):
        for text,unit,value in [
            ('at least $1.2m','USD',1200000),('R3 billion','ZAR',3*10**9),('2 crore','number',2*10**7),
            ('4 lakh people','persons',400000),('4,00,000 cases','cases',400000),
            ('32 basis points','pp',Fraction(32,100)),('two in every five','%',40),
            ('three quarters','%',75),('one third','%',Fraction(100,3)),('1 500 m','m',1500),
            ('2.5 km','m',2500),('5.3 tonnes','kg',5300),('14000g','kg',14),('−8.3%','%',Fraction(-83,10)),
            ('One hundred and four doses','doses',104),('2.6 million tests','tests',2600000),
            ('20.2% of GDP','%',Fraction('20.2')),('20 years','years',20)]:
            with self.subTest(text):
                x, = amounts(text)
                self.assertEqual((x.unit,x.value),(unit,value))
                self.assertEqual(text[x.start:x.end],x.surface)

    def test_days_years_and_money(self):
        self.assertEqual(year_roles('From 1999-2000 to FY2020. $1984'),
                         ((1999,'base'),(2000,'other'),(2020,'other')))
        self.assertEqual([v for v,_ in year_roles('During 2010/11 and 2014–15.')],[2010,2011,2014,2015])
        self.assertEqual(amounts('COVID-19, 2021-08-16.'),())
        a,b = amounts('It grew from 15% in 2003 to 19% in 2010.')
        self.assertEqual((a.year,b.year),(2003,2010))
        self.assertIn((2003,'base'),year_roles('It grew from 15% in 2003 to 19% in 2010.'))

    def test_incompatible_does_not_mean_refuted(self):
        for query,record,label in [
            ('2 million people','2 million doses','different_unit'),
            ('3%','3 percentage points','different_unit'),
            ('3% of GDP in 2018','3% of GNI in 2018','different_denominator'),
            ('$234 per student','$234 per year','different_denominator'),
            ('15 people in 2021','15 people in 2022','different_year'),
            ('$15 in 2020','$15','missing_year'),('15','15 people','unknown'),('15','15','untyped')]:
            with self.subTest(query):
                self.assertEqual(compatibility(amounts(query)[0],amounts(record)[0]),label)
                r = inspect(sample(query,[record]))
                self.assertIsNone(r['measurements'][0]['evidence'][0]['consistent'])

    def test_explicit_bounds_and_equivalence(self):
        for q,v,ok in [('over 45%','45%',False),('at least 45%','45%',True),
                       ('less than $1.2 billion','$1200 million',False),
                       ('at most $1.2 billion','$1200 million',True),
                       ('20 percentage points','2000 basis points',True),('15 km','15000 m',True)]:
            self.assertEqual(consistent(amounts(q)[0],amounts(v)[0]),ok)
        self.assertIsNone(inspect(sample('4 people',['over 4 people']))['measurements'][0]['evidence'][0]['consistent'])

    def test_numeric_versus_lexical(self):
        self.assertEqual(lexical('The cost was $4 million.',['cost $20 million']),
                         lexical('The cost was $4 million.',['cost $4 million']))
        self.assertTrue(quantity('25% in 2019',['25% in 2018'])['any_only_wrong_year'])
        self.assertTrue(quantity('20%',['20 percentage points'])['any_identical_face_wrong_unit'])
        self.assertFalse(quantity('30%',['30 votes'])['full_match'])
        self.assertTrue(quantity('30%',['30%'])['full_match'])


class OfflineReview(unittest.TestCase):
    def setUp(self):
        self.form = dict(version='demo',reviewer='A',key='key')
        rec = dict(id='a',batch=0,evidence=[1])
        self.bundle = dict(**self.form,groups={'news':dict(items=[rec,dict(id='b',batch=0)])})
        self.entry = dict(relation='support',evidence=['E1'],issues=[],reason='first',cue=False)
        self.value = dict(**self.form,delivery='return',position=[0,1],
                          pages={'news':dict(origin='independent',answers={'a':self.entry})})

    def test_partial_does_not_approve(self):
        a = validate(self.bundle,self.value)
        core = pair(a,a)['news']['core']
        self.assertEqual((core['both'],core['complete'],core['both_report_independent']),(1,False,False))

    def test_invalid_roles_tags_empty_and_backup(self):
        for key,value in [('reviewer','B'),('key','wrong'),('delivery','backup')]:
            with self.assertRaises(ValueError):
                validate(self.bundle,{**self.value,key:value})
        for key,value in [('relation','fake'),('issues',['未见关键差异','时间']),('evidence',['E0']),
                          ('evidence',['E1','E1']),('reason','')]:
            doc = json.loads(json.dumps(self.value))
            doc['pages']['news']['answers']['a'][key] = value
            with self.assertRaises(ValueError):
                validate(self.bundle,doc)

    def test_untrusted_text_is_data(self):
        payload = '</script><img src=x onerror=alert(1)>'
        self.assertNotIn(payload.encode(),render({'text':payload}))


@unittest.skipUnless(NP,'NumPy required for model and audit replay')
class Historical(unittest.TestCase):
    def test_boundaries(self):
        self.assertEqual([path(v) for v in [-.05,-.049,.20,.201]],['direct_f','defer','defer','direct_t'])
        rows = [dict(panel=g,relation='S') for g,n in SIZES.items() for _ in range(n)]
        v = support_gap(rows,[dict(r,relation='I') for r in rows])
        self.assertEqual(v['ci95'],[1.,1.])
        with self.assertRaises(ValueError):
            support_gap(rows,rows[:-1])

    def test_references(self):
        items = [dict(id='X001',evidence=['text'])]
        text = 'X001\tS\tN\t1\tvalid reason'
        self.assertEqual(parse([text],items)['X001']['evidence'],[1])
        for line in [text.replace('\t1\t','\t-\t'),text.replace('\t1\t','\t2\t'),
                     text.replace('X001','X002'),text.replace('\tN\t','\tX\t')]:
            with self.assertRaises(ValueError):
                parse([line],items)


@unittest.skipUnless(NP,'NumPy required for fitting')
class Cutoffs(unittest.TestCase):
    def test_only_ever_flips_to_refute(self):
        from accuracy_study.design import counts as evaluate
        y = [T,F]*50
        d = [F,T,U,None,T]*20
        z = np.random.default_rng(123).normal(size=len(y))
        for k in ('P','G','B'):
            cut = constrained(z,d,y,k)
            p = decide(z,d,**cut)
            for r in ('fp','missed','strict'):
                self.assertLessEqual(evaluate(y,p)[r],evaluate(y,d)[r])
            if k=='P':
                self.assertTrue(all(a==b or b==F for a,b in zip(d,p)))

    def test_development_ignores_unsafe_gain(self):
        v = dict(correct=14,strict=2,missed=3,fp=2)
        data = dict(D=v,P=v,G=dict(v,correct=15),B=dict(v,correct=16,strict=3))
        self.assertEqual(choose(data),('G',True))
        data['G'] = v
        self.assertEqual(choose(data),('P',False))

    def test_split_replay(self):
        docs = [sample(f'We recorded {i} people.',[f'There were {i%3} people.'],str(i)) for i in range(18)]
        refs = [dict(id=r['id'],verdict=[T,F][i%2],panel='fit' if i<14 else 'dev',group='demo')
                for i,r in enumerate(docs)]
        base = [dict(id=r['id'],score=.2,baseline=U,experimental=U,deferred_nli_pairs=0) for r in docs]
        x = {k:np.arange(36,dtype=float).reshape(18,2) for k in ('scores','Q4','R4')}
        info,model,values = develop(docs,x,base,refs)
        self.assertEqual(apply(docs[14:],{k:a[14:] for k,a in x.items()},base[14:],model),values[14:])
        # A change of development labels may change selection but never the fitted models or their cutoffs.
        for r in refs[14:]:
            r['verdict'] = T if r['verdict']==F else F
        self.assertEqual(develop(docs,x,base,refs)[1],model)


if __name__=='__main__':
    unittest.main()
