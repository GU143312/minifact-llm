"""Independently enumerate three-way rules on small groups, including abstaining rules."""
from itertools import product
from unittest import TestCase

from alignment_study import decision_bounds as bounds
from alignment_study.shared import T, F, U


def brute(groups, cap, extra):
    feasible = []
    for choices in product((T, F, U), repeat=len(groups)):
        fp = miss = add = 0
        for (t, f, m), vote in zip(groups, choices, strict=True):
            if vote == F:
                fp += t
            else:
                miss += f
                add += m
        if miss <= cap and (extra is None or add <= extra):
            feasible.append(fp)
    return min(feasible)


class DecisionTests(TestCase):
    def test_optimum_agrees_with_all_deterministic_rules(self):
        for groups in ([(3,0,0),(1,1,2),(1,2,1),(0,4,4),(2,2,2)],
                       [(3,2,1),(3,2,1),(2,0,3),(0,0,1)], [(4,0,0),(0,0,7)]):
            for cap, extra in product(range(6), (None,0,1,2,3,5)):
                self.assertEqual(bounds.min_alarms(groups, cap, extra), brute(groups, cap, extra))
                if extra is not None:
                    for weight in ((1,1,0),(4,3,1)):
                        limit = brute(groups, cap, extra)
                        self.assertFalse(bounds.weighted(groups,(limit,cap,extra),weight)['impossible'])

    def test_cannot_tell_main_and_supplement_apart(self):
        rows = [dict(truth=truth, extra=extra, main={'D':U}) for truth,extra in [(T,False),(F,False),(F,True)]]
        groups = bounds.frequencies(rows, ['D'])
        self.assertEqual(groups, [(1,1,1)])
        view = bounds.analysis(groups, (0,1,0))
        self.assertEqual(view['main_min_fp'],0)
        self.assertEqual(view['joint_min_fp'],1)
        self.assertTrue(view['violates_fp_joint'])
        self.assertEqual(view['best_correct'],1)

    def test_ignoring_risk_would_hide_infeasibility(self):
        view = bounds.analysis([(90,0,0), (10,10,0), (0,90,0)], (4,5,10))
        self.assertEqual(view['best_correct'],190)
        self.assertTrue(view['certificates'][0]['impossible'])
        self.assertEqual(view['main_min_fp'],10)

    def test_invalid_rows_rejected(self):
        for truth, vote, extra in [(T,U,True),(U,T,False),(F,None,False)]:
            with self.assertRaises(ValueError):
                bounds.frequencies([dict(truth=truth,extra=extra,main={'D':vote})], ['D'])



class PublishedBoundsTests(TestCase):
    def test_independent_inverse_count(self):
        # Inverse of the selection in min_alarms: choose groups to explicitly refute.
        # For each (false alarms, detections), bit j denotes j possible extra detections.
        published = bounds.read(bounds.RESULT)
        _, missing, more = published['risk_caps']
        for record in published['comparison'].values():
            hits = {(0, 0): 1}
            for t, f, e, count in record['multiplicities']:
                for _ in range(count):
                    # Refuting a wholly negative group always dominates for these objectives.
                    nxt = hits.copy() if t else {}
                    for (alarm, detected), bits in hits.items():
                        key = alarm+t, detected+f
                        nxt[key] = nxt.get(key, 0) | (bits << e)
                    hits = nxt
            self.assertEqual(max(152-a+n for a,n in hits), record['best_correct'])
            self.assertEqual(min(a for a,n in hits if n>=152-missing),record['main_min_fp'])
            self.assertEqual(min(a for (a,n),z in hits.items() if n>=152-missing and z>>(577-more)),
                             record['joint_min_fp'])
