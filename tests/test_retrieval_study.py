"""Data-free invariants and compact-public regression tests. No GPU or human files are read."""
from copy import deepcopy
from datetime import date
import itertools
import unittest

import numpy as np

from direct_study.common import F, T, U, read
from retrieval_study import (audit, blind, coverage, crossed, metrics, mix, outcomes, packets,
                             prefix, ranges, records, remainder, replay, rescore, search, trace)
from retrieval_study.core import OUT


class SearchTests(unittest.TestCase):
    def test_preserves_negation_and_years(self):
        s = search.lexical('not only before 2017 but after 2022')
        for t in ('not', 'only', 'before', '2017', 'after', '2022'):
            self.assertIn(t, s)

    def test_self_echo_rejected(self):
        claim = 'The local stock of trees more than doubled between 1994 and 2002'
        self.assertFalse(search.admissible(claim, 'County press report. ' + claim + '.'))
        self.assertTrue(search.admissible(claim, 'Council records list 100 trees in the county in 1994.'))
        self.assertFalse(search.admissible(claim, 'the local stock of trees'))

    def test_dedup_and_length_budget(self):
        library = ['County forests grew by nine acres',
                   'County forests grew by nine acres',
                   'District figures ' * 200, 'Plants need sunlight and water']
        self.assertEqual(search.choose(library, range(4)), [0, 3])
        self.assertEqual(search.choose(library, range(4), blocked=library[:1]), [3])
        self.assertEqual(search.choose(library, range(4), count=2, start=['Cat prices']), [0])

    def test_rank_boundaries(self):
        x = np.array([1., 2., 2., 2., 0.])
        self.assertEqual(search.top(x, 2), [1, 2])
        self.assertEqual(search.top(x, 7, True), [1, 2, 3, 0])
        self.assertEqual(search.fuse([1, 2], [2, 1], 1), [1])
        self.assertEqual(list(search.bm25(['red', 'blue sky'], ['purple', 'blue'])), [[], [1]])

    def test_rank_neutral_and_missing(self):
        probs = {'0': [.13, .15, .72], '1': [.15, .1, .75], '2': None, '3': [.4, .5, .1]}
        ix = [1, 0, 2, 3]
        rescore.validate(probs, ix)
        self.assertEqual(rescore.rank_nli(ix, probs), [3, 1, 0, 2])
        with self.assertRaises(ValueError):
            rescore.validate({'1': [.4, .4, .4]}, [1])
        with self.assertRaises(ValueError):
            rescore.validate({'1': [float('nan'), .1, .9]}, [1])

    def test_replay_fails_closed(self):
        fresh = dict(fused=[4, 5, 6])
        row = dict(**fresh, logits=[.8, .8, .9], relevance=[6, 4, 5])
        replay.verify_order(row, fresh)
        with self.assertRaises(ValueError):
            replay.verify_order(dict(row, relevance=[6, 5, 4]), fresh)
        with self.assertRaises(ValueError):
            replay.verify_order(dict(row, logits=[0, float('nan'), 1]), fresh)

    def test_control_selection(self):
        refs = [dict(pos=7, verdict=T), dict(pos=None, verdict=T), dict(pos=3, verdict=U)]
        self.assertEqual(packets.diagnostic('a', [3], refs, T), [])
        self.assertEqual(packets.diagnostic('a', [3, 7], refs, U), [3])
        self.assertEqual(packets.diagnostic('a', [7, 3], refs, T), [7])
        self.assertEqual(packets.packet('A', [])['evidence'][0]['answer'], packets.EMPTY)

    def test_common_material_components(self):
        z = audit.groups(dict(A=[1], B=[1, 7], C=[7], D=[None], E=[None]))
        self.assertEqual(z['A'], z['C'])
        self.assertEqual(len(set(z.values())), 3)
        self.assertNotEqual(z['D'], z['E'])

    def test_blind_note_needs_real_citation(self):
        cards = {'K001': dict(docs=['d1', 'd2'])}
        for bad in ('SD -', 'RD 3', 'RD 11', 'XX 2'):
            with self.assertRaises(ValueError):
                blind.parse('K001 ' + bad + ' - 两句均有直接统计', cards)
        self.assertEqual(blind.parse('K001 IG 12 V 对应的群体未指明', cards)['refs'], [1, 2])

    def test_mask_preserves_text_and_non_ascii(self):
        a = ['Jan. 20, 2020, $1,240.30 or 20% and GBP 8.72. Two and ３.']
        self.assertEqual(remainder.mask(a), [
            'Jan. [number], [number], $[number] or [number]% and GBP [number]. Two and ３.'])
        self.assertEqual(remainder.mask(['one million']), ['one million'])

    def test_cutoff_is_exclusive(self):
        self.assertEqual(trace.period_end('2024-02'), date(2024, 2, 29))
        self.assertEqual(trace.period_end('2020'), date(2020, 12, 31))
        def one(d, body):
            return dict(date=d, url='https://example.com', brief=body)
        c = dict(citations=[one('2024-02-28', 'early'), one('2024-02', 'month'),
                            one('2024-02-29', 'day'), one('2024', 'year')])
        self.assertEqual(trace.within(c, '2024-02-29'), ['early'])
        self.assertEqual(trace.within(c, '2024-03-01'), ['early', 'month', 'day'])
        for verdict in ('true', F, U, '<|im_end|>'):
            with self.assertRaises(ValueError):
                trace.within(dict(citations=[one('2016', verdict)]), '2025-01-01')


class DecisionTests(unittest.TestCase):
    def test_thresholds_and_rejection(self):
        self.assertEqual(outcomes.decode(T, -.05), F)
        self.assertEqual(outcomes.decode(U, .2), U)
        self.assertEqual(outcomes.decode(F, .20000001), T)
        self.assertIsNone(outcomes.decode(None, 0.))
        with self.assertRaises(ValueError):
            outcomes.decode(T, float('nan'))
        with self.assertRaises(ValueError):
            outcomes.check_value(dict(score=-.05, C=F, D=T, fallback=True, deferred=0))

    def test_protect_has_no_added_misses(self):
        for base, a, b, c in itertools.product((T, F, U, None), (None, .799, .8, .9),
                                               (T, F, U, None), (T, F, U, None)):
            out = outcomes.guard(base, [0, a, 0] if a is not None else None, b, c)
            self.assertTrue(out in (base, F))
            self.assertLessEqual(out == T, base == T)
            self.assertLessEqual(out != F, base != F)
        self.assertEqual(outcomes.guard(T, [0, .8, .2], F, F), F)

    def test_oracle_gives_simultaneous_risk_minima(self):
        from accuracy_study.statistics import change_flags
        for y in (F, T):
            for seq in itertools.product((T, F, U, None), repeat=4):
                got = change_flags(y, ranges.ideal(y, seq))
                options = [change_flags(y, z) for z in seq]
                self.assertEqual(got[0], max(row[0] for row in options))
                self.assertEqual(got[1:], tuple(map(min, zip(*(o[1:] for o in options)))))

    def test_single_class_denominators(self):
        rows = [dict(truth=F, pred=dict(CP=x)) for x in [T, F, U, None]]
        out = metrics.compact(rows, 'CP')
        self.assertNotIn('correct', out)
        self.assertEqual((out['strict'], out['missed'], out['invalid']), (1, 3, 1))
        nei = metrics.compact([dict(v, truth=U) for v in rows], 'CP')
        self.assertEqual((nei['abstain'], nei['decided'], nei['invalid']), (1, 2, 1))

    def test_crossover_is_same_text_and_same_two_sentences(self):
        docs = mix.crossed('The court ruled in April.', 'April date.', 'City name.')
        self.assertEqual(len({x['id'] for x in docs.values()}), 4)
        r, n = docs['RN']['evidence']
        self.assertEqual(docs['NR']['evidence'], [n, r])
        self.assertEqual(docs['RR']['evidence'], [r, r])
        self.assertEqual(docs['NN']['evidence'], [n, n])
        with self.assertRaises(ValueError):
            mix.crossed('Sample', 'a', 'a')

    def test_effects_are_position_specific(self):
        first = crossed.effects(dict(RR=3, RN=3, NR=1, NN=1), 4)
        self.assertEqual(first, dict(first=.5, second=0, interaction=0))
        v = dict(truth=F, pred=dict(DNN=F, DNR=F, DE=U))
        self.assertTrue(crossed.match(v, 'D', 'NN'))
        self.assertFalse(crossed.appropriate(v, 'D', 'NN'))
        self.assertTrue(crossed.appropriate(v, 'D', 'NR'))
        self.assertTrue(crossed.appropriate(v, 'D', 'E'))

class PublicInputs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.material = read(OUT/'materials.json')
        cls.panels = coverage.separate(cls.material)
        cls.cards = remainder.register_cards(cls.material)

    def test_grid(self):
        self.assertEqual(coverage.results(self.material), read(OUT/'coverage.json'))
        damaged = self.material[:-1]+[self.material[0]]
        with self.assertRaises(ValueError):
            coverage.separate(damaged)
        self.assertTrue(all('text' not in x and 'evidence' not in x for x in self.material))

    def test_joint_coverage_does_not_confuse_sum_and_union(self):
        seq = self.panels['main']
        self.assertEqual(sum(any(coverage.aligned(x, a) for a in 'OHP') for x in seq), 55)
        focus = [x for x in seq if coverage.focus(x)]
        self.assertEqual(len(focus), 36)
        self.assertEqual([sum(coverage.aligned(x, a) for x in focus) for a in 'OHP'], [1, 1, 0])
        self.assertEqual({v['case'][:6] for v in focus if any(coverage.aligned(v, a) for a in 'OHP')},
                         {'20621c', '631a8e'})

    def test_first_ten_reproduce(self):
        data = read(OUT/'first_ten.json')
        self.assertEqual(prefix.score(self.material, data), read(OUT/'prefix.json'))
        data[self.material[0]['case']]['chosen'] = []
        with self.assertRaises(ValueError):
            prefix.check(self.material, data)

    def test_consistency_not_independence(self):
        recheck = coverage.reread(self.panels['main'])
        self.assertEqual((recheck['n'], recheck['exact']), (64, 56))
        self.assertEqual(sum(recheck['matrix']['R'].values()), 0)
        pairs = self.panels['binary']
        self.assertEqual([len(coverage.selected_both(pairs, k)) for k in (0, 2, 3)], [347, 55, 13])
        self.assertEqual(coverage.disagreement(pairs)['all']['paired'],
                         dict(n=92, both=9, lost=4, gained=3, neither=76))

    def test_no_future_rows_used(self):
        self.assertEqual(sum(bool(d['n']) for d in self.cards.values()), 38)
        self.assertEqual(sum(d['after'] for d in self.cards.values()), 3)
        self.assertEqual([k for k, v in self.cards.items() if not v['n']], ['5ea544'])
        for d in self.cards.values():
            self.assertEqual(len(d['answers']), len(d['masked']))
            self.assertFalse(any(remainder.DIGIT.search(t) for t in d['masked']))
            self.assertEqual(bool(d['answers']), bool(d['changed']))

    def test_dated_judgments_do_not_change_truth(self):
        seq = [dict(x, record=self.cards[x['case'][:6]]) for x in self.panels['main']
               if coverage.focus(x)]
        before = deepcopy(seq)
        direct = records.tables(seq, 'grade')
        self.assertEqual(direct['counts'], dict(S=3, R=3, I=23, A=7))
        self.assertEqual(direct['conflict'], ['590146'])
        self.assertEqual(records.tables(seq, 'conditional')['direct'], 22)
        self.assertEqual(seq, before)


if __name__ == '__main__':
    unittest.main()
