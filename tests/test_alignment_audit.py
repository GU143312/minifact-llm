"""Counterfactual and attribution checks, using artificial probabilities and no learned weights."""
import unittest
from unittest.mock import patch

from alignment_study.dashboard import moves, render
from alignment_study.interpret import normalize
from alignment_study.shared import F, T, U
from alignment_study import stats, viewer
from alignment_study.verifier import grid


class AuditTest(unittest.TestCase):
    def test_display_matches_risk_events(self):
        rows = [dict(truth=y, main=dict(D=old, K=new)) for y, old, new in
                [(T, T, F), (T, U, T), (F, F, U), (F, T, U), (F, U, T), (F, None, F)]]
        self.assertEqual(moves(rows, 'K'), [2, 2, [1, 1], [1, 1], [1, 0]])

    def test_no_text_execution(self):
        raw = render(dict(dummy='</script><script>alert(1)</script>'))
        self.assertNotIn(b'alert(1)</script>', raw)
        self.assertNotIn(b'__ALIGNMENT_DATA__', raw)

    def test_case_offsets(self):
        local = viewer.Reader()
        item = local.entry('Oak', ['Oak tree'], T, {'D': F, 'C': U, 'K': F}, 'K', 'test',
                           spans=[[0, 3, 'chosen']], mark=[[0, 1, 2]])
        self.assertEqual((item['truth'], item['d'], item['c']), ('T','F','U'))
        with self.assertRaises(Exception):
            local.entry('Oak', ['Oak tree'], T, {'D': F, 'C': U, 'K': F}, 'K', 'test', mark=[[0, 1, 20]])

    def test_diagnostic_counts(self):
        y = [dict(truth=x, main=dict(verify=k), review=dict(relation=a, reason='quotation', evidence=[1]),
                  point=dict(paragraph=0)) for x, k, a in [(F, F, F), (F, F, U), (T, U, T)]]
        res = stats.diag(y, ['verify'])
        self.assertEqual(res['with_support'], 2)
        self.assertEqual(res['compatible_citations'], 1)
        self.assertEqual(res['checks']['verify']['rejected_without_conflict'], 1)

    def test_story_level_coverage(self):
        rows = []
        for j in range(8):
            for i, y in enumerate([T, F, U]):
                rows.append(dict(id=str((j, i)), group=j, paired=i != 2, truth=y, main={'D': T, 'local': y},
                    mate=str((j, 0)) if i == 1 else None, article=j, collection='toy', tokens=80,
                    parts=1, fraction=1., number=False, overlap=False,
                    spans=[dict(kind=y, lo=0, hi=2, implicit=False, subtle=False)] if y != T else [],
                    local={'local': [dict(interval=[0, 8], top=[0,1], span=[0,2])]*2}))
        tab = stats.news(rows, ['D', 'local'], 'local')
        self.assertEqual(tab['main']['counts']['local']['correct'], 16)
        self.assertEqual(tab['all']['local']['correct'], 24)
        self.assertEqual(tab['twins']['both']['local'], 8)
        self.assertEqual(tab['positions']['local']['U']['tag'], 8)
        self.assertEqual(tab['all']['D']['u_to_true'], 8)

    def test_guarded_grid(self):
        ctx, dev = [], []
        for i, gold in enumerate([T, F, F]):
            evidence = [dict(side=gold, strength=.6, basis=.66, eligible=True)]
            ctx.append(dict(doc=i, D=U, score=1. if i == 0 else -1., adapt=0., anchors=evidence))
            dev.append(dict(doc=i, label=gold, extra=i == 2))
        base, results, winner = grid(ctx, dev)
        self.assertEqual(len(results['verify']), 138)
        self.assertEqual(winner['verify']['correct'], 2)
        self.assertEqual(winner['verify']['tier'], 0)

    def test_absent_dates_do_not_get_inserted(self):
        self.assertEqual(normalize('Three deaths in Home', 'B', {'XXX': 'Home'}), (None, 'ambiguous_operands'))
        self.assertEqual(normalize('In 2020, Home had 42 deaths', 'L', {'XXX': 'Home'}), (None, 'type_error'))

    def test_fail_closed_when_expected_pairs_missing(self):
        tiny = [dict(group='a', twin=0, truth=x) for x in (T,F)]
        with self.assertRaises(Exception):
            stats.record_group(tiny, ['D'])
