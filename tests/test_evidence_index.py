"""The search string manipulation must never introduce an assertion or a scoring key."""
import copy
import unittest

from direct_study.common import F,T,U,read
from evidence_study import index_data as data,index_score as score
from evidence_study.base import PUBLIC


class SearchChanges(unittest.TestCase):
    def test_only_last_field_changes(self):
        row = dict(id='mock',text='In 2020, Lindenburg recorded 540 jobs.',context={},
                   evidence=[dict(question='When?',answer='The report dates to 2021.')])
        pool = {n:['a'*n,'c'*n,'d'*n,'z'*n] for n in range(3,13)}
        before = copy.deepcopy(row)
        docs,fields = data.variants(row,pool)
        self.assertEqual(row,before)
        self.assertEqual(len(docs),7)
        def last(k):
            return next(x for x in docs if x['id']==fields['arms'][k])['evidence'][-1]['answer']
        self.assertEqual(len(last('W')),len(last('O')))
        for k in 'HOWNUYA':
            self.assertEqual('540' in last(k),k in 'NA')
            self.assertEqual('jobs' in last(k),k in 'UA')
            self.assertEqual('2020' in last(k),k in 'YA')
            self.assertEqual('lindenburg' in last(k),k in 'WNUYA')
        for doc in docs:
            self.assertEqual(set(doc),set(row))
            self.assertEqual(doc['evidence'][:-1],before['evidence'])
            self.assertEqual(doc['text'],before['text'])
            self.assertEqual(doc['context'],before['context'])
            self.assertTrue(doc['evidence'][-1]['answer'].startswith(data.PREFIX))

    def test_balanced_flow_and_ignored_label(self):
        rows = [dict(publisher=str(i%2),truth=y,C=dict(O=a,W=b))
                for i,(y,a,b) in enumerate(((T,F,T),(F,T,U),(T,U,F),(F,F,T),(F,T,T),(T,None,T)))]
        v = score.changes(rows,'C','OW',True)
        self.assertEqual([v[k] for k in ('changed','into_true','out_of_true','new_fp','removed_fp',
                                         'new_strict','removed_strict')],[5,3,1,1,1,1,1])
        self.assertEqual(v['yes_change'],2/6)
        self.assertNotIn('correct',score.counts([rows[1]],'C','O'))

    def test_archive_conservation(self):
        p = read(PUBLIC/'index_metrics.json')
        for model in ('D','C'):
            holder = p['models'][model]
            self.assertEqual([holder['observed'][k]['delta']['n'] for k in 'NUYA'],[283,159,151,388])
            for key,x in holder['groups'].items():
                for a in x['counts'].values():
                    self.assertEqual(x['n'],a['yes']+a['no']+a['abstain']+a['invalid'])
                for pair,v in x['differences'].items():
                    old,new = [x['counts'][k] for k in pair]
                    self.assertEqual(v['into_true']-v['out_of_true'],new['yes']-old['yes'])
                    self.assertEqual(v['into_false']-v['out_of_false'],new['no']-old['no'])
                    self.assertEqual(v['new_strict']-v['removed_strict'],new['strict']-old['strict'])
                    self.assertEqual(v['new_fp']-v['removed_fp'],new.get('fp',0)-old.get('fp',0))
                    if key=='extra':
                        self.assertNotIn('correct',new)


if __name__=='__main__':
    unittest.main()
