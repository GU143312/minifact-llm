"""Synthetic tests only. No article, private review or model required."""
from copy import deepcopy
import unittest

from direct_study.common import F,T,U,QUESTION
from direct_study.overlap import shingles
from evidence_study import measure
from evidence_study.redact import additions,mask,select,spans
from evidence_study.supplement import NAME,registered,multiview
from evidence_study.supplement_score import delta,flow,verify

TEXT = 'The Riverland budget reached $20 million in 2016.'
SENTENCE = 'The Riverland education budget received $19 million in 2016 from national tax revenue.'
OLD = 'The final budget was presented during the meeting in Riverland.'


class Redaction(unittest.TestCase):
    def test_amount_and_currency_are_separate(self):
        text = 'In 2021, salaries grew by $2.8 million or 10 percentage points.'
        marks = spans(text)
        self.assertEqual(mask(text,marks,'N'),'In 2021, salaries grew by $[...] or [...] percentage points.')
        self.assertEqual(mask(text,marks,'U'),'In 2021, salaries grew by [...]2.8 million or 10 [...].')
        self.assertEqual(mask(text,marks,'Y'),text.replace('2021','[...]'))
        self.assertEqual(mask(text,marks,''),text)

    def test_compact_year_and_denominator(self):
        text = 'In 2018-19, one in ten customers paid $3 per household for 25kg.'
        self.assertEqual([(t.kind,text[t.a:t.b]) for t in spans(text)],
                         [('Y','2018'),('Y','19'),('N','one in ten'),('U','$'),('N','3'),
                          ('U','per household'),('N','25'),('U','kg')])

    def test_verdict_repeat_and_old_context(self):
        self.assertTrue(select(TEXT,[OLD],SENTENCE,set()))
        for v in ('That is untrue.','The original story is fake.','The writer is accurate.',
                  'That is supported.','The estimated rating was high.','https://example.org'):
            self.assertEqual(select(TEXT,[OLD],SENTENCE[:-1]+' '+v,set()),[])
        self.assertEqual(select(TEXT,[OLD],SENTENCE,shingles(SENTENCE)),[])
        self.assertEqual(select(TEXT,[SENTENCE],SENTENCE,set()),[])
        self.assertEqual(select(TEXT,[OLD],TEXT[:-1]+' with extra support from national tax resources.',set()),[])

    def test_no_duplicate_inference(self):
        row = dict(id='item',text=TEXT,context={},evidence=[dict(question=QUESTION,answer=OLD)])
        news,meta = additions(row,'',set())
        self.assertFalse(news)
        self.assertEqual(set(meta['arms'].values()),{None})
        year = 'The Riverland education budget was adopted in 2016 by a unanimous vote.'
        news,meta = additions(row,year+' '+year,set())
        self.assertEqual(len(news),2)
        self.assertEqual(meta['n'],1)
        self.assertEqual(meta['arms']['context'],meta['arms']['no_year'])
        self.assertEqual(meta['arms']['full'],meta['arms']['no_unit'])
        self.assertEqual(len(row['evidence']),1)
        for r in news:
            self.assertEqual(r['evidence'][:-1],row['evidence'])
            self.assertEqual(r['text'],row['text'])


class Pairing(unittest.TestCase):
    def test_register_is_temporary(self):
        before = measure.ALLOWED
        with self.assertRaises(ValueError):
            with registered():
                self.assertIn(NAME,measure.ALLOWED)
                with registered():
                    pass
        self.assertEqual(before,measure.ALLOWED)

    def test_pairing_and_missing_supplement(self):
        doc = dict(id='a',text=TEXT,context={},evidence=[dict(question=QUESTION,answer=OLD)])
        pack,meta = additions(doc,SENTENCE,set())
        base = dict(id='a',baseline=F,experimental=U,deferred_nli_pairs=0)
        new = [dict(base,id=r['id'],baseline=T) for r in pack]
        index = {'a':dict(meta,unique=True)}
        results = multiview(index,[base],new)
        self.assertEqual(results[0]['outputs']['D']['full'],T)
        self.assertEqual(results[0]['outputs']['C']['raw'],U)
        with self.assertRaises(ValueError):
            multiview(index,[base],new[1:])

    def test_direction_and_unchanged_answers(self):
        rows = [dict(truth=t,publisher=str(i%2),outputs=dict(C=dict(raw=a,full=b)))
                for i,(t,a,b) in enumerate([(T,F,U),(T,U,T),(F,F,T),(F,T,F),(F,F,U)])]
        shifts = flow(rows,'C','raw','full')
        self.assertEqual(shifts['T']['F']['U'],1)
        changes = delta(rows,'C','raw','full')
        self.assertEqual({k:s['net'] for k,s in changes.items()},
                         dict(correct=0,rejected_true=-1,approved_false=0,missed_false=1))
        self.assertNotIn('correct',delta(rows[-2:],'C','raw','full'))
        self.assertEqual(delta([],'C','raw','full'),{})

    def test_detects_impossible_change(self):
        raw,export = [],[]
        for i in range(700):
            item = dict(case=f'{i:018x}',panel='main' if i<400 else 'extra',truth=T if i<200 else F,
                        publisher=f'{i%5:016x}')
            raw.append(dict(item,results=dict(C=U,D=T),deferred_nli_pairs=0))
            def all_arms(y):
                return dict.fromkeys(['raw','full','no_value','no_unit','no_year','context'],y)
            export.append(dict(item,n=0,unique=True,spans=dict(N=0,U=0,Y=0),outputs=dict(C=all_arms(U),
                               D=all_arms(T)),deferred=all_arms(0)))
        verify(export,raw)
        other = deepcopy(export)
        other[0]['outputs']['D']['full'] = U
        with self.assertRaises(ValueError):
            verify(other,raw)
        export[1]['publisher'] = 'a'*16
        with self.assertRaises(ValueError):
            verify(export,raw)
