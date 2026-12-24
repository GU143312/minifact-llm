"""Invented numerical examples with a made-up bulletin and small audit fixtures."""
import unittest

from alignment_study import bulletin_reader as r
from alignment_study.shared import T, F, U, packet


class BulletinReader(unittest.TestCase):
    def setUp(self):
        self.items = []
        for period, count, rate in [('January 2023', 4500, 7.1), ('December 2022', 4300, 7.1),
                                     ('January 2022', 4700, 7.2)]:
            self.items.append(f'Unemployment report for January 2023. Seasonally adjusted data for {period}.\n'
                              f'EU | total persons (thousands): {count} | total rate (%): {rate} | '
                              f'female rate (%): {rate} | male rate (%): 6.3\n'
                              f'euro area | total persons (thousands): {count-500} | total rate (%): 8.2')

    def check(self, text, evidence=None):
        return r.evaluate(packet(text,self.items if evidence is None else evidence))

    def test_non_identical_quantities(self):
        x = ('Eurostat estimates that 4.5 million persons in the EU, of whom 4 million in the euro area, '
             'were unemployed in January 2023.')
        self.assertEqual(self.check(x)['B'], T)
        self.assertEqual(self.check(x.replace('4 million', '4,000 thousand'))['B'],T)
        changed = self.check(x.replace('4 million','4 thousand'))
        self.assertEqual((changed['B'], changed['first']), (F,T))
        self.assertEqual(self.check(x.replace('persons','young persons'))['B'],U)

    def test_conflict_does_not_follow_from_missing_row(self):
        x = ('Compared with December 2022, unemployment increased by 200 thousand in the EU '
             'and by 200 thousand in the euro area.')
        self.assertEqual(self.check(x)['B'], T)
        self.assertEqual(self.check(x.replace('December', 'January'))['B'], F)
        self.assertEqual(self.check(x.replace('increased', 'decreased'))['B'], F)
        self.assertEqual(self.check(x, self.items[::2])['B'], U)
        self.assertEqual(self.check(x, self.items+[self.items[0]])['B'], U)

    def test_two_comparisons_and_scope(self):
        x = ('The EU unemployment rate was 7.1% in January 2023, stable compared with December 2022 '
             'and down from 7.2% in January 2022.')
        self.assertEqual(len(self.check(x)['checks']),4)
        self.assertEqual(self.check(x)['B'], T)
        self.assertEqual(self.check(x.replace('7.2%', '7.3%'))['B'],F)
        self.assertEqual(self.check(x.replace('EU','euro area'))['B'],F)
        self.assertEqual(self.check(x.replace('down','up'))['B'],F)
        self.assertEqual(self.check(x.replace('rate','rate among graduates'))['B'],U)

    def test_carry_region_and_relative_month(self):
        x = ('In January 2023, the unemployment rate for women was 7.1% in the EU, '
             'stable compared with December 2022, and the unemployment rate for men was 6.3%, '
             'also stable compared with the previous month.')
        y = self.check(x)
        self.assertEqual(y['B'], T)
        self.assertEqual(y['checks'][-1]['before'],'December 2022')
        self.assertEqual(y['checks'][-1]['region'],'EU')
        self.assertEqual(self.check(x.replace('7.1%', '6.3%'))['B'], F)

    def test_cannot_ignore_unrecognized_clause(self):
        x = 'The EU unemployment rate was 7.1% in January 2023 and jobs rose by 50%.'
        self.assertFalse(self.check(x)['parsed'])
        self.assertEqual(self.check(x)['B'], U)

    def test_shared_predicate_applies_twice(self):
        x = ('In the EU, the unemployment rate for women was 7.1% and the unemployment rate for '
             'men was 6.3%, both stable compared with the previous month.')
        self.assertEqual([c['series'] for c in self.check(x)['checks']], ['women','men','women','men'])
        self.assertEqual(self.check(x)['B'],T)
        self.assertEqual(self.check(x.replace('6.3%', '6.4%'))['B'], F)


class IssuedData(unittest.TestCase):
    def test_html_cells_reassembled_independently(self):
        from alignment_study.bulletin_audit import Tables
        doc = Tables()
        doc.feed('<table><tr><th>North</th><td>9&nbsp;<strong>120</strong></td></tr></table>')
        doc.close()
        self.assertEqual(doc.tables,[[['North','9 120']]])

    def test_mutation_is_exact_and_tracked(self):
        from alignment_study import bulletin as issue, bulletin_audit as audit
        x = 'The ratio of 21 adults to 52 youths.'
        y, boundaries = issue.edit(x, [(13,15,'100'), (26,28,'5')])
        before, after = audit.edit_trace(x,y,boundaries)
        self.assertEqual(before,['21','52'])
        self.assertEqual(after,['100','5'])
        with self.assertRaises(ValueError):
            audit.edit_trace(x,y.replace('ratio','count'),boundaries)

    def test_same_count_at_different_scales(self):
        from alignment_study import bulletin as issue, bulletin_audit as audit
        x = '3.014 million persons, of whom 2.367 million were in an area.'
        y, _ = issue.equivalent(x)
        self.assertIn('3,014 thousand',y)
        self.assertEqual(audit.volumes(x),audit.volumes(y))

    def test_unit_and_region_proofs_reject_equal_answers(self):
        from alignment_study import bulletin as issue, bulletin_audit as audit
        x = 'The EU rate was 3.1%.'
        y, edits = issue.edit(x,[(4,6,'euro area')])
        row = dict(edit='region', positions=edits)
        table = {(1,'EU',0):31,(1,'euro area',0):31}
        with self.assertRaises(ValueError):
            audit.proof(row,x,y,1,1,table)
        table[1,'EU',0]=32
        audit.proof(row,x,y,1,1,table)

    def test_paired_denominator_includes_failed_parses(self):
        from alignment_study import bulletin_analysis as summary
        def row(a,b,c,d):
            return dict(original={'B':a},changed={'B':b},incomplete={'B':c},changed_gap={'B':d})
        result = summary.paired([row(T,F,U,U),row(U,U,U,U),row(T,F,U,T),row(T,U,None,None)],'B')
        self.assertEqual(result,dict(n=4,both=2,gap_both=2,all_four=1,same=1))

    def test_does_not_fallback_when_evidence_is_missing(self):
        from alignment_study import bulletin_analysis as summary
        p = dict(B=U,first=U,presence=U,parsed=True)
        ref = dict(D=T,C=F)
        self.assertEqual(summary.summarize(p,ref)['route'],U)
        self.assertEqual(summary.summarize(dict(p,parsed=False),ref)['route'],T)

    def test_edits_are_character_ranges_not_whole_sentence(self):
        from alignment_study import bulletin_analysis as summary
        row = dict(point=dict(length=25, changed=[[2,4],[5,7]], positions=[[3,4],[4,7]]))
        data = summary.location(row)
        self.assertTrue(data['hit'])
        self.assertFalse(data['all_changed'])
        self.assertAlmostEqual(data['fraction'],4/25)

    def test_rejects_direction_made_impossible_by_edit(self):
        from alignment_study import bulletin as issue, bulletin_audit as audit
        x = 'A rate of 5.0%, up from 4.8% in May.'
        y,p = issue.edit(x,[(10,13,'4.7')])
        with self.assertRaises(ValueError):
            audit.proof(dict(edit='rate',positions=p),x,y,0,1,{})


if __name__ == '__main__':
    unittest.main()
