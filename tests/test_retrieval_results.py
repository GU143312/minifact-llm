"""Regression checks on sealed, text-free results. No model inference or data disk."""
from collections import Counter
from copy import deepcopy
import json
from unittest import TestCase

from direct_study.common import F, T, U, read
from retrieval_study import coverage, outcomes, ranges, signals, tables
from retrieval_study.core import OUT


class TestObservedComparisons(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = outcomes.public()
        cls.panels = coverage.separate(cls.rows)
        cls.stats = read(OUT/'metrics.json')

    def test_invalid_case_and_edited_threshold_fail(self):
        material = read(OUT/'materials.json')
        a = read(OUT/'predictions.json')
        keys = {v['id'] for v in read(OUT/'sources.json')}
        bad = a[:-1] + [a[0]]
        with self.assertRaises(ValueError):
            outcomes.join(material, bad, keys)
        point = deepcopy(a)
        z = point[0]['values']['P']
        z['C'] = T if z['C'] != T else F
        with self.assertRaises(ValueError):
            outcomes.join(material, point, keys)

    def test_regression_and_error_denominators(self):
        cohort = self.panels['main']+self.panels['extra']
        self.assertEqual(len(cohort), 700)
        for r in cohort:
            self.assertEqual([r['pred'][m+'O'] for m in 'DC'], [r['original'][m] for m in 'DC'])
        self.assertEqual(read(OUT/'execution.json')['repeat']['identical'], 700)
        self.assertEqual(read(OUT/'execution.json')['repeat']['max_abs_margin'], 0)
        for g in ('main', 'binary', 'extra'):
            seq = self.panels[g]
            for method, record in self.stats[g]['methods'].items():
                observed = Counter((v['truth'], v['pred'][method]) for v in seq)
                self.assertEqual(record['strict'], observed[F, T])
                self.assertEqual(record['missed'], sum(observed[F, y] for y in (T, U, None)))
                if g != 'extra':
                    self.assertEqual(record['fp'], observed[T, F])
                    self.assertEqual(record['correct'], observed[T, T]+observed[F, F])
                else:
                    self.assertNotIn('correct', record)
            self.assertFalse(self.stats[g]['both_bases_pass'])

    def test_selected_articles_and_errors(self):
        seq = self.panels['main']
        prior = [v for v in seq if v['truth'] == T and v['pred']['CP'] == F]
        added = [v for v in prior if v['pred']['CH'] != F]
        self.assertEqual(len(prior), 113)
        self.assertEqual(len(added), 37)
        self.assertEqual(sum(v['reading']['P']['relation'] == 'I' for v in prior), 109)
        self.assertEqual(sum(all(v['reading'][a]['relation'] == 'I' for a in 'HP') for v in added), 33)
        self.assertEqual(sum(v['pred']['DP'] == U for v in prior), 48)
        self.assertEqual(sum(v['truth'] == F and v['pred']['DP'] == U and v['pred']['CP'] == F
                             for v in seq), 67)

    def test_uncertain_and_empty_are_not_equivalent_to_refutation(self):
        binary = self.panels['binary']
        self.assertTrue(all(not v['chosen']['E'] for v in binary))
        no_docs = Counter(v['pred']['CE'] for v in binary if v['pred']['DE'] == U)
        self.assertEqual(no_docs, Counter({F: 295, T: 16, U: 63}))
        self.assertEqual(sum(v['pred']['CP'] == U for v in self.panels['nei']), 8)
        self.assertIn('气候 E · 真 | 191 | 11 | 138 | 42', tables.abstentions(self.panels))

    def test_upper_bound_round_trip_and_decision_union(self):
        fresh = ranges.score(self.rows)
        self.assertEqual(fresh, json.loads(json.dumps(fresh)))
        self.assertEqual(fresh, read(OUT/'ranges.json'))
        for g in ('main', 'binary', 'extra'):
            for key, group in fresh[g]['ranges'].items():
                for scope, data in group.items():
                    seq = self.panels[g]
                    choices = [{v['pred'][k] for k in data['keys']} for v in seq]
                    if g != 'extra':
                        self.assertEqual(data['any_right'],
                                         sum(v['truth'] in z for v, z in zip(seq, choices, strict=True)))
                    self.assertEqual(data['limits']['strict'], sum(
                        v['truth'] == F and z == {T} for v, z in zip(seq, choices, strict=True)))

    def test_larger_score_swaps_change_positive_errors(self):
        info = read(OUT/'signal_terms.json')
        report = signals.score(self.rows, info)
        self.assertEqual(report, read(OUT/'signals.json'))
        self.assertEqual(report['main']['fp']['cells'], dict(AA=82, AB=84, BA=108, BB=113))
        self.assertEqual(report['binary']['fp']['cells'], dict(AA=55, AB=60, BA=68, BB=68))
        first = next(iter(info['cases'].values()))
        first['P']['margin'][1] += 1.
        with self.assertRaises(ValueError):
            signals.score(self.rows, info)

    def test_evidence_substitution_and_order(self):
        from retrieval_study import crossed, mix, supplement
        dated, combos = supplement.opened()
        self.assertEqual((len(dated), len(combos)), (39, 347))
        self.assertEqual(len({x['case'] for x in dated+combos}), 386)
        stats = read(OUT/'crossed.json')['0']
        for m in 'DC':
            both = sum(v['pred'][m+'R1'] == v['truth'] and v['pred'][m+'N1'] == U for v in combos)
            matched = sum(all(v['pred'][m+k] == (U if k == 'NN' else v['truth']) for k in mix.ARMS)
                          for v in combos)
            complete = sum(all(v['pred'][m+k] == (U if k in {'N1', 'E', 'NN'} else v['truth'])
                               for k in crossed.PANELS) for v in combos)
            self.assertEqual((both, matched, complete), (79, 16, 9) if m == 'D' else (29, 10, 0))
            changed = sum(v['pred'][m+'RN'] != v['pred'][m+'NR'] for v in combos)
            self.assertEqual(changed, stats[m]['whole']['transitions']['RN-NR']['changed'])
        for v in combos:
            for k in crossed.PANELS:
                self.assertFalse(v['values'][k]['deferred'])

    def test_mask_and_dated_cards_have_unaltered_denominators(self):
        from retrieval_study import records, supplement
        all_cases, _ = supplement.opened()
        self.assertEqual(records.score(all_cases), read(OUT/'records.json'))
        seq = [v for v in all_cases if coverage.focus(v)]
        self.assertEqual(len(seq), 36)
        self.assertEqual([sum(v['pred']['C'+k] == v['truth'] for v in seq) for k in 'OXPZ'], [0, 24, 10, 19])
        self.assertEqual(sum(v['pred']['CX'] == v['truth'] and
                             v['record']['card']['grade'] in ('I', 'A') for v in seq), 18)
        self.assertEqual(sum(v['pred']['CX'] != v['pred']['CZ'] for v in seq), 11)
        self.assertEqual(sum(v['pred']['DX'] != v['pred']['DZ'] for v in seq), 15)

    def test_numeric_binding_is_sensitive_to_missing_context(self):
        from retrieval_study import binding_score, binding
        data = read(OUT/'binding_cases.json')
        groups = data['cases']
        self.assertEqual(len(groups), 19)
        self.assertEqual(binding_score.score(data), read(OUT/'binding.json'))
        for arm, expected in [('X', (70, 4)), ('AB', (75, 4)), ('BA', (73, 5))]:
            observed = Counter()
            for cases in groups.values():
                matching, mismatched = [], []
                for slot, y in binding.TRUTH.items():
                    point = cases[slot][arm]
                    if y == T:
                        matching.append(point['score'])
                    elif y == F:
                        mismatched.append(point['score'])
                    observed[y == U] += int(point['C'] == y)
                self.assertGreater(min(matching), max(mismatched))
            self.assertEqual((observed[False], observed[True]), expected)
        for slot in ('Ca', 'Cb'):
            case = groups['76e870'][slot]
            self.assertEqual((case['AB']['C'], case['BA']['C']), (T, F))
        self.assertEqual(sum(v[k]['AB']['C'] != v[k]['BA']['C'] for v in groups.values()
                             for k in ('Ca', 'Cb')), 18)

    def test_run_receipts_reject_unknown_or_reordered_inputs(self):
        from retrieval_study import receipts
        data = read(OUT/'receipts.json')
        summary = receipts.verify(data)
        self.assertTrue(summary['control_scores_equal'])
        self.assertEqual(summary['total_views'], 38304)
        self.assertEqual(summary['distinct_within_stages'], 9576)
        changed = deepcopy(data)
        del changed['chronology']['prepared/lock.json']
        with self.assertRaises(ValueError):
            receipts.verify(changed)
        altered = deepcopy(data)
        altered['chronology']['pairs/input/lock.json']['utc'] = data['chronology']['pairs/lock.json']['utc']
        with self.assertRaises(ValueError):
            receipts.verify(altered)
        data['policy']['upper'] += .01
        with self.assertRaises(ValueError):
            receipts.verify(data)
