"""Post-hoc sampling, separation from older forms and scoring of partial returns."""
from collections import Counter
from copy import deepcopy
from unittest import TestCase

from alignment_study import pair_review as review


def examples():
    return [dict(id=f'Q{j+1:02d}',text=f'Example {j} <only a test>',batch=j//5,context={},
                 evidence=[dict(question='',answer='A sentence about a library.')]) for j in range(20)]


def deliver(rows,side,ids,mode='independent'):
    form = review.packet(rows,side)
    answers = {qid:dict(reason='Test rationale '+side,relation='support',issues=[],cue=False,evidence=['E1'])
               for qid in ids}
    return dict(version=form['version'],key=form['key'],reviewer=side,delivery='return',
                position=[0,0],pages=dict(pilot=dict(origin=mode,answers=answers)))


class ReviewTests(TestCase):
    def test_selection_is_deterministic_and_complete(self):
        index = review.choose()
        self.assertEqual(index,review.choose())
        self.assertEqual(Counter(z['part'] for z in index.values()),dict(clear=9,unresolved=7,control=4))
        self.assertEqual(len({z['case'] for z in index.values()}),20)
        self.assertEqual(Counter(z['reading'] for z in index.values() if z['part']=='clear'),
                         dict(support=6,refute=3))

    def test_no_answers_no_identical_slots(self):
        rows = examples()
        a,b = [review.packet(rows,p) for p in 'AB']
        self.assertNotEqual(a['key'],b['key'])
        self.assertNotEqual(a['key'],review.short_kit.bundle(rows,'A')['key'])
        for x,y in zip(a['groups']['pilot']['items'],b['groups']['pilot']['items'],strict=True):
            self.assertEqual(x['batch'],y['batch'])
            self.assertNotEqual(x['id'],y['id'])
            self.assertEqual(set(x),{'id','text','context','evidence','batch'})
        self.assertNotIn(b'<only a test>',review.render(a))
        self.assertNotIn(b'__FORM__',review.render(b))
        rows[0]['reading']='injected'
        with self.assertRaises(ValueError):
            review.packet(rows,'A')

    def test_only_common_complete_answers_score(self):
        rows=examples()
        ids=[r['id'] for r in rows]
        chosen=review.choose()
        a=deliver(rows,'A',ids[:8])
        b=deliver(rows,'B',ids[2:10],'assisted')
        group=b['pages']['pilot']['answers']
        group[ids[2]]['relation']='refute'
        group[ids[3]]['reason']=' '
        group[ids[4]]['evidence']=[]
        group[ids[5]]['cue']=True
        r=review.match(rows,chosen,a,b)
        self.assertFalse(r['complete'])
        self.assertFalse(r['both_report_no_exposure'])
        self.assertEqual((r['all']['A'],r['all']['B'],r['all']['paired'],r['all']['agree']),(8,6,4,3))
        self.assertEqual(r['all']['disagreements'],[ids[2]])
        self.assertEqual(r['all']['either_reports_cue'],[ids[5]])
        self.assertEqual([q['paired'] for q in r['batches']],[1,3,0,0])
        self.assertEqual(sum(v['paired'] for v in r['parts'].values()),4)

    def test_completion_does_not_imply_agreement_with_agent(self):
        rows=examples()
        index=review.choose()
        a,b=[deliver(rows,p,index) for p in 'AB']
        result=review.match(rows,index,a,b)
        self.assertTrue(result['complete'] and result['both_report_no_exposure'])
        self.assertEqual(result['parts']['clear']['agent_matches_both'],6)
        self.assertEqual(len(result['parts']['clear']['consensus_differs_from_agent']),3)
        self.assertEqual(len(result['parts']['unresolved']['consensus_differs_from_agent']),7)

    def test_wrong_versions_backups_crossed_roles_and_invalid_references(self):
        rows=examples()
        index=review.choose()
        a,b=[deliver(rows,p,index) for p in 'AB']
        for key,value in [('version',review.short_kit.VERSION),('reviewer','B'),('key','foreign'),
                          ('position',[3,5]),('delivery','backup')]:
            with self.subTest(key=key),self.assertRaises(ValueError):
                review.match(rows,index,{**a,key:value},b)
        bad=deepcopy(b)
        bad['pages']['pilot']['answers']['Q01']['evidence']=['E2']
        with self.assertRaises(ValueError):
            review.match(rows,index,a,bad)
