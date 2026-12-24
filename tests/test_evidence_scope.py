import unittest

from direct_study.common import F,T,U,read
from evidence_study.annual import packet
from evidence_study.arithmetic import Observation
from evidence_study.base import PUBLIC
from evidence_study.guard import guarded
from evidence_study.table import check,normalize_phrase,verify_table
from evidence_study.wording import cases


class Contracts(unittest.TestCase):
    def setUp(self):
        self.values = [Observation('New Town','staffing',i,x,'jobs') for i,x in [(2015,20),(2020,30)]]

    def probe(self,text,date='2022-03-04'):
        return verify_table(packet('case',text,date,self.values))

    def test_cli_cases(self):
        cases = read(PUBLIC/'table_examples.json')
        results = list(map(check,cases))
        self.assertEqual([r['verdict'] for r in results],[T,F,T,U,U,None,U,F])
        self.assertEqual(results[1]['trace']['computed'],'8')
        self.assertEqual(results[2]['trace']['computed'],'20')
        self.assertEqual(results[3]['reason'],'missing_reference')
        self.assertEqual(results[4]['reason'],'dimension_mismatch')
        self.assertFalse(results[5]['routed'])
        self.assertEqual(results[6]['reason'],'different_scope')
        self.assertEqual(results[7]['query']['op'],'gt')

    def test_threshold_aliases_do_not_relax_equalities(self):
        for quantifier,t in [('a minimum of',T),('in excess of',F),('at least',T),('over',F)]:
            self.assertEqual(self.probe(f'New Town recorded {quantifier} 30 jobs for staffing in 2020.')['verdict'],t)
        text = 'In 2020, staffing for New Town was in excess of 29 jobs in July.'
        self.assertFalse(self.probe(text)['routed'])
        self.assertNotEqual(text,normalize_phrase(text))
        self.assertEqual(normalize_phrase('for each year'), 'for each year')

    def test_absolute_change_and_order(self):
        for phrase in ('Between 2015 and 2020, staffing in New Town increased by 10 jobs.',
                       'New Town reported a rise of 10 positions in staffing from 2015 to 2020.',
                       'In 2020 staffing in New Town was up 50% compared with 2015.'):
            self.assertEqual(self.probe(phrase)['verdict'],T)
        for phrase in ('New Town staffing rose by 10 jobs from 2020 to 2015.',
                       'New Town staffing rose to 10 jobs from 2015 to 2020.',
                       'Between 2015 and 2020, staffing in New Town rose by 10 jobs per year.',
                       'Yesterday New Town staffing reached 10 jobs.',
                       'In 2020 New Town staffing was 30 jobs in the east.',
                       'New Town staffing was 30 jobs in 2027.'):
            self.assertFalse(self.probe(phrase)['routed'],phrase)

    def test_wrong_population_and_compound_are_deferred(self):
        row = Observation('New Town','coverage',2020,30,'persons')
        for text in ('In 2020 New Town reported coverage of 30 workers.',
                     'In 2020 New Town reported coverage of 30 people after the event.',
                     'In 2020 New Town recorded coverage of 30 people and added 2 jobs.',
                     'In 2020 New Town expected coverage of 30 people.'):
            self.assertIsNone(guarded(packet('z',text,'2022-03-04',[row]))['verdict'])

    def test_unsupported_is_not_nei(self):
        x = self.probe('In 2019, staffing in New Town was 30 jobs.')
        self.assertEqual(x['verdict'],U)
        self.assertEqual(x['trace']['missing_year'],2019)
        x = self.probe('Staffing in New Town was 30 jobs.')
        self.assertIsNone(x['verdict'])
        self.assertFalse(x['routed'])

    def test_repaired_phrases_regression_only(self):
        n = 0
        for variant,doc,key in cases():
            result = verify_table(doc)
            if variant=='scope':
                self.assertFalse(result['routed'],doc['text'])
            else:
                self.assertEqual(result['verdict'],key['truth'],doc['text'])
                self.assertEqual(result['query']['scope'],key['query']['scope'])
                self.assertEqual(result['query']['start'],key['query']['start'])
            n += 1
        self.assertEqual(n,1320)
