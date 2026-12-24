"""Counterfactual checks use small invented statements. No news text or GPU is needed."""
import unittest

from alignment_study.focus import (T, F, U, MODES, auto_window, verify_note, packets, passage)
from alignment_study.focus_analysis import METHODS, analysis, native


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.sents = ['In March the heritage library reopened.', 'The council met in April.',
                      'The old clock still chimes.', 'Three cranes landed on the lake.',
                      'April showers followed the cold.']
        self.x = dict(sentences=self.sents, parent='P', group='G', source='news_test')
        self.note = ['time','The heritage library reopened in {}.', 'March','April',[1],[2],
                     '材料说明图书馆重新开放的月份。']

    def test_incomplete_packet(self):
        cases = list(packets(self.x,self.note,self.sents))
        self.assertEqual([a['truth'] for a,b in cases],[T,F])
        self.assertNotEqual(cases[0][1][0]['text'],cases[1][1][0]['text'])
        for v in ('full','gap','restored','key'):
            items = [b[MODES.index(v)] for a,b in cases]
            self.assertEqual(items[0]['evidence'],items[1]['evidence'])
            self.assertEqual(list(sorted(items[0])),['context','evidence','id','text'])
        self.assertEqual(cases[0][1][MODES.index('gap')]['evidence'][0]['answer'],self.sents[1])
        self.assertCountEqual([a['answer'] for a in cases[0][1][MODES.index('restored')]['evidence']],
                              self.sents[:2])

    def test_window_deterministic(self):
        self.assertEqual(auto_window(self.sents,'The old clock chimes.'),[2,3,4])
        self.assertEqual(auto_window(self.sents,'Nothing is mentioned.'),[1,2])
        self.assertEqual(passage(self.sents,[2,3]),' '.join(self.sents[1:3]))

    def test_offset_and_key_guards(self):
        for bad in ([2,4],[],[0],[6],[1,2,3,4]):
            with self.assertRaises(ValueError):
                passage(self.sents,bad)
        for i,value in [(1,'No place to fill.'),(2,'April'),(4,[2]),(5,[1]),(6,'short')]:
            n = self.note.copy()
            n[i] = value
            with self.assertRaises(ValueError):
                verify_note(self.x,n)

    def test_native_conflict_first(self):
        fn = lambda *rows: native(dict(predictions=[dict(p=p) for p in rows]))
        self.assertEqual(fn([.1,.4,.5],[.6,.3,.1]), F)
        self.assertEqual(fn([.1,.1,.8],[.1,.8,.1]), U)
        self.assertEqual(fn([.1,.7,.2]), T)

    def bundle(self):
        rows = []
        for meta,_ in packets(self.x,self.note,self.sents):
            def view(v):
                return {m:v for m in METHODS}
            rows.append(dict(**meta,full=view(T),key=view(meta['truth']),gap=view(U),auto=view(U),
                             restored=view(meta['truth']),original={m:U for m in METHODS[:-1]}))
        return dict(rows=rows,reviewed=73,skip=dict(unclear=72))

    def test_pair_denominator_and_bootstrap(self):
        data = self.bundle()
        r = analysis(data)['methods']['D']
        self.assertEqual((r['all_four'],r['gap_and_restored']), (1,2))
        self.assertEqual(r['pairs']['full']['same'],1)
        self.assertEqual(r['counts']['gap']['retained'],2)
        self.assertEqual(r['need_key']['full']['ci95'],[.5,.5])
        self.assertEqual(r['shorter']['gain'],0)
        data['rows'][0]['gap']['D']=T
        self.assertEqual(analysis(data)['methods']['D']['all_four'],0)

    def test_unequal_pair_or_bad_skip(self):
        for kind in range(4):
            data=self.bundle()
            if kind==0:
                data['rows'].pop()
            if kind==1:
                data['rows'][1]['sizes']['full']+=1
            if kind==2:
                data['reviewed']=8
            if kind==3:
                data['rows'][0]['key']['D']='unsupported'
            with self.assertRaises(ValueError):
                analysis(data)


class BoundTests(unittest.TestCase):
    def test_corrections_exhaustive(self):
        from alignment_study.diagnose import minimum
        from alignment_study.stats import table
        from itertools import combinations, product
        for target in ([T,T,F,F],[F,F,F,F]):
            for d in ([F,U,T,T], [T,F,F,F], list(target)):
                ref = table(target,d)
                for model in product((F,T,U,None), repeat=len(target)):
                    result = minimum(table(target,model),ref)
                    all_sizes = []
                    for n in range(len(target)+1):
                        for ix in combinations(range(len(target)),n):
                            trial = [y if i in ix else z for i,(y,z) in enumerate(zip(target,model))]
                            t = table(target,trial)
                            if T in target and (5*t['correct']<=4*t['n'] or
                                                 20*(t['correct']-ref['correct'])<t['n']):
                                continue
                            if (10*t['strict']<=t['f'] and 20*t['missed']<=3*t['f'] and
                                4*t['fp']<=t['t'] and all(t[k]<=ref[k] for k in ('strict','missed','fp'))):
                                all_sizes.append(n)
                    if all_sizes:
                        self.assertEqual(min(all_sizes),result['minimum_changes'])
                    else:
                        self.assertFalse(result['attainable'])

    def test_strict_miss_also_removed(self):
        from alignment_study.diagnose import minimum
        from alignment_study.stats import table
        y=[F]*20
        very_bad=table(y,[T]*7+[U]*3+[F]*10)
        d=table(y,[F]*20)
        self.assertEqual(minimum(very_bad,d)['minimum_changes'],10)
        with self.assertRaises(ValueError):
            minimum(very_bad,table(y[:-1],y[:-1]))

    def test_windows_not_gold(self):
        from alignment_study.diagnose import review, METHODS
        rows = [dict(truth=y, main={m:y for m in METHODS['claims']},
                     review=dict(relation=(y if k<19 else 'AMBIGUOUS' if k<21 else U)))
                for y in (F,T) for k in range(30)]
        out = review(rows)
        self.assertEqual(out['agrees']['usable'],38)
        self.assertEqual(out['optimistic']['more_for_detection'],5)
        self.assertEqual(out['results']['D']['right'],dict(
            n=60, agrees=38, disagrees=0, unresolved=18, ambiguous=4))
        with self.assertRaises(ValueError):
            review(rows[:-1])




class RecoveryTests(unittest.TestCase):
    def test_rating_and_url_guard(self):
        from alignment_study.rescue import validate
        source=['primary','Office','https://example.org/facts','2020',
                'The agency announced two building permits in March of that year.']
        validate('located',False,'R','公告在同一月份列了两份许可。',[source])
        for index,bad in ((0,'dataset'),(2,'http://example.org'),(2,'https://www.snopes.com/test'),
                          (2,'https://user:pass@example.org/path'),(4,'The ruling says the claim is false.')):
            altered=source.copy()
            altered[index]=bad
            with self.assertRaises(ValueError):
                validate('located',True,'S','公告在同一月份列了两份许可。',[altered])
        with self.assertRaises(ValueError):
            validate('unavailable',False,'R','没有查到与案情相关的材料。',[])

    def test_failures_cannot_disappear(self):
        from alignment_study.rescue_analysis import METHODS,compute
        v=lambda label:{m:label for m in METHODS}
        ok=dict(id='A',truth=F,relation=F,exposed=False,status='located',added=1,sources=[{}],
                original=v(U),extended=v(F),only=v(F))
        no=dict(id='B',truth=T,relation=U,exposed=True,status='unavailable',added=0,sources=[],
                original=v(T),extended=v(T))
        item=compute([ok,no])
        self.assertEqual((item['all']['n'],item['located_or_partial']['n'],item['unexposed']['n']), (2,1,1))
        trial=item['all']['methods']['D']
        self.assertEqual(trial['extended']['right_on_basis'],1)
        self.assertEqual(trial['extended']['right_without_basis'],1)
        self.assertEqual(trial['delta']['missed']['removed'],1)
        no['extended']=v(F)
        with self.assertRaises(ValueError):
            compute([no,ok])

    def test_locked_supplement_scope(self):
        from alignment_study.roles import authorization
        with self.assertRaises(ValueError):
            authorization('unknown')
        self.assertEqual(authorization('claims_fit'),'development')



class ReadingTests(unittest.TestCase):
    def test_gaps_between_passages(self):
        from alignment_study.reading import lines_cover
        body='One  two three.'
        self.assertTrue(lines_cover(body,[(0,8)],[(0,3),(5,8)]))
        self.assertFalse(lines_cover(body,[(0,8)],[(0,3),(6,8)]))
        self.assertFalse(lines_cover(body,[(9,15)],[(0,14)]))

    def test_unrelated_trigger(self):
        from alignment_study.reading import describe
        docs={str(i):dict(parts=2,truth=F,main=dict(local=F)) for i in range(3)}
        rows=[dict(id='0',parts=2,fired=[0],marked=[0],top=0,covered=[0]),
              dict(id='1',parts=2,fired=[0,1],marked=[0],top=1,covered=[]),
              dict(id='2',parts=2,fired=[1],marked=[0],top=1,covered=[0])]
        result=describe(rows,docs)
        self.assertEqual([result['summary'][x] for x in ['caught','top_hit','other_hit','elsewhere_only']],
                         [3,1,1,1])
        self.assertEqual(result['focus']['covered']['same_pass'],1)
        rows[1]['covered']=[1]
        with self.assertRaises(ValueError):
            describe(rows,docs)
