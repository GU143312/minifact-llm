"""Use synthetic entries only. Never generate human labels for the experiment."""
import unittest
from copy import deepcopy

from evidence_study.short_kit import TAGS,VERSION,bundle,html,match,submission


def questions():
    return [dict(batch=i//5,id=f'sample{i:02d}',text='Not news '+str(i),context={},
                 evidence=[dict(question='',answer='invented')]) for i in range(20)]


def fake(person,n=5):
    data = bundle(questions(),person)
    return dict(version=VERSION,key=data['key'],delivery='return',reviewer=person,position=[0,2],
                pages={'pilot':dict(origin='independent',answers={
                    r['id']:dict(relation='support',reason='synthetic input',issues=[TAGS[0]],evidence=['E1'],
                                 cue=False) for r in questions()[:n]})})


class TestShortKit(unittest.TestCase):
    def test_same_block_anonymous(self):
        a,b = [bundle(questions(),p) for p in 'AB']
        self.assertNotEqual(a['key'],b['key'])
        self.assertEqual({x['id'] for x in a['groups']['pilot']['items'][:5]},
                         {x['id'] for x in b['groups']['pilot']['items'][:5]})
        self.assertIn('MiniFact_20_',html(a).decode('utf8'))
        self.assertNotIn('新闻问答',html(b).decode('utf8'))

    def test_backups_role_and_exposure(self):
        a = fake('A')
        unknown = deepcopy(a)
        unknown['pages']['pilot']['origin']=''
        for v in [unknown,dict(a,delivery='backup'),dict(a,position=[4,0]),fake('B')]:
            with self.assertRaises(ValueError):
                submission(bundle(questions(),'A'),v)

    def test_partial_and_disagreement(self):
        a,b=fake('A'),fake('B',8)
        b['pages']['pilot']['origin']='assisted'
        answers = b['pages']['pilot']['answers']
        answers['sample01'].update(relation='insufficient',issues=[TAGS[1]])
        answers['sample02'].update(issues=[])
        answers['sample03'].update(reason='  ')
        s=match(questions(),a,b)
        self.assertFalse(s['complete'])
        self.assertFalse(s['both_report_no_exposure'])
        self.assertEqual(s['all']['paired'],4)
        self.assertEqual(s['all']['disagreements'],['sample01'])
        self.assertEqual(s['all']['tags'][TAGS[0]]['both_tagged_something'],3)
        self.assertEqual(s['all']['tags'][TAGS[0]]['only_A'],1)
        self.assertEqual(s['all']['tags'][TAGS[1]]['only_B'],1)

    def test_invalid_elements(self):
        for diff in (dict(evidence=['E2']),dict(evidence=['E1','E1']),dict(cue=0),
                     dict(issues=[TAGS[1],TAGS[-1]]),dict(relation='true')):
            doc=fake('A')
            doc['pages']['pilot']['answers']['sample00'].update(diff)
            with self.assertRaises(ValueError):
                submission(bundle(questions(),'A'),doc)

    def test_both_complete(self):
        s=match(questions(),fake('A',20),fake('B',20))
        self.assertTrue(s['complete'])
        self.assertEqual(s['all']['agree'],20)


if __name__=='__main__':
    unittest.main()
