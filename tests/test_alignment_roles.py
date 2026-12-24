"""Test the claim, evidence and abstention boundary without reading real labels."""
from unittest import TestCase

from alignment_study.claims import filtered, paired, swap
from alignment_study.roles import fragments, validate
from alignment_study.shared import F, T, U, packet
from alignment_study.stats import distributions, table, diag, cohort, record_group
from alignment_study.verifier import classify, role, anchor, rank, risk, tier


def excerpt(i, truth, number=False, media=False):
    return dict(text=f'Marina harbour {i} coral', data=[('id', f'Port {i} marina works today')],
                upstream=str(i), label=truth, number=number, media=media)


def reading(stmt, passage, a=0, b=None):
    b = b or len(passage)
    return dict(doc='doc', number=0, lo=a, hi=b, reference=passage[a:b], statement=stmt)


def example():
    s = 'The library closed in March.'
    v = 'The city announced a schedule. The library reopened instead.'
    whole = {0: (reading(s, v), dict(stance=[-6., -.1, -5.], basis=[-.2, -6., -5.]))}
    small = {0: [(reading(s, v, v.index('The library')), dict(lexical=[.05, .9, .05]))]}
    return packet(s, [v]), whole, small


class ClaimTest(TestCase):
    def test_matching(self):
        items = [excerpt(1, T), excerpt(2, F, True), excerpt(3, T, True), excerpt(4, F), excerpt(5, F)]
        group, spare = paired(items)
        self.assertEqual(len(group), 2)
        self.assertEqual(len(spare), 1)
        self.assertEqual(len({x['upstream'] for pair in group for x in pair} | {spare[0]['upstream']}), 5)
        self.assertTrue(all(x['number'] == y['number'] for x, y in group))

    def test_unrelated_control_ignores_labels(self):
        target = excerpt(1, T)
        donor = dict(text='Bees in the meadow', data=[('k', 'Wildflowers thrived')], upstream='other')
        swaps = list(swap([target], [target, donor]))
        self.assertEqual(swaps[0][1], donor)

    def test_leak_filter(self):
        s = 'The city appointed an urban planner in November.'
        z = "The city appointed an urban planner and this claim is false."
        self.assertEqual(filtered(s, [dict(id=1, text=z)])[0], 'no_usable_excerpts')
        a = 'The November city council ratified its new proposal at a public hearing.'
        keep = filtered(s, [dict(id=2, text=a), dict(id=3, text=a)])
        self.assertEqual(keep, (None, [(2, a)]))

    def test_span_reversibility(self):
        s, x, _ = example()
        a = x[0][0]['reference']
        i, j = fragments(s['text'], a)[0]
        self.assertEqual(a[i:j], 'The library reopened instead.')
        self.assertLessEqual(len(fragments('no match', 'A. A paragraph. A final one.')), 2)

    def test_role_needs_valid_source(self):
        text, original, small = example()
        _, votes = role(text, original, small)
        self.assertEqual(anchor(dict(anchors=votes), .5)[0], F)
        sm = small[0][0][0]
        sm['hi'] -= 1
        with self.assertRaises(Exception):
            role(text, original, small)

    def test_lack_of_basis_blocks_repetition(self):
        text, original, small = example()
        original[0][1]['basis'] = [-5., -.02, -6.]
        _, votes = role(text, original, small)
        self.assertEqual(anchor(dict(anchors=votes), .25)[:2], (U, 'insufficient'))

    def test_contradictory_sources(self):
        row = dict(anchors=[dict(eligible=True, basis=.62, strength=.8, side=k) for k in [F, T]])
        self.assertEqual(anchor(row, .5)[:2], (U, 'incompatible'))
        self.assertEqual(anchor(row, .9)[:2], (U, 'insufficient'))

    def test_posterior_is_not_an_anchor(self):
        sample = dict(score=-.60, adapt=.7, anchors=[])
        rule = dict(low=-.5, high=.5, basis=.5)
        self.assertEqual(classify(sample, 'score', rule)[0], F)
        self.assertEqual(classify(sample, 'verify', rule)[0], U)
        self.assertEqual(classify(sample, 'adapt', rule)[0], T)
        sample['anchors'] = [dict(eligible=True, side=T, basis=.7, strength=.6)]
        self.assertEqual(classify(sample, 'verify', rule)[:2], (U, 'score_disagreement'))
        self.assertEqual(classify(sample, 'verify', dict(rule, low=None, high=None))[0], T)

    def test_nli_logprobs(self):
        validate(dict(lexical=[.2, .5, .3]), 'fragment')
        with self.assertRaises(Exception):
            validate(dict(lexical=[1., 1., .3]), 'fragment')
        with self.assertRaises(Exception):
            validate(dict(stance=[-1., -1., -1.], basis=[-.3]*3), 'passage')

    def test_risk_only_panel(self):
        x = risk([F, T, F, F], [U, T, T, None], [False, False, True, True])
        self.assertEqual(x['extra'], dict(n=2, strict=1, missed=2))
        self.assertEqual(x['main'], dict(n=1, strict=0, missed=1))
        self.assertEqual(x['correct'], 1)
        self.assertEqual(tier(x, x), 1)
        r = dict(x, extra=dict(n=2, strict=2, missed=2))
        self.assertEqual(tier(r, x), 3)

    def test_pair_and_triple_distinct(self):
        cases = [dict(group='x', twin=i, truth=v, main={'x': v}, gap={'x': T if i == 1 else U},
                      append={'x': T if i == 0 else v}) for v in (T, F) for i in (0, 1)]
        z = record_group(cases, ['x'])['x']
        self.assertEqual((z['twins'], z['triple'], z['whole']), (2, 1, 0))
        self.assertEqual(z['spoiled'], 1)

    def test_strict_greater_than_80(self):
        cases = [dict(id=j, group=j // 2, truth=v, main={'D': U, 'Y': v if j < 8 else U})
                 for j, v in enumerate([T, F]*5)]
        s = cohort(cases, ['D', 'Y'], 'Y')
        self.assertFalse(s['vs_D']['Y']['checks']['accuracy_gt80'])
        self.assertTrue(s['vs_D']['Y']['checks']['improvement_ge5'])

    def test_all_wrong_and_no_leaks(self):
        negatives = [dict(id=i, group=i, truth=F, main={'D': F, 'Y': T}) for i in range(6)]
        table_y = cohort(negatives, ['D', 'Y'], 'Y')
        self.assertNotIn('accuracy', table_y['counts']['Y'])
        self.assertEqual(table_y['vs_D']['Y']['pair']['risk_changes']['strict']['new'], 6)
        self.assertFalse(table_y['vs_D']['Y']['all_numerical'])
