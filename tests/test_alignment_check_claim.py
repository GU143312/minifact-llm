"""Synthetic sources for offline checks of the local claim proof interface."""
from contextlib import ExitStack, redirect_stdout
from decimal import Decimal
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from alignment_study import check_claim as cc
from alignment_study.shared import T, F, U

DAY = '2026-02-03'
JAN = 2026 * 12


def mock_release():
    data, cells = {}, []
    for month in (JAN, JAN - 1, JAN - 12):
        for region in cc.source.REGIONS:
            for tag in range(6):
                value = Decimal(('6.2' if month == JAN else '6.1') if not tag else 12)
                if tag in (1, 3):
                    value = Decimal(2413 if region == 'EU' else 1401) + (month - JAN)
                data[month, region, tag] = value
                cells.append(dict(table=tag // 2 + 1, row=4, column=6, series=tag, area=region,
                                  when=cc.reader.label(month), printed=str(value)))
    return data, cells


class Proof(unittest.TestCase):
    def setUp(self):
        cx = ExitStack()
        self.addCleanup(cx.close)
        data = SimpleNamespace(names={'XX101': 'Town'}, index={})
        for year, field, value in [(2021, 'LBIRTH', '1010'), (2022, 'LBIRTH', '1000'),
                                   (2022, 'GBIRTHRT', '11.3')]:
            item = cc.catalog.Row('XX101', 'Town', year, field, Decimal(value), len(data.index))
            data.index[item.key] = item
        cx.enter_context(patch.object(cc, 'population_table', return_value=data))
        meta = dict(raw='digest', url='https://example.org/month', key='edition')
        cx.enter_context(patch.object(cc, 'editions', return_value={DAY: (JAN, meta)}))
        self.source = cx.enter_context(patch.object(cc, 'snapshot', return_value=b''))
        self.release = cx.enter_context(patch.object(cc, 'edition_table', return_value=mock_release()))

    def test_count_and_rate(self):
        value = cc.check('Town had 1.13 live births per 100 people in 2022.')
        self.assertEqual(value['verdict'], T)
        entry, = value['checks']
        self.assertEqual(entry['output_unit'], 'per 100 people')
        self.assertEqual(entry['records'][0]['value'], '11.3')
        self.assertEqual(entry['records'][0]['jsonstat_index'], 2)
        self.assertEqual(cc.check('Town had 1.13 live births per 1,000 people in 2022.')['verdict'], F)
        self.assertEqual(cc.check('Town had 1,000 live births in 2022.')['verdict'], T)

    def test_order_and_unsupported_scope(self):
        a = 'Town had 10 fewer live births in 2022 than in 2021.'
        self.assertEqual(cc.check(a)['verdict'], T)
        self.assertEqual(cc.check(a.replace('fewer', 'more'))['verdict'], F)
        for s in (a[:-1] + ' among first-time mothers.', 'Town did not have 1000 live births in 2022.',
                  'Town had about 1000 live births in 2022.', a+a, 'A' * 1201):
            self.assertEqual(cc.check(s)['reason'], 'outside_grammar')
        self.assertEqual(cc.check(a.replace('2021', '2020'))['reason'], 'missing_fields')

    def test_date_pin_and_missing_date(self):
        q = 'In January 2026, the EU unemployment rate was 6.2%.'
        for day in ('2026-01-31', '2026-02-30', '20260203', ''):
            self.assertEqual(cc.check(q, day)['reason'], 'unavailable_edition')
        self.source.assert_not_called()
        self.assertEqual(cc.check(q, DAY)['verdict'], T)
        self.assertEqual(cc.check(q)['verdict'], U)
        self.assertEqual(cc.check(q.replace('2026', '2021'), DAY)['reason'], 'missing_fields')
        self.assertEqual(cc.check(q[:-1] + ' in December 2025.', DAY)['reason'], 'ambiguous_period')

    def test_explicit_direction_and_location(self):
        q = 'In January 2026, the EU unemployment rate was 6.2%, up from 6.1% in the previous month.'
        hit = cc.check(q, DAY)
        self.assertEqual(hit['verdict'], T)
        d = hit['checks'][-1]
        self.assertEqual([c['period'] for c in d['records']], ['January 2026', 'December 2025'])
        self.assertEqual(d['records'][0]['address']['column'], 6)
        self.assertTrue(all(q[s['start_idx']:s['end_idx']] == s['quote'] for s in d['positions']))
        self.assertTrue(any(s['quote'] == 'up' for s in d['positions']))
        self.assertEqual(cc.check(q.replace('up', 'down'), DAY)['verdict'], F)
        self.assertEqual(cc.check(q.replace('January 2026', 'December 2025'), DAY)['verdict'], U)
        self.assertIn('上升', cc.display(hit))

    def test_second_count_and_unit(self):
        q = ('In January 2026, 2.413 million people were unemployed in the EU, '
             'of whom 1,401 thousand were in the euro area.')
        self.assertEqual(cc.check(q, DAY)['verdict'], T)
        changed = cc.check(q.replace('1,401 thousand', '1,401 million'), DAY)
        self.assertEqual([v['ok'] for v in changed['checks']], [True, False])
        self.assertEqual(changed['verdict'], F)
        self.assertEqual(cc.check(q[:-1] + ' in rural areas.', DAY)['verdict'], U)

    def test_inconsistent_source_does_not_pass(self):
        q = 'In January 2026, the EU unemployment rate was 6.2%.'
        self.release.return_value[1][0]['printed'] = '1'
        self.assertEqual(cc.check(q, DAY)['reason'], 'not_available')
        self.source.side_effect = FileNotFoundError('missing')
        self.assertEqual(cc.check(q, DAY)['verdict'], U)

    def test_interface(self):
        buf = StringIO()
        with redirect_stdout(buf):
            self.assertEqual(cc.main(['--json', 'Town had 1,000 live births in 2022.']), 0)
        self.assertEqual(json.loads(buf.getvalue())['verdict'], T)
        with redirect_stdout(StringIO()):
            self.assertEqual(cc.main(['--editions']), 0)


class Snapshot(unittest.TestCase):
    def test_changed_payload_is_never_read(self):
        with TemporaryDirectory() as d:
            path = Path(d) / 'current'
            path.write_bytes(b'original')
            digest = sha256(b'original').hexdigest()
            self.assertEqual(cc.snapshot(path, digest), b'original')
            path.write_bytes(b'replacement')
            with self.assertRaises(ValueError):
                cc.snapshot(path, digest)


if __name__ == '__main__':
    unittest.main()
