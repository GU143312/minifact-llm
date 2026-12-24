"""Offline tests for temporal separation, matched evidence and irreversible selection."""
from itertools import product
import unittest

import numpy as np

from direct_study.common import F,T,U
from direct_study.external import narrative
from transfer_study.base import before
from transfer_study.contrast import difference,eligible
from transfer_study.materials import day,extract,match,reason
from transfer_study.panels import package,sample,valid
from transfer_study.readers import project
from transfer_study.rules import (PLANS,RULES,REFERENCE,calibrate,choose,decide,objective,table,
                                  thresholds,two_questions)


class Samples(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(str(day('July 2, 2022')), '2022-07-02')
        self.assertEqual(extract('One claim. No evidence, so we rate the claim .'), 'One claim.')
        self.assertEqual(extract('A date? “The date was Monday.” We rate this .'),'A date? “The date was Monday.”')
        self.assertEqual(extract('A complete sentence.'),'')
        self.assertEqual(extract('we rate this .'),'')
        base = 'The city library opened two new branches in July'
        text = ('The city library opened two new branches in July. It announced these additions '
                'last year near the waterfront following public consultation in June. ')
        self.assertIsNone(reason(base,text,''))
        self.assertEqual(reason(base,text+'This is .',''), 'broken')
        self.assertEqual(reason(base,text+'We rate that.',''),'verdict_or_url')

    def test_edit_span(self):
        d = difference('It was completed in 2013.','It was completed in 2017.')
        self.assertEqual((d['numeric'],d['common'],d['change']),(True,4,1))
        self.assertIsNone(difference('Once, in Rome.','Once IN ROME'))
        self.assertFalse(difference('A library','A new library')['numeric'])
        base = dict(page='Merton',wiki_revision_id='117',claim='Merton opened the library in 2018.',
                    evidence='Merton opened the municipal library in 2018.',label='SUPPORTS')
        alt = dict(base,label='REFUTES',evidence='Merton opened the municipal library in 2019.')
        self.assertEqual(eligible([base,alt])[-1],'numeric')
        self.assertEqual(eligible([base,dict(alt,label='NOT ENOUGH INFO')])[-1],'missing')
        self.assertIsNone(eligible([base,base]))
        self.assertIsNone(eligible([base,dict(alt,evidence='There was a dense green forest.')]))

    def test_no_source_or_id_in_prompt(self):
        a = dict(text='This is a statement',id='secret',context={},evidence=[dict(question='a',answer='b')])
        for s in ['P','X','Q4','R4']:
            self.assertEqual(project(a,s),project(dict(a,id='judgment'),s))
            self.assertNotIn('secret',str(project(a,s)))
            with self.assertRaises(Exception):
                project(dict(a,verdict=T),s)
        for wrong in ('reserve','bridge','independent','new'):
            with self.assertRaises(Exception):
                before(wrong)

    def test_paired_sets_and_key(self):
        rows = []
        for j in range(2):
            for y,n in ((T,100),(F,380)):
                for i in range(n):
                    name = f'{i}-{j}-{y}'
                    rows.append(narrative(name,'LIAR2',y,name,['evidence'],year=j+2017,medium=('media','other')[j]))
        stats = {}
        a,r = match(rows,stats)
        self.assertEqual((len(a),len(r)),(400,400))
        pairs = dict(reversal=[],absence=[])
        for i in range(300):
            panel = 'reversal' if i<200 else 'absence'
            for y in [T, F if i<200 else U]:
                title = 'A'+str(i)
                pairs[panel].append(narrative(title+y,'vc',y,title,[y],event=title,revision=str(i),
                                               title=title,change={},kind=['numeric','other','missing'][i//100]))
        inputs,keys = package(dict(time=a,risk=r,**pairs))
        self.assertEqual(valid(inputs,keys)['time'][T],200)
        self.assertEqual(len(sample(keys)),100)
        self.assertEqual(sample(keys),sample(keys[::-1]))
        self.assertTrue(all('panel' not in r for r in inputs))
        for field,value in [('medium','nonsense'),('packet','change')]:
            corrupted = [dict(k) for k in keys]
            next(k for k in corrupted if k['panel']=='time')[field] = value
            with self.assertRaises(Exception):
                valid(inputs,corrupted)
        corrupted = [dict(k) for k in keys]
        next(k for k in corrupted if k['panel']=='absence')['event'] = 'unpaired'
        with self.assertRaises(Exception):
            valid(inputs,corrupted)
        with self.assertRaises(Exception):
            valid(inputs,keys[:-1])


class Calibration(unittest.TestCase):
    def test_directions(self):
        self.assertEqual(two_questions([T,F,T,F,U],[F,T,T,F,T]),[T,F,U,U,U])
        for val in [None, 'UNKNOWN', 0]:
            with self.assertRaises(Exception):
                two_questions([T],[val])

    def test_boundary(self):
        self.assertEqual(decide([-.10,.2,.201],[U]*3,[T]*3,[F]*3,'ordinary',-.1,.2),[F,U,T])
        d = [F,U,T,F,F]
        p = [T,T,T,F,U]
        x = [F,F,F,T,F]
        self.assertEqual(decide([.35,.30,.20,.45,.46],d,p,x,'raise',0,.20),[F,U,U,F,T])
        self.assertEqual(decide([.351,.301,.21,.45,.46],d,p,x,'gap',0,.20),[T,T,T,F,F])
        self.assertEqual(decide([-.2,.6,.61],[F,U,U],[F]*3,[F]*3,'gap',0,.20),[U,U,T])
        with self.assertRaises(Exception):
            decide([np.nan],[T],[T],[F],'gap',0,.2)

    def test_oneway_dominance(self):
        for d,p,x,z in product((T,F,U,None),(T,F,U),(T,F,U),(-1.,0.,.8)):
            v = decide([z],[d],[p],[x],'oneway',0,.6)[0]
            self.assertLessEqual(int(v==T),int(d==T))
            self.assertLessEqual(int(v!=F),int(d!=F))

    def test_calibration_is_global(self):
        names = ['av']*4+['liar']*4
        y,d = [T,F,T,F]*2,[U,T,T,F]*2
        z = [.6,-.6,.2,-.2]*2
        p,x = [T,F]*4,[F,T]*4
        for rule in RULES:
            cut,result = calibrate(rule,z,d,p,x,names,y)
            self.assertIn((cut['lo'],cut['hi']),list(thresholds(rule)))
            actual = table(names,y,decide(z,d,p,x,**cut))
            self.assertEqual(actual,result['oof'])
            self.assertEqual(objective(actual,table(names,y,d)),tuple(result['rank']))

    def test_selection(self):
        names = ['av']*4+['liar']*4
        y = [T,F,T,F]*2
        d = table(names,y,[U,T,T,F]*2)
        s = table(names,y,y)
        data = {k:s for k in REFERENCE}
        data.update({g+'/'+r:d for g in PLANS for r in RULES})
        data['D'] = d
        self.assertIsNone(choose(data)['winner'])
        data['joint/gap']=s
        self.assertEqual(choose(data)['winner'],'joint/gap')
        data['joint/ordinary']=s
        self.assertEqual(choose(data)['winner'],'joint/gap')
        del data['C']
        with self.assertRaises(Exception):
            choose(data)
