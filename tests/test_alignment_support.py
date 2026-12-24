"""No network, model, or benchmark files. Small invented variants with repeated sources."""
import unittest

from direct_study.overlap import Index
from alignment_study import edits, support
from alignment_study.shared import F, T, U
from alignment_study.support_analysis import (classify, edition, flags, location, locations,
                                               votes)


class ExternalEdits(unittest.TestCase):
    def setUp(self):
        self.a='The orchestra performed on Tuesday.'
        self.b='The orchestra played on Tuesday.'
        self.c='The orchestra performed on Monday.'
        def item(i, text, label):
            return dict(id=i, domain='news', summary=text, label=label, seed_summary=self.a,
                        doc='The orchestra performed on Tuesday. Its next concert is in June.', edit_types=[])
        self.raw=[item(1,self.a,1),item(2,self.b,1),item(3,self.c,0),item(4,self.c,0)]

    def test_duplicated_text_and_seed_excluded(self):
        data,rows,_=edits.build(self.raw,Index())
        self.assertEqual(len(data),3)
        self.assertEqual(len(rows),4)
        self.assertEqual(sum(r['unique'] for r in rows),3)
        self.assertEqual(sum(r['probe'] for r in rows),2)
        self.assertEqual(len([r for r in rows if r['pair']]),2)
        self.assertEqual({x['text'] for x in data},{self.a,self.b,self.c})
        self.assertTrue(all(set(x)=={'text','evidence','id','context'} for x in data))
        self.assertFalse(any(x['seed'] and (x['pair'] or x['probe']) for x in rows))

    def test_label_conflict_cannot_enter_matched_cohort(self):
        self.raw[3]['label']=1
        data,rows,_=edits.build(self.raw,Index())
        self.assertEqual(sum(r['ambiguous'] for r in rows),2)
        self.assertFalse(any(r['pair'] for r in rows))

    def test_overlap_marks_whole_article(self):
        h=Index()
        h.add(self.c)
        _,rows,_=edits.build(self.raw,h)
        self.assertTrue(all(r['overlap'] for r in rows))

    def test_edit_span_and_number(self):
        self.assertEqual(edits.changes(self.a,self.c),('replace',[4,5]))
        self.assertEqual(edits.changes(self.a,self.a.upper()),('no_word_change',[]))
        self.assertEqual(edits.changes(self.a,'An orchestra performed on Monday.')[0],'multiple')
        self.assertEqual(edits.changes('They earned 4,500.25 kroner.','They earned 4,000 kroner.'),
                         ('replace',[2,3]))
        self.assertEqual(edits.changes('We agreed.','We never agreed.'),('insert',[1,2]))
        self.assertEqual(edits.changes('We never agreed.','We agreed.'),('removed',[]))
        self.assertEqual(edits.changes('We agreed.','We all met in person first and agreed.'),('long',[]))

    def test_location_cannot_use_seed_as_prediction(self):
        data,_,_=edits.build(self.raw,Index())
        doc=next(d for d in data if d['text']==self.c)
        tags=[dict(tokens=[dict(score=.6, top=[4,13]),dict(score=.4, top=[27,33])])]
        x=location(doc,self.a,[-1.,.1,.1,0.,.6],tags)
        y=location(doc,self.b,[-1.,.1,.1,0.,.6],tags)
        self.assertNotEqual(x['target'],y['target'])
        for m in ['drop','joint','first']:
            self.assertEqual(x[m],y[m])
        self.assertEqual(x['drop'],4)
        self.assertEqual(x['first'],4)
        self.assertEqual(x['joint'],1)
        a=locations([dict(truth=F,loc=x,main=dict(M=T))])['inconsistent']
        self.assertEqual(a['hits']['drop'],1)
        self.assertEqual(a['rejected_and_hit']['drop'],0)
        self.assertAlmostEqual(a['expected_random'],.2)

    def test_screen_has_different_target(self):
        _,rows,_=edits.build(self.raw,Index())
        obs=[]
        for x in rows:
            low=x['label']==F
            info=dict(whole=.9,parts=[[.2 if low else .9,.4,.1,.5]])
            obs.append(dict(**x,truth=x['label'],main=votes(info,dict(D=T,C=U,local=F))))
        r=edition(obs)
        self.assertEqual(r['paired_screen']['counts']['M']['correct'],2)
        self.assertEqual(r['paired_screen']['counts']['C']['fp'],1)
        self.assertEqual(r['explicit']['counts']['E']['missed'],1)
        self.assertEqual(r['seeds']['M']['correct'],1)
        self.assertEqual(r['paired']['M']['both'],1)
        self.assertEqual(r['seed_pairs']['M']['seed_and_hit'],1)
        self.assertEqual(r['paired']['M']['equal_article'],1)
        self.assertEqual(r['paired_screen']['counts']['C_explicit']['strict'],1)
        self.assertEqual(flags(None),None)


class SupportScores(unittest.TestCase):
    def test_only_same_part_may_trigger(self):
        votes_=[[.7,.2,.1],[.1,.8,.1]]
        self.assertEqual(support.decide([.8,.2],votes_),U)
        self.assertEqual(support.decide([.8,.6],votes_),T)
        self.assertEqual(support.decide([.1,.8],votes_),F)
        self.assertEqual(support.decide([.2],[[.15,.7,.15]]),F)
        self.assertEqual(support.decide([.2],[[.15,.5,.35]]),U)
        self.assertEqual(support.decide([.2],[[.15,.5,.35]],False),F)

    def test_bad_tail_fails_even_after_conflict(self):
        with self.assertRaises(ValueError):
            support.decide([.1,.8],[[.8,.1,.1],[0.,0.,0.]])
        with self.assertRaises(ValueError):
            support.decide([.1],[])
        with self.assertRaises(ValueError):
            classify(dict(whole=.9,parts=[]))

    def test_deleting_one_word_at_a_time(self):
        vals=list(support.leave_out('We saw 3,411.2 units.'))
        self.assertEqual(len(vals),4)
        self.assertEqual(vals[2],'We saw units.')
        self.assertEqual(vals[0],'saw 3,411.2 units.')

    def test_source_windows_and_batch_limits(self):
        refs=['one two','three four five six seven','eight']
        wins=support.windows(refs,lambda x:len(x.split())<=3)
        self.assertEqual(' '.join(wins),' '.join(refs))
        self.assertTrue(all(len(w.split())<=3 for w in wins))
        chunks=list(support.batches([[1]*m for m in (512,2048,100,1980,755)]))
        self.assertEqual(chunks,[[2,0],[4],[3],[1]])
        with self.assertRaises(ValueError):
            list(support.batches([[1]*2049]))

    def test_max_between_windows_then_min_across_parts(self):
        v=support.decode(dict(id='d',whole=[0,1],parts=[[0,1],[2,3]],delete=[[2,3],[4,0]]),[-1.,2.,-2.,-3.,4.])
        self.assertGreater(v['whole'],.5)
        self.assertLess(min(v['support']),.5)
        self.assertEqual(v['changes'],[-4.,2.])
        self.assertAlmostEqual(support.probability(0),.5)
        self.assertEqual(support.delta([.5,1.5]),1.)
        with self.assertRaises(ValueError):
            support.delta([float('nan'),0.])
