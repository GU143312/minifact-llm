"""Old parser remains intact. Examples are independent of published cases and values."""
from unittest import TestCase
from alignment_study import bulletin_reader as b, ellipsis as e
from alignment_study.shared import T, F, U


def month(name, eu, area, one, two):
    content = [f'Unemployment report for May 2025. Seasonally adjusted data for {name}.']
    for region, rate, count in [('EU',eu,one),('euro area',area,two)]:
        content.append(f'{region} | total rate (%): {rate} | total persons (thousands): {count}')
    return dict(answer='\n'.join(content))


REPORT = [month('May 2025',5,8,200,101), month('April 2025',4,8,203,104),
          month('May 2024',4,8,202,101)]
EU = 'The EU unemployment rate was 5% in May 2025, up from 4% in April 2025'
EA = 'In May 2025, the euro area seasonally-adjusted unemployment rate was 8%, '
DELTA = 'Compared with April 2025, unemployment decreased by 3 thousand both in the EU and in the euro area.'


def result(text, refs=REPORT):
    return e.evaluate(dict(text=text,evidence=refs))


class ExtensionTests(TestCase):
    def test_original_verdict_not_overwritten(self):
        for region in ['EU','euro area']:
            text = f'In May 2025, the {region} unemployment rate was 5%.'
            self.assertEqual(result(text), b.evaluate(dict(text=text, evidence=REPORT)))

    def test_one_rate_two_references(self):
        for join in (' and in ', ' as well as in '):
            text = EU+join+'May 2024.'
            ans = result(text)
            self.assertEqual(ans['B'],T)
            self.assertEqual([t['operation'] for t in ans['checks']],
                             ['level','level','direction','level','direction'])
            bits = [text[i:j] for i,j in ans['checks'][3]['positions']]
            self.assertIn('4', bits)
            self.assertIn('May 2024', bits)
            self.assertNotIn('April 2025', bits)
            self.assertEqual(result(text, REPORT[:2])['B'], U)
            refs = REPORT[:2]+[month('May 2024',3,8,202,101)]
            self.assertEqual([t['ok'] for t in result(text,refs)['checks']],[True,True,True,False,True])
            self.assertEqual(result(text,refs)['B'], F)

    def test_no_new_value_assumed_for_stability(self):
        text = EA+'stable compared with April 2025 as well as with May 2024.'
        self.assertEqual(result(text)['B'],T)
        self.assertEqual(result(text,REPORT[:2])['B'],U)
        self.assertEqual(result(text,REPORT[:2]+[month('May 2024',4,7,202,101)])['B'], F)
        self.assertEqual(result(text.replace('stable','down'))['B'],U)

    def test_original_offset_survives_missing_article(self):
        text = EA+'stable compared with previous month and up from 7% in May 2024.'
        report = result(text)
        self.assertEqual(report['B'],F)
        parts = [[text[i:j] for i,j in v['positions']] for v in report['checks']]
        self.assertIn('previous month',parts[1])
        self.assertIn('May 2024',parts[2])
        self.assertIn('7',parts[2])
        self.assertIn('up',parts[-1])

    def test_shared_quantity_is_checked_twice(self):
        self.assertEqual(result(DELTA)['B'], T)
        self.assertEqual(result(DELTA.replace('both in the EU and','in the EU as well as'))['B'], T)
        self.assertEqual(result(DELTA.replace('thousand','million'))['B'],F)
        refs = [REPORT[0],month('April 2025',4,8,203,101)]
        checks = result(DELTA,refs)['checks']
        self.assertEqual([v['ok'] for v in checks],[True,False])
        self.assertEqual(result(DELTA,REPORT[:1])['B'],U)

    def test_zero_on_only_one_side(self):
        text = ('Compared with May 2024, unemployment decreased by 2 thousand in the EU, '
                'while it remained unchanged in the euro area.')
        self.assertEqual(result(text)['B'], T)
        self.assertEqual(result(text.replace('May 2024','April 2025'))['B'],F)
        self.assertEqual(result('Compared with May 2024, unemployment remained unchanged in the euro area '
                                'and decreased by 2 thousand in the EU.')['B'], T)

    def test_unknown_scope_duplicate_region_and_dates(self):
        for text in [DELTA[:-1]+' for households only.', DELTA.replace('euro area','EU'),
                     DELTA.replace('decreased','did not decrease'), DELTA.replace('3 thousand','0 thousand'),
                     DELTA.replace('thousand','million households'), EU+' as well as in April 2025.',
                     EU+' as well as in May 2025.', EU+' as well as in May 2026.',
                     EU+' as well as with May 2024.', EU+' as well as in May 2024. Also true.']:
            self.assertFalse(result(text)['parsed'], text)
            self.assertEqual(result(text)['B'], U)
