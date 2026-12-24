"""Fast checks for the weeks 1–3 analysis. No network, private review or GPU required."""
import unittest
from copy import deepcopy

from mechanism_study.cohort import cohort, group, INPUT, METRICS, REPORT, source_view
from mechanism_study.design import FOUR, representations, rotate
from mechanism_study.interventions import decompose, stress
from mechanism_study.review import compare, validate_alignment
from mechanism_study.score import SUP,REF,NEI,FAIL,metrics,pair,evidence
from next_eval.common import object_sha,read


class StudyTests(unittest.TestCase):
    def test_cohort(self):
        data=cohort()
        self.assertEqual(len(data),102)
        self.assertEqual(len(set(r['id'] for r in data.values())),102)
        ids={r['id'] for r in data.values()}
        for outcome in ('regression','repair','both_right','both_wrong'):
            ledger=[r for r in read(METRICS)['case_ledger'] if group(r)==outcome]
            if outcome in ('regression','repair'):
                self.assertTrue(all(x['id'] in ids for x in ledger))
            else:
                for g in (SUP,REF):
                    self.assertEqual(sum(x['id'] in ids and x['whole_sample_gold']==g for x in ledger),10)

    def test_source_lock(self):
        edits=read(REPORT/'source_edits.json')
        self.assertEqual(edits['source_sha256'],object_sha(source_view()))
        self.assertEqual(len(edits['revisions']),23)
        self.assertFalse(set(edits['revisions']) & set(edits['unchanged']))
        self.assertEqual(set(edits['revisions'])|set(edits['unchanged']),set(cohort()))

    def test_replace_or_augment(self):
        row=dict(text='Original wording',context={'speaker':'S'},id='secret-id',gold='secret-label',
                 evidence=[dict(question='Question',answer='Answer',url='secret-url')])
        requests=representations(row,['A','B'],['C'])
        self.assertEqual(requests['auto']['statement'],'A\nB')
        self.assertEqual(requests['checked']['statement'],'C')
        self.assertNotIn('Original wording',str(requests['auto']))
        self.assertEqual(requests['plus']['statement'],row['text'])
        self.assertEqual(requests['plus']['untrusted_analysis'],['A','B'])
        for req in requests.values():
            self.assertEqual(req['evidence'],requests['direct']['evidence'])
            self.assertEqual(req['context'],row['context'])
            self.assertNotIn('secret-',str(req))
        self.assertEqual([rotate(FOUR,i)[0] for i in range(4)],list(FOUR))
        requests['auto']['context']['speaker']='changed'
        self.assertEqual(requests['direct']['context']['speaker'],'S')

    def test_empty_is_not_a_decision(self):
        r=representations(read(INPUT)[0],[],['One'])
        self.assertIsNone(r['auto'])
        self.assertEqual(r['plus'],r['direct'])
        self.assertNotIn('untrusted_analysis',r['plus'])
        with self.assertRaises(ValueError):representations(read(INPUT)[0],[''],['One'])

    def test_coverage_and_distinct_targets(self):
        rows=[dict(id=str(i),gold=g,qa=q,d=d,f=f) for i,(g,q,d,f) in enumerate([
              (SUP,NEI,SUP,NEI),(REF,REF,REF,FAIL),(REF,'AMBIGUOUS',NEI,SUP),(SUP,SUP,REF,SUP)])]
        a=metrics(rows,'f')
        self.assertEqual((a['correct'],a['n'],a['failures'],a['abstentions'],a['binary_decisions']),(1,4,1,1,2))
        self.assertEqual((a['strict_false_negative'],a['missed_including_abstention']),(1,2))
        self.assertEqual(pair(rows,'d','f')['net'],-1)
        b=evidence(rows,['f'])['f']
        self.assertEqual((b['correct'],b['ambiguous'],b['n']),(2,1,3))
        self.assertIsNone(pair([],'d','f')['delta'])

    def test_factorial_cross_term(self):
        row=dict(gold=SUP,direct=SUP,shell=SUP,extract=SUP,checks=SUP,full=REF,length=NEI)
        d=decompose([row])
        self.assertEqual(d['interaction'],-1)
        self.assertEqual(d['extraction_average'],-.5)
        self.assertEqual(d['tentative_labels_average'],-.5)
        self.assertEqual(d['added_empty_block'],0)
        self.assertEqual(d['net'],-1)

    def test_stress_denominator(self):
        row=dict(id='i',gold=SUP,checks_n=1,full=REF,masked=SUP,force_TRUE=SUP,force_FALSE=REF,force_UNKNOWN=NEI)
        p=stress([row,dict(checks_n=0)])
        self.assertEqual((p['n'],p['any_switch'],p['tracks_all_three']),(1,1,1))

    def test_no_qualification_without_fact(self):
        c=dict(predictions=[{}],facts=[dict(fact_id='f',qualifiers=[dict(qualifier_id='q')])])
        d=dict(atomic=True,faithful=True,fact_ids=['f'],retained_qualifiers=[['f','q']])
        validate_alignment(c,[d])
        for invalid in ([],[dict(d,fact_ids=[])],[dict(d,atomic=None)],
                        [dict(d,retained_qualifiers=[['f','q'],['f','q']])]):
            with self.assertRaises(ValueError):validate_alignment(c,invalid)

    def test_no_automatic_signoff(self):
        # Artificial, in-memory examples only. No files, reviewer identity or human scores.
        items=[dict(key='x',kind='relation',evidence=[{}]),dict(key='y',kind='priority',evidence=[{}])]
        example=dict(confirmed=True,reason='E1 test',label='I',at='2000-01-01T00:00:00+00:00')
        a=dict(slot='A',hash=object_sha(items),attested=True,reviewer='test-fixture-a',answers={'x':example},
               exposure='unsure',exported_at=example['at'])
        b=dict(a,slot='B',reviewer='test-fixture-b',answers={'x':dict(example,label='S')})
        c=compare(a,b,items)
        self.assertEqual(c['agreement'],{'pending':1,'dispute':1})
        self.assertIsNone(c['human_scores'])
        self.assertTrue(all(r['resolution'] is None for r in c['rows']))
        for bad in (dict(b,reviewer=a['reviewer']),dict(b,attested=False),dict(b,hash='stale'),
                    dict(b,answers={'x':dict(example,reason='E3 test')})):
            with self.assertRaises(ValueError):compare(a,bad,items)

    def test_prior_vote_needs_no_new_a_entry(self):
        items=[dict(key='old',kind='priority',evidence=[{}]),dict(key='new',kind='relation',evidence=[{}])]
        ts='2000-01-01T00:00:00+00:00'
        a=dict(slot='A',hash=object_sha(items),attested=True,reviewer='test-one',answers={},
               exposure='some',exported_at=ts)
        b=dict(a,slot='B',reviewer='test-two',answers={'old':dict(confirmed=True,label='I',reason='E1 test',at=ts)})
        carried={'old':dict(label='I',source='prior_single_review')}
        result=compare(a,b,items,carried)
        self.assertEqual(result['agreement'],{'agree':1,'pending':1})
        self.assertIsNone(result['human_scores'])
        self.assertFalse(a['answers'])
        with self.assertRaises(ValueError):compare(a,b,items,{'new':carried['old']})

    def test_b_only_partial_return(self):
        from unittest.mock import patch
        from mechanism_study.review import compare_priority_b
        items=[dict(key='example-'+str(i),kind='priority',evidence=[{}]) for i in range(8)]
        ts='2000-01-01T00:00:00+00:00'
        b=dict(slot='B',hash=object_sha(items),attested=True,reviewer='test-fixture',exposure='some',
               exported_at=ts,answers={'example-0':dict(label='R',confirmed=True,reason='E1 example',at=ts)})
        previous={x['key']:dict(label='I',source='prior_single_review') for x in items}
        with patch('mechanism_study.review.previous_a',return_value=previous):
            result=compare_priority_b(b,items)
        self.assertEqual(result['agreement'],{'pending':7,'dispute':1})
        self.assertFalse(result['adjudicated'])

    def test_bootstrap_components(self):
        from mechanism_study.uncertainty import contrasts
        net,s,x,c,i,*rest=contrasts(144,135,111,132,118,133)
        self.assertEqual((net,s+x+c,i),(-26,-26,10))

    def test_historical_flip_wording(self):
        from mechanism_study.case_notes import describe
        x=dict(direct=SUP,full=NEI,shell=SUP,extract=SUP,checks=SUP,check_group='UNKNOWN')
        self.assertIn('任一',describe(x))
        self.assertIn('无初判',describe(dict(x,check_group='absent',extract=NEI)))
        with self.assertRaises(ValueError):describe(dict(x,full=SUP))


if __name__=='__main__':
    unittest.main()
