"""Boundaries, separation, candidate choice and per-problem localization."""
from unittest import TestCase
import re

from alignment_study.news import allocate, annotate, components, paragraphs, match
from alignment_study.segments import chunks, pieces, split, bow
from alignment_study.local import intersect, sample
from alignment_study.select import decide, document, priority, tally
from alignment_study.observe import summarize
from alignment_study.shared import F, T, U, packet
from alignment_study.stats import localization, news, table


class ToyTokenizer:
    def __call__(self, text, **kwargs):
        offsets = [[m.start(), m.end()] for m in re.finditer(r'\S+', text)]
        return dict(offset_mapping=offsets, input_ids=list(range(3, len(offsets) + 3)))


class NewsTest(TestCase):
    def test_exact_offset(self):
        r = dict(response='Quick fox', labels=[dict(label_type='Subtle Baseless Info', text='fox',
                                                    start=6, end=9, implicit_true=True)])
        self.assertEqual(annotate(r)[0], U)
        r['labels'].append(dict(label_type='Evident Conflict', text='Quick', start=0, end=5,
                                implicit_true=False))
        y, spans = annotate(r)
        self.assertEqual(y, F)
        self.assertEqual(intersect(0, 9, spans), 0)
        self.assertEqual(intersect(5, 6, spans), 1)
        self.assertEqual(intersect(6, 9, spans), 2)
        r['labels'][0]['end'] = 8
        with self.assertRaises(Exception):
            annotate(r)

    def test_scope_of_evidence(self):
        x = '  '.join(['Short item.'] * 40) + ' ' + ' '.join(['Long'] * 403)
        v = paragraphs(x)
        self.assertEqual(' '.join(x.split()), ' '.join(' '.join(v).split()))
        self.assertTrue(all(len(q.split()) <= 165 for q in v))

    def test_transitive_source_exclusion(self):
        a = 'red green blue orange grey white purple yellow silver gold'
        b = 'count four eight twenty seventeen nineteen twelve morning afternoon night'
        values = {'x': a, 'y': a + ' ' + b, 'z': b, 'k': 'different'}
        groups, why = components({k: dict(source_info=s) for k, s in values.items()},
                                 {k: [dict(response=s)] for k, s in values.items()})
        self.assertEqual(groups['x'], groups['z'])
        self.assertNotEqual(groups['x'], groups['k'])
        use = allocate(groups, dict(x='test', y='train', z='train', k='train'), {})
        self.assertEqual([use[k] for k in 'xyz'], ['test', 'excluded', 'excluded'])
        self.assertIn(use['k'], ['fit', 'dev', 'reserve'])

    def test_no_repeated_matching(self):
        a = [dict(id=str(k), label=y, collection='one', article=j) for k, (y, j) in enumerate(
            [(T, 1), (T, 2), (F, 1), (F, 1)])]
        self.assertEqual(set(match(a).values()), {'0', '1'})

    def test_fragment_intervals(self):
        s = ' Dr. North left.  A new report followed!\nMore.'
        self.assertEqual([s[i:j].strip() for i, j in split(s)],
                         ['Dr. North left.', 'A new report followed!', 'More.'])
        z = ' '.join('number' + str(t) for t in range(600))
        v = list(chunks(z, ToyTokenizer(), 140))
        self.assertTrue(all(0 < len(g['ids']) <= 140 for g in v))
        self.assertEqual(' '.join(z[p['lo']:p['hi']] for p in v), z)

    def test_no_silent_document_loss(self):
        s = ' '.join(f'Long evidence number {i} is about ordinary things.' for i in range(90))
        d = packet('A statement. A second statement.', [s])
        r = pieces(d, ToyTokenizer())
        self.assertEqual(len(r['parts']), 2)
        self.assertGreater(r['size'], 512)
        for p in r['parts']:
            self.assertLessEqual(len(p['ids']), 512)
            self.assertEqual(len(p['ids']) - p['start'] - 1, len(p['offsets']))
            self.assertEqual(p['references'], sorted(p['references']))

    def test_sampling_rotation(self):
        all_rows = [dict(id=str(j), part=0, y=j % 3) for j in range(24)]
        windows = [sample(all_rows, k) for k in range(1, 5)]
        for r in all_rows:
            self.assertEqual(sum(r in win for win in windows), 1 if r['y'] == 1 else 4)

    def test_peak_choice_and_span(self):
        piece = dict(lo=0, hi=15, offsets=[[1, 4], [6, 11], [11, 15]])
        item = summarize(piece, [.85, .05, .10], [[.2, .4, .4], [.9, .1, 0.], [.5, .4, .1]])
        p = document(dict(predictions=[item]))
        self.assertEqual(p[0]['span'], [6, 15])
        self.assertEqual(p[0]['top'], [6, 11])
        self.assertEqual(decide(p, dict(conflict=.1, unknown=.1)), F)
        self.assertEqual(decide(p, dict(conflict=1., unknown=.1)), U)
        self.assertEqual(decide(p, dict(conflict=1., unknown=1.)), T)

    def test_upper_bounds(self):
        old = dict(n=100, strict=5, missed=8, fp=10, correct=76, u=8)
        self.assertEqual(priority(dict(old, correct=82, missed=7, strict=4), old), 0)
        self.assertEqual(priority(dict(old, correct=82, fp=11), old), 1)
        self.assertEqual(priority(dict(old, correct=82, u=0), old), 2)
        self.assertEqual(priority(dict(old, correct=82, missed=9), old), 3)

    def test_total_missed_includes_invalid(self):
        y = [T, F, F, F, F, U]
        z = [U, T, U, None, F, U]
        x = table(y, z)
        self.assertEqual((x['strict'], x['missed'], x['invalid']), (1, 3, 1))
        self.assertEqual((x['correct'], x['retained'], x['fp']), (2, 1, 0))
        w = tally([dict(label=v) for v in y], z)
        self.assertEqual((w['n'], w['correct'], w['u']), (5, 1, 1))

    def test_position_boundaries_and_class(self):
        row = dict(truth=F, spans=[dict(lo=5, hi=9, kind=F)], main={'m': F},
                   local={'m': [dict(interval=[0, 10], span=[4, 7], top=[4, 5])]})
        p = localization([row], 'm')
        self.assertEqual((p['correct'], p['segment'], p['tag'], p['region']), (1, 1, 0, 1))
        row['main']['m'] = U
        self.assertEqual(localization([row], 'm')['region'], 0)

    def test_invalid_keys(self):
        from direct_study.predict import normalize
        text = 'A statement with <|im_start|> embedded'
        doc = packet(text, ['A passage'])
        self.assertEqual(set(doc), {'id', 'text', 'evidence', 'context'})
        with self.assertRaises(Exception):
            normalize([doc])
