import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from next_eval.common import ROOT,read
from pipeline_rounds.backend import AdjustmentBackend,ReplayAdjustmentBackend
from pipeline_rounds.round2 import parse_review
from pipeline_rounds.runner import freeze,validate_freeze,sources
from tests.test_next_evaluation import generation

ROW={'id':'toy','text':'Ada bought two boats in May.',
     'context':{'claim_date':'2020-01-01','speaker':None,'location_ISO_code':None},
     'evidence':[{'question':'Did Ada buy two boats in May?','answer':'Yes','url':'https://example.invalid/hidden'}]}
GOOD=json.dumps([{'quote':ROW['text'],'proposition':None,'context_quotes':[]}])
APPROVE=json.dumps({'verdict':'TRUE','evidence_id':'E1','quote':'Yes'})


class Script(AdjustmentBackend):
    def __init__(self,decisions,review=APPROVE,extracts=None):
        super().__init__(adjustment=2)
        self.decisions=list(decisions);self.review=review
        self.extracts=list(extracts or [GOOD]);self.requests=[]

    def generate(self,system,request,role):
        self.requests.append((system,copy.deepcopy(request),role))
        text=self.extracts.pop(0) if role=='extract' else self.review if role=='feedback' else self.decisions.pop(0)
        eos=True
        if isinstance(text,tuple): text,eos=text
        return generation(system,request,role,text,eos)


class ArbitrationTests(unittest.TestCase):
    def test_P1_preserves_definite_direct_and_P2_may_change_with_citation(self):
        p1=Script(['FALSE','TRUE']).run(ROW,'P1')
        self.assertEqual(p1['verdict'],'REFUTED')
        self.assertEqual(p1['termination_reason'],'definite_direct_preserved')
        self.assertNotIn('feedback',[c['role'] for c in p1['calls']])
        p2=Script(['FALSE','TRUE']).run(ROW,'P2')
        self.assertEqual(p2['verdict'],'SUPPORTED')
        self.assertEqual(p2['decision_source'],'candidate')
        self.assertTrue(p2['evidence_review']['approved'])
        index=p2['model_label_source_call_index']
        self.assertEqual(p2['generation'],p2['calls'][index]['generation'])
        ReplayAdjustmentBackend(p1,2).check(ROW,'P1')
        ReplayAdjustmentBackend(p2,2).check(ROW,'P2')

    def test_abstention_rescue_and_nonbinary_candidate_retention(self):
        r=Script(['UNKNOWN','TRUE']).run(ROW,'P1')
        self.assertEqual(r['verdict'],'SUPPORTED')
        self.assertFalse(r['direct_retained'])
        r=Script(['TRUE','UNKNOWN']).run(ROW,'P2')
        self.assertEqual(r['verdict'],'SUPPORTED')
        self.assertTrue(r['direct_retained'])
        self.assertIsNone(r['evidence_review'])

    def test_review_rejects_invention_question_only_wrong_id_wrong_label_and_truncation(self):
        cases=[
            'not JSON',
            json.dumps({'verdict':'TRUE','evidence_id':'E1','quote':'invented'}),
            json.dumps({'verdict':'TRUE','evidence_id':'E1','quote':'two boats'}),
            json.dumps({'verdict':'TRUE','evidence_id':'E9','quote':'Yes'}),
            json.dumps({'verdict':'FALSE','evidence_id':'E1','quote':'Yes'}),
            json.dumps({'verdict':None,'evidence_id':None,'quote':None}),
            (APPROVE,False),
        ]
        for value in cases:
            with self.subTest(review=value):
                r=Script(['FALSE','TRUE'],value).run(ROW,'P2')
                self.assertEqual(r['verdict'],'REFUTED')
                self.assertTrue(r['direct_retained'])
                self.assertEqual(r['generation'],r['calls'][0]['generation'])
                ReplayAdjustmentBackend(r,2).check(ROW,'P2')

    def test_agreement_requires_no_review_and_invalid_extraction_has_no_semantic_credit(self):
        r=Script(['TRUE','TRUE']).run(ROW,'P2')
        self.assertEqual(r['termination_reason'],'agreement')
        self.assertIsNone(r['evidence_review'])
        r=Script(['TRUE','TRUE'],extracts=['invalid','invalid']).run(ROW,'P2')
        self.assertTrue(r['fallback_to_D'])
        self.assertEqual(r['termination_reason'],'invalid_extraction')
        self.assertEqual(r['extraction_attempts'],2)
        self.assertFalse(any(s['analysis_consumed'] for s in r['rounds']))
        ReplayAdjustmentBackend(r,2).check(ROW,'P2')

    def test_literal_short_answer_is_allowed_but_all_metadata_stays_outside_prompts(self):
        b=Script(['UNKNOWN','TRUE']);r=b.run(ROW,'P2')
        self.assertTrue(r['evidence_review']['approved'])
        for system,request,role in b.requests:
            raw=json.dumps(request)
            self.assertNotIn('example.invalid',raw)
            self.assertNotIn('"gold"',raw)
            self.assertNotIn('"id": "toy"',raw)

    def test_replay_rejects_forged_final_provenance(self):
        r=Script(['UNKNOWN','TRUE']).run(ROW,'P2')
        r['model_label_source_call_index']=0
        with self.assertRaisesRegex(ValueError,'Control-flow'):
            ReplayAdjustmentBackend(r,2).check(ROW,'P2')


class VersionTests(unittest.TestCase):
    def test_adding_round2_keeps_round1_contract_valid(self):
        p=ROOT/'work/pipeline_adjustments_20261130/round1.dev.freeze.json'
        if p.exists():
            validate_freeze(read(p))
        self.assertNotIn('pipeline_rounds/round2.py',sources(1))
        self.assertIn('pipeline_rounds/round2.py',sources(2))

    def test_round2_cannot_follow_an_eligible_round(self):
        with tempfile.TemporaryDirectory() as d:
            with patch('pipeline_rounds.metrics.validate_selection',return_value={'adjustment':1,'selected_arm':'P1'}):
                with self.assertRaisesRegex(ValueError,'Stop at first eligible'):
                    freeze('dev',ROOT/'data/pipeline_repair_v1',Path(d)/'freeze.json',
                           adjustment=2,prior_selection_path=Path(d)/'selection.json')


if __name__=='__main__': unittest.main()
