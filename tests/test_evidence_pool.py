from copy import deepcopy
import unittest

from direct_study.common import read
from evidence_study import pool as p, pool_score as s


class TestRetrievalPool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read(p.OUT)
        cls.files = [read(u) for u in (s.PRIOR,s.ROWS,s.TARGET)]
        cls.x = s.summary(cls.rows,*cls.files)

    def test_sources_count_once(self):
        self.assertEqual(self.x,read(p.METRICS))
        for v in self.x['groups'].values():
            self.assertEqual(v['complete']+v['screened_only']+v['expanded'],v['n'])
            self.assertEqual(v['repeats']+v['different'],v['raw'])
            self.assertEqual(sum(v['unique_by_reason'].values()),v['different'])
        all_rows = self.x['groups']['all']
        self.assertEqual((all_rows['raw'],all_rows['repeats'],all_rows['different']),(2034,416,1618))
        self.assertEqual((all_rows['unique_by_reason']['kept'],all_rows['unique_by_reason']['cap']),(1408,0))

    def test_review_denominator(self):
        m = self.x['groups']
        self.assertEqual((m['main']['expanded'],m['main']['exclude'],m['main']['reading']['n']),(52,1,51))
        self.assertEqual(m['extra']['reading']['n'],0)
        self.assertEqual((m['rejected']['complete'],m['rejected']['screened_only'],m['rejected']['expanded']),
                         (56,7,16))
        self.assertEqual((m['rejected']['reading']['gained'],m['approved']['reading']['gained']),(0,0))
        self.assertEqual(m['rejected_source']['complete'],22)
        self.assertEqual(m['approved_source']['complete'],12)
        self.assertEqual((m['main']['reading']['gained'],m['main']['reading']['lost']),(1,2))

    def test_first_occurrences(self):
        line = 'Northern freight output rose sharply in March according to the regional authority.'
        cue = 'The original claim is false according to one person.'
        question = 'Northern freight increased by half in March.'
        items = [{'top_k_doc':[line,line,cue,'freight']},{'top_k_doc':[cue]}]
        ledger, original, more = p.trace(question,items)
        self.assertEqual(ledger,['kept',1,'cues','length',3])
        self.assertEqual(original,[line])
        self.assertEqual(more,['freight'])

    def test_pointer_integrity(self):
        for ledger in ([1,'kept'],['kept',True],['kept',1,2],['x'],['kept',0]):
            rows = deepcopy(self.rows)
            rows[0]['raw']=ledger
            with self.assertRaises(ValueError):
                s.link(rows,*self.files)
        rows = deepcopy(self.rows)
        next(r for r in rows if r['vote'])['vote']['evidence']=[9]
        with self.assertRaises(ValueError):
            s.link(rows,*self.files)


if __name__=='__main__':
    unittest.main()
