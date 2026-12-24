"""Compare exact pivot bounds with a full ordering sweep and small brute-force examples."""
from fractions import Fraction
from itertools import combinations, product
from unittest import TestCase

from alignment_study import score_bounds as b
from alignment_study.shared import T, F, OUT, read


def cases(points):
    return [dict(scores=(float(a),float(c)),truth=label,extra=False) for a,c,label in points]


def try_all(data):
    points = [tuple(map(Fraction, e['scores'])) for e in data]
    events = sorted({(x-a)/(c-y) for (x,y), (a,c) in combinations(points,2) if y!=c} | {Fraction(0)})
    # Both ties and one exact interior point per interval.
    sample = [*events,events[0]-1,events[-1]+1] + [(x+y)/2 for x,y in zip(events,events[1:])]
    positive, both = set(), set()
    for slope,sign in product(sample, (1,-1)):
        values = [sign*(x+slope*y) for x,y in points]
        for threshold in [min(values)-1,*values]:
            hit = [r['truth'] for r,z in zip(data,values,strict=True) if z<=threshold]
            point = (hit.count(T),hit.count(F))
            both.add(point)
            if sign==1 and slope>=0:
                positive.add(point)
    return positive,both


class ThresholdTests(TestCase):
    def test_crossings_ties_and_duplicates(self):
        for points in [[(1,1,T),(1,1,F)], [(2,3,F),(3,2,T),(1,4,F),(1,3,T),(2,3,T)],
                       [(1,0,T),(1,0,F),(1,2,F),(1,3,T)], [(1,1,T),(2,1,F),(3,1,F)],
                       [(5,1,F),(2,3,T),(4,-8,F),(-1,-2,F),(8,3,T)],
                       [(0.3,1,T),(0.30000000000000004,1,F),(2.2,0.7,F),(1.1,0.1,T)]]:
            data = cases(points)
            self.assertEqual(b.affine(data),try_all(data))

    def test_unseparable_bins_and_abstention(self):
        rows = cases([(1,1,T),(1,1,F),(1,2,F),(3,2,T)])
        rows.append(dict(scores=(1,0),truth=F,extra=True))
        self.assertEqual(list(b.counts(rows,0)),[(0,0,0),(1,2,1),(2,2,1)])
        self.assertEqual(b.limits({(0,0),(1,2),(2,2)},2,2,0,1),
                         dict(best_correct=3,minimum_fp=1,minimum_missed=2,possible_risk_pair=False))

    def test_full_sweep_of_published_pairs(self):
        # These particular paired scores have distinct coefficients and pair crossings.
        # Start at negative infinity. Only one prefix changes per adjacent transposition.
        pairs = read(b.EXPORTED)
        rows = [dict(r,scores=pairs[r['id']]) for r in read(OUT/'decisions/claims_test.json') if not r['extra']]
        points = [tuple(map(Fraction,r['scores'])) for r in rows]
        slopes = {}
        for i,j in combinations(range(len(points)),2):
            x,y = points[i]
            a,c = points[j]
            self.assertNotEqual(y,c)
            self.assertNotEqual(x,a)
            event = (x-a)/(c-y)
            self.assertNotIn(event,slopes)
            slopes[event] = (i,j)
        self.assertEqual(len(slopes),46056)
        self.assertEqual(sum(v>0 for v in slopes),2728)
        seq = sorted(range(len(points)),key=lambda i:-points[i][1])
        prefix = [0]
        for i in seq:
            prefix.append(prefix[-1]+int(rows[i]['truth']==T))
        all_options = {(t,n-t) for n,t in enumerate(prefix)}
        positive = set()
        for event,(i,j) in sorted(slopes.items()):
            if event>0 and not positive:
                positive.update((t,n-t) for n,t in enumerate(prefix))
            a,c = sorted((seq.index(i),seq.index(j)))
            self.assertEqual(a+1,c)
            seq[a],seq[c] = seq[c],seq[a]
            prefix[c] = prefix[a]+int(rows[seq[a]]['truth']==T)
            hit = (prefix[c],c-prefix[c])
            all_options.add(hit)
            if event>0:
                positive.add(hit)
        self.assertEqual(seq,sorted(range(len(points)),key=lambda i:points[i][1]))
        all_options |= {(152-t,152-f) for t,f in all_options}
        self.assertEqual(b.affine(rows),(positive,all_options))
