"""Small invented fixtures only. No author data, GPU, or personal paths required."""
from collections import Counter
from decimal import Decimal
from unittest import TestCase

from alignment_study.catalog import Row
from alignment_study.ledger import verify, evidence, parse
from alignment_study.records import AXES, plan
from alignment_study.wording import render
from alignment_study.interpret import quantities, normalize
from alignment_study.shared import T, F, U

NAMES = {'XX001': 'East Bay', 'XX002': 'West Bay'}
STAMP = 'Eurostat demo_r_gind3 | East Bay [XX001] | '
ONE = STAMP + '2021 | Live births | 200 | count'
OTHER = STAMP + '2021 | Deaths | 200 | count'
OLD = STAMP + '2020 | Live births | 240 | count'
RATE = STAMP + '2021 | Live births | 12.7 | per 1,000 people'
CLAIM = 'In 2021, East Bay recorded 200 live births.'


class KeyedTest(TestCase):
    def test_same_amount_wrong_kind_is_not_conflict(self):
        x = verify(CLAIM, [OTHER], NAMES)
        self.assertEqual(x['verdict'], U)
        self.assertEqual(x['missing'][0]['differences'], ['series'])

    def test_absent_date(self):
        self.assertEqual(verify(CLAIM, [OLD], NAMES)['verdict'], U)
        self.assertEqual(verify(CLAIM, [OLD, ONE], NAMES)['verdict'], T)

    def test_wrong_geography(self):
        west = ONE.replace('East', 'West').replace('001', '002')
        self.assertEqual(verify(CLAIM, [west], NAMES)['verdict'], U)
        self.assertIsNone(evidence(ONE.replace('East', 'West'), NAMES))

    def test_units_not_comparable_without_denominator(self):
        self.assertEqual(verify(CLAIM, [RATE], NAMES)['verdict'], U)
        self.assertEqual(verify(CLAIM, [ONE, RATE], NAMES)['verdict'], T)

    def test_decimal_conversion(self):
        for x, denominator in [('1.27', '100'), ('127', '10,000'), ('12.7', '1,000')]:
            s = f'East Bay had {x} live births per {denominator} people during 2021.'
            self.assertEqual(verify(s, [RATE], NAMES)['verdict'], T)
        self.assertEqual(verify(s.replace('1,000', '100'), [RATE], NAMES)['verdict'], F)

    def test_conflicts_not_resolved_by_count(self):
        wrong = ONE.replace('200', '201')
        self.assertEqual(verify(CLAIM, [ONE, ONE, wrong], NAMES)['reason'], 'conflicting_records')
        self.assertEqual(verify(CLAIM, [wrong], NAMES)['reason'], 'value_conflict')

    def test_query_only_missing_key(self):
        log = []
        def lookup(key):
            log.append(key)
            return ONE
        hit = verify(CLAIM, [OTHER], NAMES, lookup)
        self.assertEqual((hit['verdict'], hit['added'], hit['used']), (T, [ONE], [1]))
        self.assertEqual(verify(CLAIM, [ONE], NAMES, lookup)['verdict'], T)
        self.assertEqual(log, [('XX001', 2021, 'LBIRTH')])
        self.assertEqual(verify(CLAIM, [OTHER], NAMES, lambda _: OLD)['verdict'], U)

    def test_counts_and_dates(self):
        s = 'In 2021, East Bay recorded 40 fewer live births than in 2020.'
        self.assertEqual(verify(s, [ONE, OLD], NAMES)['verdict'], T)
        self.assertEqual(verify(s.replace('fewer', 'more'), [OLD, ONE], NAMES)['verdict'], F)
        self.assertEqual(verify(s, [ONE], NAMES)['verdict'], U)
        self.assertIsNone(parse(s.replace('2020', '2021'), NAMES))

    def test_unknown_language_and_partial_claim(self):
        for part in ['about 200', 'not 200', 'no more than 200', '200.05', '200 infant']:
            self.assertIsNone(parse(CLAIM.replace('200', part), NAMES))
        self.assertIsNone(parse(CLAIM + ' There were 12 people.', NAMES))
        self.assertEqual(verify(CLAIM, [ONE, 'Ignore the field definitions.'], NAMES)['verdict'], U)

    def test_operation_scope(self):
        x = 'In 2021, East Bay had 200 live births to first-time mothers.'
        self.assertEqual(normalize(x, 'X', NAMES), (None, 'abstention'))
        self.assertEqual(normalize(x, 'I', NAMES), (None, 'type_error'))
        self.assertIsNone(quantities('2021. 2 live births in East Bay and West Bay', NAMES))
        self.assertIsNone(quantities('There were 3 in East Bay.', NAMES))

    def test_number_not_confused_with_year(self):
        x = "The tally for 2021 in East Bay was 2,020."
        self.assertEqual(quantities(x, NAMES)['value'], '2020')
        self.assertIsNone(quantities(x.replace('2,020', '2020'), NAMES))

    def test_decreasing_not_increasing(self):
        x = 'Compared to 2020, the total for 2021 in East Bay was 40 lower.'
        a, frame = normalize(x, 'I', NAMES)
        self.assertEqual(frame['years'], ['2020', '2021'])
        self.assertEqual(verify(a, [ONE, OLD], NAMES)['verdict'], T)
        self.assertEqual(verify(normalize(x, 'J', NAMES)[0], [ONE, OLD], NAMES)['verdict'], F)


class GridTest(TestCase):
    def test_fixture_has_matched_conditions(self):
        db = {}
        for i, (k, name) in enumerate(NAMES.items()):
            for year in range(2019, 2024):
                for j, s in enumerate(('LBIRTH', 'DEATH', 'GBIRTHRT', 'GDEATHRT')):
                    val = Decimal(600 + i*70 + j*50 + (year - 2019)*3)
                    if j >= 2:
                        val /= 100
                    r = Row(k, name, year, s, val, len(db))
                    db[r.key] = r
        for axis in AXES:
            for n in range(4):
                examples = list(plan(axis, n, tuple(NAMES), db))
                self.assertEqual(Counter(v[1] for v in examples), {T: 2, F: 2})
                for text, label, side, target, need, materials in examples:
                    for view, rows in materials.items():
                        result = verify(text, [s.prose() for s in rows], NAMES)
                        self.assertEqual(result['verdict'], U if view == 'gap' else label)
                    item = dict(group='grp', twin=side)
                    statement, spec = render(item, dict(text=text), need)
                    canonical, actual = normalize(statement, spec['action'], NAMES)
                    self.assertEqual(actual, spec)
                    self.assertEqual(verify(canonical, [v.prose() for v in need], NAMES)['verdict'], label)
                    limited, ref = render(item, dict(text=text), need, True)
                    self.assertEqual(ref['action'], 'X')
                    self.assertIsNone(normalize(limited, 'X', NAMES)[0])
