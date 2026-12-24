import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmark_eval.backend import RepairBackend, ReplayRepairBackend, parse_feedback
from benchmark_eval.data import validate_bundle
from benchmark_eval.metrics import choose
from benchmark_eval.runner import freeze,validate_freeze
from benchmark_eval.semantic import summarize as semantic_summary, validate_review
from next_eval.backend import JUDGE, payload
from next_eval.common import ROOT, read
from tests.test_next_evaluation import generation

ROW={'id':'synthetic','text':'Alice bought two boats in 2020 and did not sell them.',
     'context':{'claim_date':'2020-01-01','speaker':None,'location_ISO_code':None},'evidence':[]}


def good(source=ROW['text']):
    return json.dumps([{'quote':source,'proposition':None,'context_quotes':[]}])


class Script(RepairBackend):
    def __init__(self,extracts,feedback='{"quote":null,"repair":null}'):
        super().__init__(); self.extracts=list(extracts); self.feedback=feedback; self.requests=[]

    def generate(self,system,request,role):
        self.requests.append((system,copy.deepcopy(request),role))
        text=self.extracts.pop(0) if role=='extract' else self.feedback if role=='feedback' else 'TRUE'
        eos=True
        if isinstance(text,tuple): text,eos=text
        return generation(system,request,role,text,eos)


class RepairTests(unittest.TestCase):
    def test_failure_fallback_is_exact_D_and_budget_is_two(self):
        b=Script(['not JSON','not JSON'])
        r=b.run(ROW,'P2')
        self.assertTrue(r['fallback_to_D']); self.assertEqual(r['extraction_attempts'],2)
        self.assertEqual(b.requests[-1],(JUDGE,payload(ROW,'D'),'decision'))
        self.assertEqual([c['role'] for c in r['calls']],['extract','extract','decision'])
        ReplayRepairBackend(r).check(ROW,'P2')

    def test_format_retry_and_semantic_revision_share_budget(self):
        b=Script(['bad',good()],json.dumps({'quote':'in 2020','repair':'Retain the year in the proposition.'}))
        r=b.run(ROW,'P2')
        self.assertFalse(r['fallback_to_D'])
        self.assertEqual(r['extraction_attempts'],2)
        self.assertNotIn('feedback',[c['role'] for c in r['calls']])
        self.assertEqual(len(json.loads(r['generation']['messages'][1]['content'])['untrusted_analysis']['claims']),1)

    def test_actionable_feedback_then_failed_revision_drops_all_analysis(self):
        b=Script([good(),'bad'],json.dumps({'quote':'in 2020','repair':'Retain the year in the proposition.'}))
        r=b.run(ROW,'P2')
        self.assertTrue(r['rounds'][0]['feedback_used']); self.assertTrue(r['fallback_to_D'])
        self.assertEqual(json.loads(r['generation']['messages'][1]['content']),payload(ROW,'D'))

    def test_invalid_or_truncated_feedback_cannot_trigger_revision(self):
        for text,eos in [('please retry',True),('{"quote":"absent","repair":"Add the year."}',True),
                         ('{"quote":"in 2020","repair":"Add the year."}',False)]:
            g={'raw_response':text,'ended_with_eos':eos}
            self.assertFalse(parse_feedback(ROW['text'],g)['actionable'])
        r=Script([good()], 'not JSON').run(ROW,'P2')
        self.assertEqual(r['extraction_attempts'],1)

    def test_bad_fields_truncation_duplicate_rewrite_and_empty_fail(self):
        cases=['[]','[{"quote":"Alice"}]', good('Bob bought two boats'),
               json.dumps([{'quote':ROW['text'],'proposition':None,'context_quotes':[]}]*2),
               (good(),False)]
        for bad in cases:
            with self.subTest(bad=bad):
                r=Script([bad,bad]).run(ROW,'P1')
                self.assertTrue(r['fallback_to_D'])

    def test_replay_detects_gold_or_failed_analysis_injection(self):
        r=Script(['bad','bad']).run(ROW,'P1')
        r['calls'][-1]['generation']['messages'][1]['content']='{"gold":"SUPPORTED"}'
        with self.assertRaisesRegex(ValueError,'Prompt isolation'): ReplayRepairBackend(r).check(ROW,'P1')

    def test_context_sensitive_extraction_keeps_literal_positions(self):
        row={**ROW,'text':'Alice bought boats. She did not sell them before March 2020.'}
        raw=json.dumps([{'quote':'She did not sell them before March 2020.',
                         'proposition':'Alice did not sell the boats before March 2020.',
                         'context_quotes':['Alice bought boats.']}])
        r=Script([raw]).run(row,'P1')
        self.assertFalse(r['fallback_to_D'])
        c=r['extraction']['accepted'][0]
        self.assertEqual(row['text'][c['start_idx']:c['end_idx']],c['claim'])

    def test_repeated_quote_is_ambiguous_and_not_guessed(self):
        row={**ROW,'text':'Alice won. Alice won.'}
        r=Script([good('Alice won.'),good('Alice won.')]).run(row,'P1')
        self.assertTrue(r['fallback_to_D'])


class SelectionTests(unittest.TestCase):
    def metric(self,accuracy,fnr=.1,missed=.2,fpr=.1,tokens=10):
        return {'classification':{'accuracy':accuracy,'false_negative_rate':fnr,
            'missed_error_rate_including_abstentions':missed,'false_positive_rate':fpr},
            'system':{'generated_tokens_including_eos':tokens,'total_elapsed_seconds':1}}

    def test_each_risk_blocks_selection_and_equal_accuracy_is_not_gain(self):
        m={'arms':{'D':self.metric(.7),'P1':self.metric(.8,missed=.21),'P2':self.metric(.7)}}
        self.assertIsNone(choose(m)['selected_arm'])
        m['arms']['P2']=self.metric(.75)
        self.assertEqual(choose(m)['selected_arm'],'P2')

    def test_tie_break_uses_cost(self):
        m={'arms':{'D':self.metric(.7),'P1':self.metric(.8,tokens=12),'P2':self.metric(.8,tokens=10)}}
        self.assertEqual(choose(m)['selected_arm'],'P2')


class DataTests(unittest.TestCase):
    def test_dataset_hashes_balance_projection_and_split_separation(self):
        self.assertEqual(validate_bundle(ROOT/'data/pipeline_repair_v1')['test_samples'],120)

    def test_no_selection_cannot_unseal_test(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaisesRegex(ValueError,'Selection required'):
                freeze('test',ROOT/'data/pipeline_repair_v1',Path(d)/'freeze.json')

    def test_freeze_binds_source_and_input_order(self):
        with tempfile.TemporaryDirectory() as d:
            f=freeze('dev',ROOT/'data/pipeline_repair_v1',Path(d)/'freeze.json')
            self.assertEqual(len(validate_freeze(f)),56)
            f['ids'].reverse()
            with self.assertRaisesRegex(ValueError,'order/IDs'): validate_freeze(f)


class SemanticTests(unittest.TestCase):
    def load_review(self):
        root=ROOT/'reports/pipeline_repair_20261130'
        return read(root/'agent_baseline.packet.json'),read(root/'agent_baseline.review.json')

    def test_empty_and_uncertain_predictions_remain_in_denominators(self):
        p,r=self.load_review(); m=semantic_summary(p,r)
        c=m['agent_semantic_metrics']['E']['counts']
        self.assertEqual(c['gold_facts'],81)
        self.assertEqual(c['gold_qualifiers'],154)
        self.assertEqual(c['raw_predictions'],67)
        self.assertEqual(c['samples_without_consumed_predictions'],10)
        self.assertGreater(c['possibly_covered_facts'],0)
        self.assertIsNone(m['human_semantic_metrics'])
        self.assertEqual(m['agent_semantic_metrics']['E'],m['agent_semantic_metrics']['F'])

    def test_omission_or_nonliteral_evidence_cannot_pass(self):
        p,r=self.load_review()
        r['items'][0]['uncovered_fact_ids']=[]
        with self.assertRaisesRegex(ValueError,'Omission'): validate_review(p,r)
        p,r=self.load_review()
        r['items'][0]['predictions'][0]['evidence']=['not in original source']
        with self.assertRaisesRegex(ValueError,'Nonliteral'): validate_review(p,r)

    def test_duplicate_fact_credit_rejected(self):
        p,r=self.load_review()
        r['items'][0]['predictions'][0]['fact_ids']=['f1','f1']
        with self.assertRaisesRegex(ValueError,'fact mapping'): validate_review(p,r)


if __name__=='__main__': unittest.main()
