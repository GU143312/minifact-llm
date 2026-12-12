import copy
import unittest
from fractions import Fraction
from news_structure.engine import number,dates,compare,decide,evaluate
from news_structure.development import inputs,drafts


def f(value,unit='people',time='2020',op='eq'):
    return {'subject':'A','attribute':'count','time':time,'location':'B','attribution':'',
        'kind':'number','op':op,'value':value,'upper':'','unit':unit,'calculation':None,'citations':[]}


class NewsEngineTests(unittest.TestCase):
    def test_exact_scales_and_dimensions(self):
        self.assertEqual(number('10,718.43 million'),Fraction(10718430000))
        self.assertEqual(number('fifty'),50);self.assertEqual(number('1.41 crores'),14100000)
        self.assertEqual(compare(f('1','metres'),f('100','cm')),'supports')
        self.assertEqual(compare(f('18','doses'),f('18','people')),'unresolved')
        self.assertEqual(compare(f('1.5 crore','doses',op='approx'),f('1.41 crores','children',op='approx')),'unresolved')

    def test_open_threshold_and_ranges(self):
        self.assertEqual(compare(f('50',op='gt'),f('50')),'contradicts')
        self.assertEqual(compare(f('50',op='ge'),f('50')),'supports')
        e=f('30',op='between');e['upper']='70'
        self.assertEqual(compare(f('50',op='gt'),e),'unresolved')
        self.assertEqual(compare(f('70',op='le'),e),'supports')

    def test_dates_and_scope(self):
        c=f('March 2016');c.update(kind='date',unit='')
        e={**c,'value':'26th March 2016'}
        self.assertEqual(compare(c,e),'supports')
        e['time']='2019';s={'claim':[c],'evidence':[e],'unrepresented':[]}
        self.assertEqual(decide(s)['relation'],'unresolved')

    def test_conflicting_evidence_is_not_neutral(self):
        s={'claim':[f('10')],'evidence':[f('10'),f('11')],'unrepresented':[]}
        out=decide(s);self.assertIsNone(out['relation']);self.assertIn('conflicting',out['status'])

    def test_difference_ratio_and_approximation(self):
        c=f('25','percent',time='');c['calculation']={'operation':'ratio','from_time':'before','to_time':'after'}
        e=[f('80','units',time='before'),f('20','units',time='after')]
        self.assertEqual(decide({'claim':[c],'evidence':e,'unrepresented':[]})['relation'],'supports')
        c['op']='approx';self.assertIsNone(decide({'claim':[c],'evidence':e,'unrepresented':[]})['relation'])
        c=f('60','units',time='');c['calculation']={'operation':'difference','from_time':'after','to_time':'before'}
        self.assertEqual(decide({'claim':[c],'evidence':e,'unrepresented':[]})['relation'],'supports')

    def test_missing_and_partial_extraction_distinguished(self):
        s={'claim':[f('10')],'evidence':[],'unrepresented':[]}
        self.assertEqual(decide(s)['relation'],'unresolved')
        s['unrepresented']=['another material condition'];self.assertIsNone(decide(s)['relation'])

    def test_reference_provenance_and_question_only_operand_rejected(self):
        rows={r['id']:r for r in inputs()}
        for ref in drafts():self.assertNotEqual(evaluate(ref['structure'],rows[ref['id']])['status'],'needs_review_invalid_structure',ref['id'])
        ref=next(r for r in drafts() if r['id']=='MFN-1520');s=copy.deepcopy(ref['structure'])
        s['evidence'][0]['citations']=[s['evidence'][0]['citations'][0]]
        self.assertEqual(evaluate(s,rows[ref['id']])['status'],'needs_review_invalid_structure')
        s=copy.deepcopy(ref['structure']);s['evidence'][0]['value']='777'
        self.assertEqual(evaluate(s,rows[ref['id']])['status'],'needs_review_invalid_structure')

    def test_repeated_quote_occurrence_is_explicit(self):
        row={'text':'10 and 10','evidence':[]};c=f('10');c['citations']=[{'source':'claim','quote':'10','occurrence':1}]
        out=evaluate({'claim':[c],'evidence':[],'unrepresented':[]},row)
        self.assertEqual(out['spans'][0]['start_idx'],7)


if __name__=='__main__':unittest.main()
