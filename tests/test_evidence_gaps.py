"""Field-level prompts must neither issue a verdict nor credit lexical coincidence as proof."""
import unittest
from direct_study.common import read
from direct_study.predict import normalize
from evidence_study.base import PUBLIC
from evidence_study.gaps import inspect,temporal


def run(text,evidence,when=None):
    return inspect(normalize([dict(id='unit-test',text=text,context={'claim_date':when},
                                  evidence=evidence)])[0])


def flags(r):
    return set(v for v,f in r['flags'].items() if f)


class GapTests(unittest.TestCase):
    def test_demonstrations_and_positions(self):
        inputs=normalize(read(PUBLIC/'request_examples.json'))
        rows=list(map(inspect,inputs))
        expected=['U','Y','NY','N','','U','N','']
        for doc,r,k in zip(inputs,rows,expected,strict=True):
            self.assertEqual(flags(r),set(k),doc['id'])
            self.assertNotIn('verdict',r)
            self.assertEqual(r['all_located'],not k)
            for field in r['mentions']:
                x=field['query']
                self.assertEqual(doc['text'][slice(*x['span'])],x['surface'])
                for item in field['nearby']:
                    answer=doc['evidence'][item['evidence']-1]['answer']
                    self.assertEqual(answer[slice(*item['span'])],item['surface'])
        self.assertEqual(rows[2]['missing_years'],[2018])
        self.assertEqual(rows[3]['follow_up'][0]['code'],'value')
        self.assertEqual(rows[6]['follow_up'][0]['code'],'multiple')

    def test_baseline_and_target(self):
        t='The amount grew from 2018 to 2020.'
        self.assertEqual([(q['role'],q['year']) for q in temporal(t)],[('base',2018),('other',2020)])
        y='Linford served 20 people last year.'
        self.assertIn('Y',flags(run(y,[y])))
        self.assertIn('Y',flags(run(y,[y],'2018-04-20')))
        self.assertFalse(run(y,['Linford served 20 people in 2017.'],'invalid')['all_located'])
        self.assertTrue(run(y,['Linford served 20 people in 2017.'],'2018-04-20')['all_located'])

    def test_unit_or_time_mismatch_cannot_be_value_mismatch(self):
        t='In 2020, Grantsville issued $100 per worker.'
        for e in ['In 2020, Grantsville issued €160 per worker.',
                  'In 2019, Grantsville issued $110 per worker.',
                  'In 2020, Grantsville issued $115 per student.']:
            r=run(t,[e])
            self.assertFalse(r['all_located'])
            self.assertNotIn('N',flags(r))
            self.assertIsNone(r['mentions'][0]['nearby'][0]['satisfies'])

    def test_unsupported_operations(self):
        for q in ['The transit board funded about 100 jobs.', 'The transit board did not fund 100 jobs.',
                  'The transit board will fund 100 jobs.', 'The transit board added 100 jobs this quarter.']:
            self.assertFalse(run(q,[q])['all_located'])
        s='In 2018 Linford supported 200 jobs.'
        self.assertFalse(run(s,[s.replace('200','at least 200')])['all_located'])

    def test_no_claim_extracted(self):
        a=run('Forests are green.',['Grass is green.'])
        self.assertFalse(a['all_located'])
        self.assertEqual(flags(a),set())
        self.assertEqual(a['follow_up'][0]['code'],'not_extracted')

    def test_ambiguity_and_anchors(self):
        q='The bridge cost $100.'
        self.assertFalse(run(q,['The bridge opened. The store had $100.'])['all_located'])
        self.assertTrue(run(q,['The bridge cost $100.','The bridge cost $100.'])['all_located'])
        self.assertFalse(run(q,['The bridge cost $100.','The bridge cost $99.'])['all_located'])


if __name__=='__main__':
    unittest.main()
