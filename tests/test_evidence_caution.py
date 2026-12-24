"""Neutral, new examples. Do not change or re-score the first revision trial."""
from datetime import date
from fractions import Fraction as Fr
import unittest

from direct_study.common import read,T,F,U
from evidence_study import caution_score as count
from evidence_study import caution as check
from evidence_study.base import PUBLIC


class BoundaryReadings(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.examples=read(PUBLIC/'caution_examples.json')

    def test_stored(self):
        expected = ('overlap review overlap conflict overlap conflict overlap conflict '
                    'era era part conflict scope clear scope conflict overlap clear clear clear '
                    'uncertain precision precision clear clear conflict').split()
        for i,(sample,reason) in enumerate(zip(self.examples,expected,strict=True),1):
            with self.subTest(i=i):
                x=check.inspect(**sample)
                self.assertEqual(x['reason'],reason)
                self.assertEqual(x['veto'],i in (4,6,8,12,16,26))
                self.assertFalse(x['veto'] and not x['original'])
                if i in (1,3,5,7,9,10,11,13,15,21,22,23):
                    self.assertTrue(x['original'])

    def test_ranges_are_directional(self):
        def amount(s):
            x,=check.old.amounts(s)
            return check.amount_interval(s,[x.start,x.end])
        for value in ['12 metric tons','12000 kg','12000000 grams']:
            for cue,op in [('smaller than','lt'),('larger than','gt'),('at least','ge'),('at most','le')]:
                s=f'Cliffside received {cue} {value}.'
                self.assertEqual(amount(s),check.old.cut(Fr(12000),op))
        for text in ['45 tickets or fewer','12 kg or more','in the region of 8 jobs','approaching 9 jobs']:
            self.assertIsNone(amount(text))

    def test_date_limits(self):
        expressions={'before the start of':('lt',date(2020,2,1)),
                     'after the end of':('gt',date(2020,2,29)),
                     'by the end of':('le',date(2020,2,29)),
                     'on or after the beginning of':('ge',date(2020,2,1))}
        for cue,(op,v) in expressions.items():
            s=cue+' February 2020'
            self.assertEqual(check.date_bounds(s,[len(cue)+1,len(s)],False),check.old.cut(v.toordinal(),op))
            self.assertIsNone(check.date_bounds(s,[len(cue)+1,len(s)],True))
        for cue in ('around','circa','before the end of','after the start of'):
            s=cue+' 2016'
            self.assertIsNone(check.date_bounds(s,[len(cue)+1,len(s)],False))

    def test_era_is_not_a_quantity(self):
        for sample in ['400 BC','500BCE','AD 130','220 B.C.E.', '7 CE','c. 2016 ± 3']:
            self.assertTrue(check.ERA.search(sample) or check.UNCERTAIN.search(sample))
        self.assertIsNone(check.ERA.search('An ad on TV.'))

    def test_title_offsets_and_local_explanation(self):
        s='Woodhaven museum was founded before the start of 1990.'
        t='Woodhaven — The museum was founded in December 1988.'
        out=check.inspect(s,[t])
        self.assertEqual(out['reason'],'overlap')
        a,=out['checks']
        self.assertEqual(s[slice(*a['claim'])],'1990')
        self.assertEqual(t[slice(*a['evidence'])],'December 1988')
        self.assertEqual(out['explanation'],check.REASONS['overlap'])

    def test_no_new_veto_even_with_an_extra_warning(self):
        for x in self.examples:
            for y in self.examples:
                t=x['text']
                for ev in [y['evidence'],x['evidence']+y['evidence']]:
                    v=check.inspect(t,ev)
                    k=check.old.inspect(t,ev)
                    self.assertEqual(v['original'],k['veto'])
                    self.assertEqual(v['checks'],k['checks'])
                    if not k['veto'] or len(ev)>1:
                        self.assertFalse(v['veto'])


class GuardAccounting(unittest.TestCase):
    @staticmethod
    def mock():
        rows=[]
        n=0
        for k,size in count.PAIRS.items():
            for _ in range(size):
                n+=1
                for y in (T,U if k=='missing' else F):
                    original=n%3!=0
                    veto=original and (n%5==1 or y==F)
                    reason='clear' if not original else 'conflict' if veto else 'part'
                    rows.append(dict(case=f'{len(rows):018x}',event=f'{n:018x}',panel=k,truth=y,
                        D=U,C=T,kind='value' if original else 'none',original=original,veto=veto,reason=reason))
        return rows

    def test_counts(self):
        rows=self.mock()
        result=count.summary(rows)
        before,after=[result['main']['C'][k] for k in ('K','J')]
        self.assertEqual(before['strict'],after['strict'])
        self.assertGreater(before['fp'],after['fp'])
        self.assertEqual(before['fp']-after['fp'],after['both']-before['both'])
        self.assertTrue(all(result['gates'].values()))
        self.assertFalse(result['meets_both'])
        self.assertEqual(result['main']['D']['J']['changed'],0)
        self.assertEqual(result['panels']['missing']['C']['J']['nei_ok'],0)
        self.assertFalse(result['default_change'])

    def test_reject_synthetic_corruption(self):
        rows=self.mock()
        for changes in ({'original':False,'veto':True},{'case':'a'},{'reason':'bad'},{'kind':'invalid'},
                        {'score':1},{'reason':'clear','original':True}):
            with self.assertRaises(ValueError):
                count.checked({**rows[0],**changes})
        with self.assertRaises(ValueError):
            count.summary(rows[:-1]+rows[:1])

    def test_lost_false_case_reported(self):
        rows=self.mock()
        altered=[dict(r,veto=False,reason='scope') if r['truth']==F and r['veto'] else r for r in rows]
        test=count.summary(altered)
        self.assertFalse(test['gates']['strict'])
        self.assertFalse(test['gates']['missed'])
        self.assertGreater(test['main']['C']['from_K']['missed_again'],0)


if __name__=='__main__':
    unittest.main()
