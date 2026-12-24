"""Replay an excerpt-only diagnosis, including the excluded control."""
from copy import deepcopy
import unittest

from direct_study.common import read
from evidence_study import targets as t, target_score as s


class TestArticleTarget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read(t.OUT)
        cls.data = [read(p) for p in (s.PRIOR,s.ROWS,s.PAIR)]
        cls.results = s.summary(cls.rows,*cls.data)

    def test_reproduction(self):
        self.assertEqual(self.results,read(t.METRICS))
        self.assertEqual((self.results['frame'],self.results['rated']),(202,201))
        self.assertEqual([r['case'] for r in self.rows if r['skipped']],[s.SKIP])
        self.assertEqual(self.results['groups']['correct']['frame'],72)
        self.assertEqual(self.results['groups']['correct']['n'],71)
        self.assertEqual(self.results['groups']['rejected']['n'],79)
        self.assertEqual(self.results['groups']['rejected']['cross']['O']['R'],5)
        self.assertEqual(self.results['groups']['rejected']['numeric_conflicts'],3)

    def test_three_different_views(self):
        a,b = (self.results['matched'][k] for k in ('rejected','correct'))
        self.assertEqual(a['topics'],b['topics'])
        self.assertEqual((a['n'],b['n']),(71,71))
        self.assertEqual((a['relations']['S'],b['relations']['S']),(30,30))
        self.assertEqual((a['coverage']['by_original']['S'],b['coverage']['by_original']['S']),(1,15))
        self.assertEqual((a['coverage']['by_supplement']['S'],b['coverage']['by_supplement']['S']),(6,26))
        self.assertEqual(self.results['trajectories']['approved']['aligned']['n'],20)

    def test_mismatch_is_not_a_regrade(self):
        groups = self.results['groups']
        self.assertEqual((groups['screened']['n'],groups['rejected']['targets']['P']),(24,0))
        self.assertEqual(self.results['reverse']['panels'],{'main':5,'extra':7})
        sen = self.results['sensitivity']['main']
        self.assertEqual((sen['original']['correct'],sen['omitting_known_rebuttals']['correct']),(258,253))
        self.assertEqual(sen['original']['fp'],sen['omitting_known_rebuttals']['fp'])

    def test_bad_rows(self):
        for key,val in [('why','leak'),('passage_count',0),('skipped',True),('target','OP'),
                        ('groups',[]),('focus','x')]:
            rows = deepcopy(self.rows)
            r = next(x for x in rows if not x['skipped'])
            r[key]=val
            with self.assertRaises(ValueError):
                s.join(rows,*self.data)
        with self.assertRaises(ValueError):
            s.join(self.rows[:-1],*self.data)

    def test_character_offsets_and_review_checks(self):
        sentence = 'North transit reported 2,000 trips in 2015.'
        article = sentence+'\nThe agency actually counted 2000 passenger trips in 2015. '*25
        passages = t.extract(sentence,article)
        self.assertTrue(1<=len(passages)<=5)
        self.assertLessEqual(sum(len(r['quote']) for r in passages),1050)
        for r in passages:
            self.assertEqual(article[r['start']:r['end']],r['quote'])
        packet = [dict(id='H001',passages=passages)]
        self.assertEqual(t.parse(packet,['H001\tOSN\t1\t原文支持数量和年份'])['H001']['refs'],[1])
        for changed in ['H002\tOSN\t1','H001\tXSN\t1','H001\tOSN\t6','H001\tOSN\t11']:
            with self.assertRaises(ValueError):
                t.parse(packet,[changed+'\t原文支持数量和年份'])


if __name__=='__main__':
    unittest.main()
