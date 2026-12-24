"""Sanity checks for the meaning of votes, abstention and an isolated reading."""
from copy import deepcopy
from itertools import product
import unittest

from direct_study.common import F, T, U, read
from retrieval_study import coverage, pair_read, references
from retrieval_study.core import OUT


class TestEvidenceVoting(unittest.TestCase):
    def test_split_vote_is_not_an_explicit_neutral_vote(self):
        n = 'NOT_ENOUGH_INFO'
        self.assertEqual(references.tally(['REFUTES', 'SUPPORTS', None, None, None]), (n, [0, 2]))
        self.assertEqual(references.tally([n, 'SUPPORTS', None, None, None]), (n, [1, 2]))
        self.assertEqual(references.tally([n, 'SUPPORTS', 'REFUTES', n, None]), (n, [2, 4]))
        self.assertEqual(references.tally([n, n, None, None, None]), (n, [2, 2]))
        self.assertEqual(references.stratum([0, 2]), 'no_vote')
        self.assertEqual(references.stratum([2, 4]), 'minority_or_half')
        self.assertEqual(references.stratum([2, 3]), 'majority')
        with self.assertRaises(ValueError):
            references.stratum([4, 3])

    def test_vote_permutations_and_empty_slots(self):
        labels = ['SUPPORTS', 'REFUTES', 'NOT_ENOUGH_INFO']
        for row in product([*labels, None], repeat=5):
            effective = 5 - row.count(None)
            if effective < 2:
                with self.assertRaises(ValueError):
                    references.tally(row)
                continue
            y, counts = references.tally(row)
            high = [z for z in labels if all(row.count(z) >= row.count(t) for t in labels)]
            self.assertEqual(y, high[0] if len(high) == 1 else labels[2])
            self.assertEqual(counts, [row.count(y), effective])
        with self.assertRaises(ValueError):
            references.tally(['UNKNOWN']*5)

    def test_aggregate_does_not_take_majority_over_five_sentences(self):
        s, r, n = 'SUPPORTS', 'REFUTES', 'NOT_ENOUGH_INFO'
        self.assertEqual(references.aggregate([n]*5), n)
        self.assertEqual(references.aggregate([n]*4+[r]), r)
        self.assertEqual(references.aggregate([n]*4+[s]), s)
        self.assertEqual(references.aggregate([s]*4+[r]), 'DISPUTED')


class TestRepeatedReading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        seq = coverage.separate(read(OUT/'materials.json'))['binary']
        cls.pairs = coverage.selected_both(seq)
        cls.notes = read(OUT/'pair_read.json')['cases']

    def test_overlap_and_full_denominator(self):
        short = coverage.selected_both(self.pairs, 2)
        self.assertEqual(len(short), 55)
        self.assertEqual(sum(bool(r['reading']) for r in short), 11)
        s, both = pair_read.subset(self.pairs, self.notes, 2)
        self.assertEqual((s['same_r'], s['same_n'], len(both)), (2, 55, 2))
        self.assertCountEqual([v['truth'] for v in both], [F, T])
        a, b = pair_read.subset(self.pairs, self.notes, 3)
        self.assertEqual((a['n'], a['same_r'], a['same_n'], len(b)), (13, 0, 13, 0))

    def test_behavior_when_neutral_is_ignored(self):
        def artificial(v):
            values = {}
            for a in ('R1', 'N1', 'RN', 'NR', 'RR', 'NN'):
                values['D'+a] = U if a.startswith('N') and 'R' not in a else v['truth']
                values['C'+a] = v['truth']
            return dict(v, pred=values)
        rows = [artificial(v) for v in self.pairs]
        result = pair_read.score(rows, self.notes)
        self.assertEqual(result['2']['D'], dict(r=2, n=2, both=2, grid=2))
        self.assertEqual(result['2']['C'], dict(r=2, n=0, both=0, grid=0))
        summary = references.score(rows)
        groups = summary['n1']
        self.assertEqual([v['n'] for v in groups.values()], [59, 159, 129])
        self.assertEqual(summary['majority_both'], 127)
        for item in groups.values():
            self.assertEqual(item['D']['both'], item['n'])
            self.assertEqual(item['C']['kept'], 0)
        with self.assertRaises(ValueError):
            references.score(rows[:-1])

    def test_rejects_unknown_or_missing_note(self):
        notes = deepcopy(self.notes)
        k = next(iter(notes))
        notes[k]['R1']['relation'] = 'ok'
        with self.assertRaises(ValueError):
            pair_read.score(self.pairs, notes)
        del notes[k]
        with self.assertRaises(ValueError):
            pair_read.score(self.pairs, notes)


if __name__ == '__main__':
    unittest.main()
