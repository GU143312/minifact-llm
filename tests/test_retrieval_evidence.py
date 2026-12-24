"""Tests for conditional judgment, fixed evidence control and raw-feature reconstruction."""
from copy import deepcopy
from unittest import TestCase

import numpy as np

from direct_study.common import F, T, U, read
from retrieval_study import binding as b, binding_score as bs, signals, present
from retrieval_study.core import OUT


class TestNumericBinding(TestCase):
    def test_equal_numeral_and_key_marginals(self):
        docs, groups = b.inputs()
        self.assertEqual(len(docs), 19*6*3)
        self.assertEqual(len(groups), 19)
        for record, notes in b.source_pairs():
            variants = dict(b.variants(record, notes))
            self.assertEqual(set(variants), set(b.TRUTH))
            for slot, arms in variants.items():
                raw = arms['X']['text']
                self.assertIn(record['values']['ab'.index(slot[1])], raw)
                self.assertIn(record['keys']['ABC'.index(slot[0])], raw)
                self.assertEqual(len({v['text'] for v in arms.values()}), 1)
                self.assertTrue(all(not v['context'] for v in arms.values()))
                self.assertEqual([v['answer'] for v in arms['X']['evidence']], notes)
                self.assertEqual(arms['AB']['evidence'], arms['BA']['evidence'][::-1])
                self.assertNotIn(record['keys'][2], str(arms['AB']['evidence']))
        for t in 'ab':
            self.assertCountEqual([y for k, y in b.TRUTH.items() if k[1] == t], [T, F, U])
        for x in 'AB':
            self.assertCountEqual([y for k, y in b.TRUTH.items() if k[0] == x], [T, F])

    def test_margin_does_not_count_item_bias(self):
        def rank(aa, ab, ba, bb):
            return bs.rank_one({k: dict(score=t) for k, t in
                                zip(['Aa', 'Ab', 'Ba', 'Bb'], [aa, ab, ba, bb])})
        self.assertEqual(rank(11, 12, 21, 22)['interaction'], 'tied')
        self.assertEqual(rank(11, 12, 21, 22+1e-12)['interaction'], 'tied')
        only_first = rank(9, 1, 5, 4)
        self.assertEqual(only_first['interaction'], 'up')
        self.assertFalse(only_first['both'])
        both = rank(9, 8, 4, 5)
        self.assertTrue(both['both'])
        self.assertFalse(both['separated'])
        self.assertTrue(rank(9, 2, 3, 8)['separated'])

    def test_distinguishes_absent_and_refuted(self):
        all_right = bs.grid(b.TRUTH)
        self.assertEqual((all_right['whole_six'], all_right['same_key']), (1, 2))
        alt = bs.grid(dict(b.TRUTH, Ca=F, Cb=T))
        self.assertEqual((alt['whole_six'], alt['whole_four'], alt['no_info']), (0, 1, 0))
        err = bs.grid(dict(b.TRUTH, Ab=T, Ba=U, Aa=F))
        self.assertEqual((err['strict'], err['missed'], err['fp']), (1, 2, 1))
        with self.assertRaises(ValueError):
            bs.grid({'Aa': T})

    def test_reversed_grid(self):
        case = {k: {a: dict(C=y, D=y, score=1.) for a in b.CONDITIONS} for k, y in b.TRUTH.items()}
        case['Aa']['BA'].update(C=F, score=-.4)
        case['Cb']['BA'].update(score=0.)
        shifts = bs.transition([case], 'C', 'AB', 'BA')
        self.assertEqual(shifts['known']['lost'], 1)
        self.assertEqual(shifts['uncovered']['score_changed_same_output'], 1)

    def test_unread_annotation_does_not_leak(self):
        record, notes = next(iter(b.source_pairs()))
        v = dict(b.variants(record, notes))['Aa']
        altered = deepcopy(record)
        altered['keys'][2] = 'absent extra label'
        altered['id'] = 'unrelated'
        self.assertEqual(v, dict(b.variants(altered, notes))['Aa'])


class TestScoreContributions(TestCase):
    def test_swap_exactly_matches_rebuilding_feature_matrices(self):
        rng = np.random.default_rng(22)
        sizes = {'scores': 11, 'Q4': 4, 'R4': 2}
        model = dict(normalization={k: dict(scale=[.6]*d, mean=[.2]*d) for k, d in sizes.items()},
                     intercept=.04, beta=rng.normal(size=sum(sizes.values())).tolist())
        blocks = {k: rng.normal(size=(20, d)) for k, d in sizes.items()}
        blocks['scores'][:, 4:] = 0
        blocks['scores'][:, 4:6] = rng.dirichlet([2., 2., 2.], 20)[:, :2]
        blocks['scores'][0, 10] = 1
        blocks['scores'][1, 4:6] = .5
        terms = list(signals.extract(blocks, model))
        self.assertTrue(terms[0]['missing'])
        self.assertTrue(terms[1]['tie'])
        self.assertEqual([terms[i]['votes'][2] for i in (0, 1)], [U, U])
        pairs = [(0, 1), (4, 8), (5, 2), (9, 9), (8, 18)]
        signals.crosscheck(blocks, pairs, terms, model)
        altered = deepcopy(terms)
        altered[1]['margin'][1] += .1
        with self.assertRaises(ValueError):
            signals.crosscheck(blocks, pairs, altered, model)

    def test_fallback_follows_llm_side(self):
        info = {k: dict(margin=[0, 0, 0]) for k in 'HP'}
        row = dict(truth=T, pred={'CH': U, 'CP': F},
                   values={'H': dict(D=U, fallback=True), 'P': dict(D=F, fallback=True)})
        z = signals.combine(row, info, 0., 'H', 'P')
        self.assertEqual(z['cells'], dict(AA=U, AB=U, BA=F, BB=F))

    def test_both_paths_account_for_interaction(self):
        out = signals.effects(dict(AA=2, AB=4, BA=3, BB=12))
        self.assertEqual((out['interaction'], out['net']), (7, 10))
        self.assertEqual(out['nli'], 5.5)
        self.assertEqual(out['other'], 4.5)
        seq = [dict(truth=T, cells=dict(AA=T, AB=a, BA=b1, BB=F),
                    fallback=[False, False], after=dict(votes=[U, U, U]))
               for a in (T, F) for b1 in (T, F)]
        r = signals.introduced(seq, T, F)
        self.assertEqual(r['new'], 4)
        self.assertEqual([r[k] for k in ('either_alone', 'nli_only', 'other_only', 'requires_both')],
                         [1, 1, 1, 1])


class TestDisplaySafety(TestCase):
    def test_no_embedded_script_escapes(self):
        marker = '</script><script>test();</script>'
        self.assertNotIn(marker, present.html(dict(note=marker)))
        for bad in ['javascript:something', 'https://who:secret@host.test', 'file:///private',
                    'https://example.com/ bad']:
            with self.assertRaises(ValueError):
                present.verified(bad)
        for c in read(OUT/'sources.json')+read(OUT/'sources_remainder.json'):
            for r in c['citations']:
                self.assertEqual(present.verified(r['url']), r['url'])

    def test_display_only_questions_are_separate(self):
        questions = read(OUT/'questions.json')
        self.assertEqual(len(questions), 39)
        self.assertTrue(all(x.endswith('？') for x in questions.values()))
        for record, notes in b.source_pairs():
            self.assertNotIn(questions[record['id']], notes)
