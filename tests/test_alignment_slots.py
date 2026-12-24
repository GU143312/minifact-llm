"""No dataset, model or network access for the grammar and scoring checks."""
import unittest
from decimal import Decimal
from fractions import Fraction
from alignment_study import slots, slot_run, slot_reader, slot_analysis, interpret
from alignment_study.catalog import Row
from alignment_study.shared import T, F, U


def scores(desired, sizes):
    result = []
    for action, n in zip(desired, sizes, strict=True):
        row = [-4.] * n
        row[action] = -0.1
        result.extend([row, row[::-1]])
    return result


class ReaderTests(unittest.TestCase):
    def test_option_orders(self):
        names = slot_run.DIRECTORY
        for index in [0, 3]:
            sentence = slot_run.PROBES[index]
            prompts = slot_reader.questions(sentence, names)
            self.assertEqual(len(prompts), 6)
            self.assertEqual(prompts[-1][1], 'AB' if index else 'ABCD')
            for k, letter in enumerate(interpret.SYMBOLS[:-1]):
                if (k >= 8) != bool(index):
                    continue
                event = k%2 if k < 8 else int(k>=10)
                unit = (0, 2, 1, 3)[k//2] if k < 8 else k%2
                vectors = scores([0, event, unit], [2, 2, 2 if index else 4])
                readings = slot_reader.convert(sentence, vectors, names)
                self.assertEqual(set(r['choice'] for r in readings.values()), {letter})
                self.assertTrue(readings['split']['decoded'][0])

    def test_tie_only_abstains_when_relevant(self):
        text = slot_run.PROBES[0]
        s = scores([0, 0, 0], [2, 2, 4])
        s[1] = s[0][:]
        r = slot_reader.convert(text,s,slot_run.DIRECTORY)
        self.assertEqual([r[m]['choice'] for m in slot_reader.VARIANTS], ['X','A','X','A'])

    def test_skip_and_unchecked_differ(self):
        s = scores([1, 1, 0], [2, 2, 4])
        ans = slot_reader.convert(slot_run.PROBES[1], s, slot_run.DIRECTORY, [-1.]*13)
        self.assertEqual(ans['split']['decoded'][1], 'abstention')
        self.assertEqual(ans['unchecked']['choice'], 'B')
        self.assertEqual(ans['flat']['choice'], 'A')

    def test_unknown_location_and_extra_operand(self):
        for bad in ['Hometown recorded 753 deaths in 2023.',
                    'Grand Lake had 20 to 45 deaths during 2020.']:
            v = scores([0, 1, 0], [2, 2, 4])
            self.assertEqual(slot_reader.operation(bad, v, slot_run.DIRECTORY, 'split'), 'X')

    def test_date_order(self):
        v = scores([0, 1, 1], [2, 2, 2])
        ans = slot_reader.convert(slot_run.PROBES[4], v, slot_run.DIRECTORY)
        self.assertEqual(ans['split']['choice'],'L')
        self.assertIn('2021, Grand Lake recorded 50 fewer deaths than in 2023', ans['split']['decoded'][0])

    def test_higher_than_smaller(self):
        self.assertEqual(slot_reader.resolve([[-0.83,-0.91],[-1.,-0.3]],'split'), 0)
        self.assertEqual(slot_reader.resolve([[-0.83,-0.91],[-0.2,-0.8]],'split'), 1)


class DesignTests(unittest.TestCase):
    def test_twelve_cases_preserve_operands(self):
        for k in slots.OPERATIONS:
            s = 'LBIRTH' if k in 'AIJ' else 'DEATH' if k in 'BKL' else 'GDEATHRT' if k in 'DFH' else 'GBIRTHRT'
            cell = Row('CHECK', 'Grand Lake', 2023, s, Decimal('21'), 7)
            for layout in range(12):
                for restricted in (False,True):
                    line = slots.write(cell, 2020, k, Decimal('2021'), layout, restricted)
                    x = interpret.quantities(line,slot_run.DIRECTORY)
                    # 2,021 events must not become a year. Rates in the snapshot are much smaller.
                    if k in 'CDEFGH':
                        line = slots.write(cell,2020,k,Decimal('1.05'),layout,restricted)
                        x = interpret.quantities(line,slot_run.DIRECTORY)
                    self.assertEqual(x['years'], ['2023','2020'] if k in 'IJKL' else ['2023'])
                    self.assertEqual(x['value'], '1.05' if k in 'CDEFGH' else '2021')
                    self.assertEqual(any(t in line for t in slots.LIMITS),restricted)

    def test_check_direction_and_units(self):
        a = Row('CHECK', 'Grand Lake', 2023,'LBIRTH', Decimal(76), 12)
        b = Row('CHECK', 'Grand Lake', 2019,'LBIRTH', Decimal(133), 20)
        c = Row('CHECK', 'Grand Lake', 2023,'GBIRTHRT',Decimal('11.3'), 34)
        archive = {x.offset:(x.key,Fraction(x.value)) for x in (a,b,c)}
        frame = dict(action='J', years=['2023','2019'], value='57')
        slots.confirm(archive,[a,b],frame,T)
        frame['action'] = 'I'
        slots.confirm(archive,[a,b],frame,F)
        with self.assertRaises(ValueError):
            slots.confirm(archive,[a,b],frame,T)
        slots.confirm(archive,[c],dict(action='E',years=['2023'],value='1.13'),T)
        slots.confirm(archive,[c],dict(action='G',years=['2023'],value='1.13'),F)

    def test_five_decisions_and_accidental_verdict(self):
        rows = []
        for truth in [T,F,U]:
            rows.append(dict(truth=truth,group='a',pair='b',main=dict(split=truth),
                             gap=dict(split=U),choice=dict(split='X' if truth==U else 'B'),
                             search=dict(split=dict(vote=truth,n=1,correct_key=True)),exact=dict(split=truth==T)))
        good = slot_analysis.paired(rows,'split')
        self.assertEqual((good['both'],good['five'],good['all_five_exact']),(1,1,0))
        self.assertEqual((good['accidental'],good['grounded']),(1,1))
        rows[1]['gap']['split'] = F
        self.assertEqual(slot_analysis.paired(rows,'split')['five'],0)
        with self.assertRaises(ValueError):
            slot_analysis.paired(rows[:-1],'split')


if __name__ == '__main__':
    unittest.main()
