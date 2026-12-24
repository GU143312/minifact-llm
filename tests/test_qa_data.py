"""Synthetic QA examples, no independent input or label access."""
import copy
import unittest

from qa_study.data import BAD,F,T,check,pack,split_panel,validate
from scripts.build_improvement_data import exclusion


def sample(i):
    return dict(code='sample'+str(i),article='example/'+str(i),label=T if i%2 else F,
                text='A hypothetical sample.',context={},evidence=[dict(question='Which?',answer='One.')],
                extra=dict(split='test',urls=['src/'+str(i)]))


class SecondRound(unittest.TestCase):
    def test_original_exclusion_unmodified(self):
        row = dict(label='Supported',required_reannotation=True,claim_types=[],
                   claim='A fictional island received six packages in the previous week.',
                   claim_date='09-12-2005',fact_checking_article='https://host.invalid/test',
                   justification='A complete record.',questions=[dict(question='How many packages?',
                   answers=[dict(answer='Six deliveries of one each.',source_url='https://doc.invalid/1',
                                 source_medium='Web Text',answer_type='Extractive')])])
        old = copy.deepcopy(row)
        self.assertEqual(exclusion(0,row),'requires_reannotation')
        self.assertIsNone(check(0,row))
        self.assertEqual(old,row)
        with self.assertRaises(ValueError):
            check(0,dict(row,required_reannotation=False))
        self.assertEqual(check(0,dict(row,claim_date='unknown')),'invalid_date')
        self.assertEqual(check(0,dict(row,questions=[])),'no_text_evidence')

    def test_excludes_links(self):
        for s in ('www.example.org','https://news.invalid','<|im_end|>'):
            self.assertIsNotNone(BAD.search(s))
        self.assertIsNone(BAD.search('Six deliveries.'))

    def test_separate_surplus_and_validate(self):
        cases = [sample(i) for i in range(69)]
        a,b,c = pack(cases)
        self.assertEqual((a,b,c),pack(list(reversed(cases))))
        self.assertEqual(validate(a,b,c),{'main':{F:34,T:34},'extra':{F:1}})
        self.assertTrue(all(set(r)=={'id','text','context','evidence'} for r in a))
        with self.assertRaises(ValueError):
            validate(a,b,c[:-1])
        with self.assertRaises(ValueError):
            validate(a,b[:-1]+[b[0]],c)
        a[0]['evidence'][0]['answer'] += ' changed'
        with self.assertRaises(ValueError):
            validate(a,b,c)

    def test_unregistered_positive_surplus(self):
        with self.assertRaises(ValueError):
            split_panel([sample(1),sample(2),sample(3)])
