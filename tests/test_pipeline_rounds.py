import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from accuracy_claims import parse_extraction
from next_eval.backend import JUDGE,payload
from next_eval.common import ROOT,read
from benchmark_eval.runner import validate_freeze as validate_original_freeze
from pipeline_rounds.backend import AdjustmentBackend,ReplayAdjustmentBackend
from pipeline_rounds.round1 import completeness_issues
from pipeline_rounds.runner import freeze,validate_freeze,sources
from tests.test_next_evaluation import generation


ROW={'id':'toy','text':'Alice said sales did not fall by 2% in May.',
     'context':{'claim_date':'2020-01-01','speaker':None,'location_ISO_code':None},'evidence':[]}


def quote(text,proposition=None,context=None):
    return {'quote':text,'proposition':proposition,'context_quotes':context or []}


class Script(AdjustmentBackend):
    def __init__(self,extracts):
        super().__init__(adjustment=1)
        self.extracts=list(extracts)
        self.requests=[]

    def generate(self,system,request,role):
        self.requests.append((system,copy.deepcopy(request),role))
        text=self.extracts.pop(0) if role=='extract' else 'NO_ISSUE' if role=='feedback' else 'TRUE'
        eos=True
        if isinstance(text,tuple): text,eos=text
        return generation(system,request,role,text,eos)


class PreservationTests(unittest.TestCase):
    def test_source_qualifier_attribution_and_negation_omissions_trigger_repair(self):
        fragments=['sales did not fall by 2% in May.','Alice said sales','Alice said sales did not fall']
        for fragment in fragments:
            with self.subTest(fragment=fragment):
                raw=json.dumps([quote(fragment)])
                e=parse_extraction(ROW['text'],raw)
                self.assertTrue(any(x.startswith('uncovered_source_span:') for x in completeness_issues(ROW['text'],e)))
                b=Script([raw,json.dumps([quote(ROW['text'])])])
                r=b.run(ROW,'P1')
                self.assertEqual(r['extraction_attempts'],2)
                self.assertFalse(r['fallback_to_D'])
                self.assertFalse(r['rounds'][0]['analysis_consumed'])
                self.assertEqual(len(r['rounds'][1]['checks']),1)
                ReplayAdjustmentBackend(r,1).check(ROW,'P1')

    def test_fallback_is_exact_direct_payload_without_partial_analysis(self):
        fragment=json.dumps([quote('sales did not fall')])
        b=Script([fragment,fragment]);r=b.run(ROW,'P2')
        self.assertTrue(r['fallback_to_D'])
        self.assertEqual(b.requests[-1],(JUDGE,payload(ROW,'D'),'decision'))
        self.assertEqual([c['role'] for c in r['calls']],['extract','extract','decision'])
        ReplayAdjustmentBackend(r,1).check(ROW,'P2')

    def test_claims_only_condition_omits_verifier_advice(self):
        raw=json.dumps([quote(ROW['text'])])
        p1,p2=Script([raw]).run(ROW,'P1'),Script([raw]).run(ROW,'P2')
        self.assertEqual(p1['extraction'],p2['extraction'])
        self.assertIn('verify',[c['role'] for c in p1['calls']])
        self.assertNotIn('verify',[c['role'] for c in p2['calls']])
        request=json.loads(p2['generation']['messages'][1]['content'])
        self.assertEqual(set(request['untrusted_analysis']),{'claims'})
        self.assertEqual(request['statement'],ROW['text'])
        ReplayAdjustmentBackend(p2,1).check(ROW,'P2')

    def test_rewrite_or_detached_fragment_cannot_bypass_full_coverage(self):
        source='Alice bought two boats and four cars.'
        cases=[
            [quote(source,'Alice bought ten boats and four cars.')],
            [quote('Alice bought two boats'),quote('and four cars.')],
            [quote(source,None,['Alice'])],
        ]
        for items in cases:
            e=parse_extraction(source,json.dumps(items))
            self.assertTrue(completeness_issues(source,e))

    def test_time_prefix_and_unicode_are_not_automatically_fragments(self):
        for source in ('In May, Zoë bought 2 boats.','Since 2020, Alice has owned two boats.',
                       'According to Ada, sales did not fall.','艾达说销量没有下降。'):
            e=parse_extraction(source,json.dumps([quote(source)]))
            self.assertEqual(completeness_issues(source,e),[])

    def test_invalid_outputs_truncation_duplicates_and_budget(self):
        raw=json.dumps([quote(ROW['text'])])
        for bad in ['not JSON','[]',json.dumps([quote(ROW['text'])]*2),(raw,False)]:
            b=Script([bad,bad]);r=b.run(ROW,'P1')
            self.assertTrue(r['fallback_to_D'])
            self.assertEqual(r['extraction_attempts'],2)
            self.assertNotIn('verify',[c['role'] for c in r['calls']])

    def test_replay_rejects_label_and_prompt_injection(self):
        r=Script([json.dumps([quote(ROW['text'])])]).run(ROW,'P2')
        altered=copy.deepcopy(r)
        req=json.loads(altered['calls'][0]['generation']['messages'][1]['content'])
        req['gold']='SUPPORTED'
        altered['calls'][0]['generation']['messages'][1]['content']=json.dumps(req)
        with self.assertRaisesRegex(ValueError,'Prompt/order'):
            ReplayAdjustmentBackend(altered,1).check(ROW,'P2')
        altered=copy.deepcopy(r);altered['fallback_to_D']=True
        with self.assertRaisesRegex(ValueError,'Control-flow'):
            ReplayAdjustmentBackend(altered,1).check(ROW,'P2')


class FreezeTests(unittest.TestCase):
    def test_round_budget_test_gate_and_source_freeze(self):
        with tempfile.TemporaryDirectory() as d:
            f=freeze('dev',ROOT/'data/pipeline_repair_v1',Path(d)/'dev.json',adjustment=1)
            self.assertEqual(len(validate_freeze(f)),56)
            self.assertNotIn('pipeline_rounds/round2.py',sources(1))
            tampered=copy.deepcopy(f);tampered['files_sha256']['pipeline_rounds/round1.py']='bad'
            with self.assertRaisesRegex(ValueError,'Code/protocol'): validate_freeze(tampered)
            for adjustment in (0,3):
                with self.assertRaises(ValueError):
                    freeze('dev',ROOT/'data/pipeline_repair_v1',Path(d)/'bad.json',adjustment=adjustment)
            with self.assertRaisesRegex(ValueError,'requires completed'):
                freeze('dev',ROOT/'data/pipeline_repair_v1',Path(d)/'round2.json',adjustment=2)
            with self.assertRaisesRegex(ValueError,'Selection required'):
                freeze('test',ROOT/'data/pipeline_repair_v1',Path(d)/'test.json',adjustment=1)

    def test_existing_execution_contract_is_unchanged(self):
        p=ROOT/'work/pipeline_repair_20261130/dev_v1.freeze.json'
        if p.exists():
            self.assertEqual(len(validate_original_freeze(read(p))),56)
        else:
            self.skipTest('Local historical freeze is intentionally private')


if __name__=='__main__': unittest.main()
