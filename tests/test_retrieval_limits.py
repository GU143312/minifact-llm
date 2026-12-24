"""Independent brute-force check of the descriptive upper bound, including ties."""
from itertools import combinations_with_replacement
import random
from unittest import TestCase

from direct_study.common import T, F, U
from retrieval_study.score_limits import ceiling


def brute_force(entries, caps):
    scores = sorted(set(r[2] for r in entries))
    cuts = [-float('inf'), *scores]
    feasible, n, allowed, binary, positives, negatives = [], 0, [], [], [], []
    for low, high in combinations_with_replacement(cuts, 2):
        n += 1
        tp = tn = fp = s = f = sx = mx = 0
        for y, d, score, extra in entries:
            pred = F if score <= low else T if score > high else d
            if extra:
                sx += pred == T
                mx += pred != F
            elif y == T:
                tp += pred == T
                fp += pred == F
            else:
                tn += pred == F
                s += pred == T
                f += pred != F
        allowed.append(tp+tn)
        if low == high:
            binary.append(tp+tn)
        if s <= caps[0] and sx <= caps[3] and mx <= caps[4]:
            if f <= caps[1]:
                positives.append(fp)
            if fp <= caps[2]:
                negatives.append(f)
            if f <= caps[1] and fp <= caps[2]:
                feasible.append(tp+tn)
    pairs = [(p[2], q[2]) for p in entries for q in entries
             if p[0] == T and q[0] == F and not q[3]]
    return dict(upper=max(allowed), binary_upper=max(binary), partitions=n,
                safe_upper=max(feasible, default=None), min_fp=min(positives, default=None),
                min_missed=min(negatives, default=None),
                pairs=len(pairs), concordance_twice=sum((p > q)+(p >= q) for p, q in pairs))


class TestPartitionBound(TestCase):
    def test_exhaustive_differential(self):
        rng = random.Random(461)
        for _ in range(144):
            data = [(y, rng.choice([T, F, U, None]), rng.choice([-.3, -.05, 0, .2, .9]), extra)
                    for y, extra in [(T, False), (F, False)]*4+[(F, True)]*3]
            caps = tuple(rng.randrange(4) for _ in range(5))
            expected = brute_force(data, caps)
            actual = ceiling(data, caps)
            self.assertEqual({k: actual[k] for k in expected}, expected)
            self.assertEqual(actual['extra'], 3)
            self.assertEqual(actual['n'], 8)

    def test_tie_can_only_be_separated_by_the_direct_judge(self):
        r = ceiling([(T, T, 0., False), (F, F, 0., False)], [0]*5)
        self.assertEqual((r['upper'], r['binary_upper'], r['safe_upper']), (2, 1, 2))
        self.assertEqual(r['concordance_twice'], r['pairs'])
        r = ceiling([(T, U, 0., False), (F, U, 0., False)], [0]*5)
        self.assertEqual((r['upper'], r['safe_upper']), (1, None))
        self.assertEqual((r['min_fp'], r['min_missed']), (1, 1))

    def test_extra_negatives_can_make_a_shared_cut_infeasible(self):
        data = [(T, U, 1., False), (F, U, 0., False)]
        self.assertEqual(ceiling(data, [0]*5)['safe_upper'], 2)
        self.assertIsNone(ceiling(data+[(F, U, 2., True)], [0]*5)['safe_upper'])

    def test_missing_or_corrupt_values(self):
        for row in [(T, U, 1., True), (T, U, float('nan'), False), (T, 'X', 0, False)]:
            with self.assertRaises(ValueError):
                ceiling([(F, U, 1., False), row], [0]*5)

    def test_actual_upper_bounds_by_reclassifying_all_partitions(self):
        """Check the prefix-sum algorithm with raw, pointwise comparisons in short batches."""
        import numpy as np
        from direct_study.common import read
        from retrieval_study import coverage, outcomes
        from retrieval_study.core import OUT
        panels = coverage.separate(outcomes.public())
        reports = read(OUT/'score_limits.json')
        encoding = {T: 1, F: -1, U: 0, None: 9}
        count = 0
        for panel in ('main', 'binary'):
            for key, result in reports[panel].items():
                method = 'P' if key == 'dual' else key
                seq = panels[panel] + (panels['extra'] if key == 'dual' and panel == 'main' else [])
                length = len(panels[panel])
                t = np.array([encoding[v['truth']] for v in panels[panel]])
                z = np.array([v['values'][method]['score'] for v in seq])
                d = np.array([encoding[v['pred']['D'+method]] for v in seq])
                level = np.unique(np.concatenate(([-np.inf], z)))
                first, second = np.triu_indices(len(level))
                count += len(first)
                self.assertEqual(len(first), result['partitions'])
                cap_false, cap_missed, cap_fp, extra_false, extra_missed = result['caps']
                samples = []
                for i in range(0, len(first), 512):
                    ii, jj = first[i:i+512], second[i:i+512]
                    p = np.where(z <= level[ii, None], -1, np.where(z > level[jj, None], 1, d))
                    main, extra = p[:, :length], p[:, length:]
                    s = ((main == 1) & (t == -1)).sum(1)
                    m = ((main != -1) & (t == -1)).sum(1)
                    fp = ((main == -1) & (t == 1)).sum(1)
                    feasible = ((s <= cap_false) & ((extra == 1).sum(1) <= extra_false)
                                & ((extra != -1).sum(1) <= extra_missed))
                    hit = (main == t).sum(1)
                    samples.append([int(hit.max()), int(hit[ii == jj].max(initial=-1)),
                                    int(fp[feasible & (m <= cap_missed)].min(initial=length+1)),
                                    int(m[feasible & (fp <= cap_fp)].min(initial=length+1)),
                                    int(hit[feasible & (fp <= cap_fp) & (m <= cap_missed)].max(initial=-1))])
                expected = [fn(values) for fn, values in zip((max, max, min, min, max), zip(*samples))]
                fields = ('upper', 'binary_upper', 'min_fp', 'min_missed', 'safe_upper')
                self.assertEqual([result[a] for a in fields],
                                 [n if 0 <= n <= length else None for n in expected])
        self.assertEqual(count, 1113582)
