"""Keep tasks distinct when exporting summary statistics."""
from unittest import TestCase
from alignment_study.summary import facts
from alignment_study.shared import T, F, U
from alignment_study.stats import table


class ExportTests(TestCase):
    @staticmethod
    def cohort(y, d, a):
        return dict(n=len(y), groups=1,counts=dict(D=table(y,d),a=table(y,a)))

    def test_abstention_and_error_denominators(self):
        group = self.cohort([T,T,F,F], [T,T,T,U], [U,F,T,None])
        row, = facts('group','task',group,['a'])
        self.assertEqual([row[k] for k in ['strict','missed','fp','abstain','invalid']], [1,2,1,1,1])
        self.assertEqual(row['accuracy_pct'],'0.0000')
        self.assertEqual(row['vs_D_pp'],'-50.0000')

    def test_no_accuracy_on_extra_negatives(self):
        g = self.cohort([F,F], [F,F], [F,T])
        for labels in g['counts'].values():
            del labels['correct']
        row, = facts('extra','task',g,['a'])
        self.assertFalse({'accuracy_pct','correct','fp','vs_D_pp'} & row.keys())
        self.assertEqual(row['strict'],1)

    def test_cannot_add_unknowns_to_primary(self):
        with self.assertRaises(ValueError):
            list(facts('a','b',self.cohort([U,F],[U,F],[F,U]),['a']))

    def test_audit_denominator_must_match(self):
        g = self.cohort([T,F], [T,F], [T,U])
        evidence = dict(n=1, adequate=0, relation={U:1})
        mismatch = dict(methods=dict(a=dict(t_to_t=evidence, f_to_f=evidence)))
        with self.assertRaises(ValueError):
            list(facts('a','b',g,['a'],mismatch))

    def test_archive_does_not_invent_a_baseline(self):
        from alignment_study.summary import archive_rows
        from alignment_study.ellipsis_analysis import SUMMARY
        from alignment_study.shared import read
        a,b = archive_rows('archive',read(SUMMARY)['archive'])
        self.assertEqual((a['correct'],b['correct'],b['n']),(92,106,110))
        self.assertNotIn('vs_D_pp',b)
        self.assertEqual(b['missed'],2)
