"""Cross-check the two error populations without importing raw text or labels from the kits."""
from unittest import TestCase

from direct_study.common import F,T,read
from evidence_study import triage
from evidence_study.base import PUBLIC


class FocusTests(TestCase):
    def test_recompute(self):
        output = triage.assemble()
        self.assertEqual(output,read(triage.METRICS))
        self.assertEqual(output['human'],0)
        groups = output['groups']
        for cohort,role,counts,relation in (
            ('old','rejected',[14,7,12],[6,1,23,3]),
            ('new','rejected',[7,3,9],[1,0,14,4]),
            ('old','approved',[7,1,9],[0,7,9,1]),
            ('new','approved',[3,1,3],[0,0,7,0])
        ):
            with self.subTest(cohort=cohort,role=role):
                p = groups[cohort][role]
                self.assertEqual([p[k]['n'] for k in 'NUY'],counts)
                z = p['numeric']
                self.assertEqual(z['relation'],dict(zip('SRIA',relation)))
                self.assertEqual(z['n'],sum(counts))
                self.assertEqual(p['all']['n'],z['n']+p['other']['n'])
                for row in p.values():
                    self.assertEqual(row['n'],sum(row['relation'].values()))
                    self.assertEqual(row['n'],row['same_both']+row['d_correct']+row['D']['U']+row['D']['invalid'])
                    self.assertEqual(row['n'],sum(row['empty'].values()))
                    self.assertEqual(row['n'],sum(row['swap'].values()))
                    self.assertLessEqual(row['aligned_cited_correct'],row['aligned'])
                    self.assertEqual(cohort=='new','supplement' in row)
                    if cohort=='new':
                        extra = row['supplement']
                        self.assertLessEqual(extra['aligned_correct'],min(extra['correct'],extra['aligned']))
                        self.assertEqual(row['n'],sum(extra['outcomes'].values()))

    def test_error_ids(self):
        old = {r['case'] for r in read(PUBLIC/'diagnostic_cases.json')
               if (r['truth'],r['C']) in ((T,F),(F,T))}
        new = {r['case'] for r in read(PUBLIC/'news_cases.json') if r['panel']=='main'
               and (r['truth'],r['results']['C']) in ((T,F),(F,T))}
        errors = triage.frame()
        self.assertEqual(len(errors),270)
        self.assertEqual(old|new,set(errors))
        with self.assertRaises(ValueError):
            triage.summary(list(errors.values()),'old',T)
