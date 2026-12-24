"""Small control examples independent of any private article text."""
from itertools import permutations
import unittest

import numpy as np

from alignment_study import context as c, context_analysis as a, context_check as b
from alignment_study.shared import T, F, U, packet


class TopicAssignment(unittest.TestCase):
    def test_known_optimum_for_non_greedy_instance(self):
        matrix = [[10,2,8], [1,6,9], [2,3,7]]
        self.assertEqual(c.permutation(matrix), [1,0,2])

    def test_optimum_matches_exhaustive_search(self):
        rng = np.random.default_rng(50)
        for n in range(1, 8):
            for _ in range(11):
                mat = rng.integers(-5, 6, size=(n, n))
                def value(p):
                    return sum(mat[i,j] for i,j in enumerate(p))
                result = c.permutation(mat)
                self.assertEqual(value(result), min(map(value, permutations(range(n)))))
                self.assertEqual(sorted(result), list(range(n)))

    def test_square_only(self):
        for matrix in ([], [[1],[2]]):
            with self.assertRaises(ValueError):
                c.permutation(matrix)

    def test_assignment_preserves_every_bundle_once(self):
        docs = [packet('Milton station', ['Milton', 'The station.']),
                packet('Milton gardens', ['Lighthouse']), packet('Lighthouse', ['The gardens and station'])]
        order = c.match(docs)
        self.assertEqual([j for j,n in order], [2, 0, 1])
        self.assertTrue(all(n for j,n in order))

    def test_repeated_terms_cannot_force_self_assignment(self):
        docs = [packet('A small museum', ['A small museum'])] * 4
        result = c.match(docs)
        self.assertTrue(all(i != j for i,(j,n) in enumerate(result)))
        self.assertEqual(sorted(j for j,n in result), list(range(len(docs))))
        with self.assertRaises(ValueError):
            c.match(docs[:1])


class OneSide(unittest.TestCase):
    def test_terms_and_ties(self):
        vocabulary = b.vocabulary(['Oxen and 40 geese', 'OXEN and 40 ducks'])
        self.assertEqual(list(vocabulary), ['40','and','oxen'])
        mat = b.vectorize(['Ducks', '40 and and'], vocabulary)
        self.assertEqual(float(mat[0].sum()), 0.)
        self.assertAlmostEqual(float(np.linalg.norm(mat[1])), 1.)
        self.assertGreater(mat[1,1], mat[1,0])

    def test_no_test_vocabulary(self):
        docs = [packet('Bird', ['Fish'])] * 2
        other = [packet('Fish', ['Bird'])] * 4
        for k in b.SIMPLE[:2]:
            x,y,_ = b.features(docs, other, k)
            np.testing.assert_array_equal(x, np.ones((2,1)))
            np.testing.assert_array_equal(y, np.zeros((4,1)))

    def test_input_ablation(self):
        docs = [packet('Bird', ['Fish']),packet('Bird', ['Goat']),
                packet('Fish', ['Goat']),packet('Fish', ['Fish'])]
        x,y,_ = b.features(docs,docs,b.SIMPLE[0])
        np.testing.assert_array_equal(x[0],y[1])
        self.assertFalse(np.array_equal(x[0],y[3]))
        x,y,_ = b.features(docs,docs,b.SIMPLE[1])
        np.testing.assert_array_equal(x[0],y[3])
        self.assertFalse(np.array_equal(x[0],y[1]))
        shape = [b.shape(d) for d in docs]
        self.assertEqual(len(set(map(tuple,shape))), 1)
        self.assertNotEqual(b.shape(packet('Bird',['Fish','Goat'])),shape[0])


class ControlCounts(unittest.TestCase):
    def test_no_credit_for_invalid_or_abstaining(self):
        def sample(label,before,after):
            return dict(truth=label,main={'C':before},near={'C':after})
        rows = [sample(T,T,T),sample(F,T,F),sample(F,U,U),sample(T,F,U),sample(T,None,T),
                sample(F,None,None)]
        data = a.stability(rows, 'C', 'near')
        self.assertEqual([data[k] for k in ('same','initial_decisions','same_decision','reversed',
            'lost','gained','coincident_true','previously_correct_unchanged')], [3,3,1,1,1,1,2,1])
        self.assertEqual(data['transitions']['invalid']['invalid'], 1)

    def test_matching_uncertainty_resamples_both_members(self):
        data = [dict(group=i, truth=y, main=dict.fromkeys(b.SIMPLE, T)) for i in range(8) for y in (T,F)]
        self.assertTrue(all(d == dict(delta=0., ci95=[0.,0.]) for d in a.interval(data).values()))
        with self.assertRaises(ValueError):
            a.interval(data[1:])

    def test_unknown_verdict_rejected(self):
        with self.assertRaises(ValueError):
            a.stability([dict(truth=F, main={'D':T}, near={'D':'maybe'})], 'D', 'near')


if __name__ == '__main__':
    unittest.main()
