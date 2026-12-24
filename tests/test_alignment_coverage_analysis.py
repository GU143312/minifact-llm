"""Scoring invariants for the new locations. No private data or model calls."""
from unittest import TestCase

from alignment_study import coverage_analysis as ca
from alignment_study.shared import T, F, U


def block(number):
    op = 'ABCDEFGHIJKL'[number%12]
    opposite = dict(I='J',J='I',K='L',L='K').get(op,op)
    group = f'group-{number}'
    data = []
    for family,truth,wanted in [('plain',T,op), ('plain',F,opposite), ('narrow',U,'X'),
                                ('whole',T,op), ('rewrite',T,op), ('rewrite',F,opposite)]:
        row = dict(id=f'{group}-{family}-{truth}',group=group,pair=group,family=family,
                   style=number//12,truth=truth,wanted=wanted,
                   exact=dict.fromkeys(ca.READERS,wanted!='X'),
                   choice=dict.fromkeys(ca.READERS,wanted),main=dict.fromkeys(ca.METHODS,truth))
        if family=='plain':
            row['gap'] = dict.fromkeys(ca.METHODS,U)
        data.append(row)
    return data


def fixture():
    return [row for i in range(84) for row in block(i)]


class CoverageAggregationTests(TestCase):
    def test_physical_input_and_group_counts(self):
        rows = fixture()
        self.assertEqual(ca.validate(rows,'fresh'),84)
        self.assertEqual(len(rows)+sum('gap' in row for row in rows),672)
        c = ca.cases(rows,'both')
        self.assertEqual([c[k] for k in ('two','five','five_exact','eight','eight_exact')],[84]*5)
        self.assertEqual([c[k]['n'] for k in ('plain','rewrite','gap','whole','narrow')],[168,168,168,84,84])
        self.assertNotIn('eight_exact',ca.cases(rows,'D'))

    def test_single_bad_rewording_only_affects_eight(self):
        rows = block(2)
        rows[-1]['main']['both'] = U
        scores = ca.cases(rows,'both')
        self.assertEqual((scores['two'],scores['five'],scores['eight']),(1,1,0))
        self.assertEqual((scores['rewrite']['strict'],scores['rewrite']['missed']),(0,1))

    def test_declaring_subgroup_true_is_not_an_ordinary_false_approval(self):
        rows = block(5)
        rows[2]['main']['both'] = T
        rows[2]['choice']['both'] = 'A'
        c = ca.cases(rows,'both')
        self.assertEqual((c['two'],c['five'],c['eight'],c['plain']['strict']),(1,0,0,0))
        self.assertEqual((c['narrow']['retained'],c['narrow']['u_to_true'],c['narrow']['passed_wrong']),(0,1,1))

    def test_missing_row_and_accidental_correctness(self):
        rows = block(8)+block(0)
        rows[0]['gap']['split'] = F
        rows[-1]['exact']['split'] = False
        c = ca.cases(rows,'split')
        self.assertEqual((c['gap']['retained'],c['five'],c['eight'],c['eight_exact']),(3,1,1,0))
        self.assertEqual(c['rewrite']['accidental'],1)

    def test_corrupt_join_or_partial_block(self):
        for idx,field,value in [(0,'id',block(0)[1]['id']), (3,'pair','group-1'),
                                (1,'family','rewrite'), (4,'style',1), (3,'wanted','X')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                data = fixture()
                data[idx][field] = value
                ca.validate(data,'fresh')

    def test_direction_can_only_change_the_reference(self):
        rows = fixture()
        for r in rows[48:54]:
            if r['truth']!=U:
                for method in ('unchecked','scope'):
                    r['choice'][method] = 'J' if r['wanted']=='I' else 'I'
                    r['exact'][method] = False
        self.assertEqual(ca.validate(rows,'fresh'),84)
        rows[48]['choice']['unchecked'] = 'K'
        with self.assertRaises(ValueError):
            ca.validate(rows,'fresh')

    def test_reject_style_imbalance_or_inconsistent_actual_lookups(self):
        a = fixture()
        for r in a[:6]:
            r['style'] = 1
        with self.assertRaises(ValueError):
            ca.validate(a,'fresh')
        a = fixture()
        a[0]['main']['both'] = F
        with self.assertRaises(ValueError):
            ca.validate(a,'fresh')
        a = fixture()
        a[1]['gap']['rules'] = T
        with self.assertRaises(ValueError):
            ca.validate(a,'fresh')

    def test_replay_keeps_one_five_part_measure(self):
        rows = [r for n in range(144) for r in block(n)[:3]]
        self.assertEqual(ca.validate(rows,'slots'),144)
        c = ca.cases(rows,'rules')
        self.assertEqual(c['five'],144)
        self.assertNotIn('eight',c)
        with self.assertRaises(ValueError):
            ca.validate(rows,'fresh')

    def test_last_check_handles_neutral_words_without_rewriting_the_input(self):
        from alignment_study.coverage_trace import residue
        from alignment_study.coverage import inspect
        names = {'AA':'West Ridge'}
        plain = 'In 2022, West Ridge had 42 more deaths than in 2021.'
        other = 'West Ridge recorded 42 more deaths in 2022 than it did in 2021.'
        whole = 'For the region in its entirety, '+plain
        self.assertEqual(residue(plain,names),())
        self.assertEqual(residue(other,names),('it','did'))
        self.assertEqual(residue(whole,names),('entirety',))
        self.assertIsNone(inspect(other,names))
        self.assertEqual(inspect(plain,names),'K')
