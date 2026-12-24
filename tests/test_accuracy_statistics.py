"""Check arithmetic independently of the model and of the historical scores."""
import itertools
import math
import unittest

from accuracy_study.capacity import ceiling
from accuracy_study.design import T, F, U
from accuracy_study.statistics import binomial_upper, clusters, exact_critical, paired, power_grid, selective


class AccuracyStatistics(unittest.TestCase):
    def test_new_and_saved_risk_not_hidden(self):
        y = [T, T, T, F, F, F, F]
        d = [T, F, U, F, T, U, T]
        c = [T, T, F, T, F, T, U]
        table = paired(y, d, c, list(range(len(y))))
        self.assertEqual((table['wins'], table['losses'], table['both_correct'],
                          table['both_incorrect'], table['net']), (2, 1, 1, 3, 1))
        for key, a, b in [('strict', 2, 2), ('missed', 1, 1), ('fp', 1, 1)]:
            r = table['risk_changes'][key]
            self.assertEqual((r['new'], r['removed'], r['net']), (a, b, 0))
        self.assertEqual(table['delta_ci95'], table['delta_ci95_per_row'])
        equal = paired(y, d, d, list(range(len(y))))
        self.assertEqual(equal['delta_ci95']['accuracy'], [0., 0.])
        self.assertEqual(equal['mcnemar_p_iid'], 1.)

    def test_compound_groups(self):
        rows = [{'evidence': [{'url': 'https://example.org/'+k} for k in keys]}
                for keys in ('a', 'b', 'ab', 'g')]
        groups = clusters(rows)
        self.assertEqual(len(set(groups[:3])), 1)
        self.assertNotEqual(groups[2], groups[3])
        y = [T, F, T, F]
        self.assertEqual(paired(y, y, [F]*4, groups)['groups'], 2)

    def test_selective_rejections_must_count_as_misses(self):
        s = selective([T, F, F, T], [T, F, T, U], [.8, .5, .8, None], {'10': .8})
        self.assertEqual(s['unfiltered']['kept'], 3)
        point = s['policy']['10']
        self.assertEqual((point['kept'], point['missed'], point['strict']), (2, 2, 1))
        self.assertEqual(point['retained_error'], .5)
        self.assertEqual(s['auroc'], .25)
        self.assertEqual(len(s['curve']), 2)
        empty = selective([T, F], [F, T], [None, None], {'10': None})
        self.assertIsNone(empty['auroc'])
        self.assertIsNone(empty['policy']['10'])
        self.assertEqual(empty['curve'], [])

    def test_exact_upper(self):
        self.assertAlmostEqual(binomial_upper(0, 10), 1-.05**.1)
        self.assertAlmostEqual(binomial_upper(1, 2), math.sqrt(.95))
        self.assertEqual(binomial_upper(10, 10), 1.)
        with self.assertRaises(ValueError):
            binomial_upper(1, 0)

    def test_conditional_critical_by_enumeration(self):
        cuts = exact_critical(80)
        self.assertEqual(list(cuts[:7]), [-1, -1, -1, -1, -1, -1, 0])
        for n in range(81):
            for k in range(n//2+1):
                reject = 40*sum(math.comb(n, j) for j in range(k+1)) <= 2**n
                self.assertEqual(reject, k <= cuts[n])

    def test_exact_sizing_at_minimum_discordance(self):
        r = power_grid(.05, exact_critical(500), 20, draws=25000)
        self.assertEqual(r['n_grid'], 160)
        true_value = 1 - sum(math.comb(20, k)*.05**k*.95**(20-k) for k in range(6))
        self.assertAlmostEqual(r['power_at_capacity'], true_value)
        self.assertAlmostEqual(r['exact_power'], r['mc_power'], delta=.012)
        self.assertLess(r['previous_grid_power'], .8)
        self.assertEqual(r['extra_needed'], 140)
        with self.assertRaises(ValueError):
            power_grid(.03, exact_critical(200), 20)

    def test_balanced_ceiling(self):
        items = [('Supported', 'abc', 'a'), ('Supported', 'xyz', 'a'),
                 ('Refuted', 'xyz', 'b'), ('Refuted', 'foo', 'c')]
        self.assertEqual(ceiling(items)['balanced_upper'], 2)
        self.assertEqual(ceiling([])['balanced_upper'], 0)
