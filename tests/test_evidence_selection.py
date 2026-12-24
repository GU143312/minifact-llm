import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from evidence_selection.policy import Backend, Replay, SELECT, CHECK, parse_selection
from evidence_selection.runner import JournalBackend, freeze, validate, sources
from evidence_selection.metrics import choose
from next_eval.common import ROOT, read, write_new
from next_eval.backend import payload
from pipeline_rounds.round2 import REVIEW
from tests.test_next_evaluation import generation
from tests.test_pipeline_round2 import ROW, GOOD, APPROVE

SELECTED = json.dumps({'verdict':'TRUE','evidence_ids':['E1']})


class Script(Backend):
    def __init__(self,decisions,selection=SELECTED,extracts=None):
        super().__init__()
        self.decisions=list(decisions)
        self.selection=selection
        self.extracts=list(extracts or [GOOD])
        self.requests=[]

    def generate(self,system,request,role):
        self.requests.append((system,copy.deepcopy(request),role))
        text=self.extracts.pop(0) if role=='extract' else self.selection if role=='feedback' else self.decisions.pop(0)
        eos=True
        if isinstance(text,tuple): text,eos=text
        return generation(system,request,role,text,eos)


class SelectionTests(unittest.TestCase):
    def test_hidden_control_is_only_the_missing_direct_label(self):
        b=Script(['FALSE','TRUE'],APPROVE)
        r=b.run(ROW,'H')
        system,request,role=b.requests[-1]
        self.assertEqual(system,REVIEW)
        self.assertNotIn('direct_label',request)
        self.assertEqual(set(request),{'statement','context','evidence','proposed_label','proposed_claims'})
        self.assertEqual(r['verdict'],'SUPPORTED')
        self.assertEqual(r['generation'],r['calls'][r['model_label_source_call_index']]['generation'])
        Replay(r).check(ROW,'H')

    def test_selected_check_sees_full_qa_without_labels_or_analyses(self):
        b=Script(['FALSE','TRUE','TRUE'])
        r=b.run(ROW,'S')
        self.assertEqual(b.requests[-2][0],SELECT)
        system,request,role=b.requests[-1]
        self.assertEqual(system,CHECK)
        self.assertEqual(set(request),{'statement','context','evidence'})
        self.assertEqual(request,payload(ROW,'D'))
        self.assertEqual(r['decision_source'],'selected_evidence_check')
        self.assertEqual(r['generation'],r['calls'][-1]['generation'])
        self.assertEqual([c['role'] for c in r['calls']],['decision','extract','decision','feedback','verify'])
        Replay(r).check(ROW,'S')

    def test_full_questions_and_answers_preserve_comparison_attribution_and_time(self):
        evidence=[{'id':'E1','question':'Who said this, and when?',
                   'answer':'Ada said the event did not happen between May 2019 and June 2020. '+('detail '*40)},
                  {'id':'E2','question':'How many in the comparison group?',
                   'answer':'Only the public subset: 9600, versus 47500 across all institutions.'}]
        g={'raw_response':json.dumps({'verdict':'FALSE','evidence_ids':['E2','E1']}),'ended_with_eos':True}
        r=parse_selection(g,evidence,'FALSE')
        self.assertTrue(r['valid'])
        for selected,original in zip(r['selected'],reversed(evidence)):
            self.assertEqual(selected['question'],original['question'])
            self.assertEqual(selected['answer'],original['answer'])
            self.assertEqual(original['answer'][selected['answer_start_idx']:selected['answer_end_idx']],selected['answer'])

    def test_invalid_ids_and_malformed_or_truncated_output_never_trigger_check(self):
        cases=['junk','[]',json.dumps({'verdict':'TRUE','evidence_ids':[]}),
               json.dumps({'verdict':'TRUE','evidence_ids':['E1','E1']}),
               json.dumps({'verdict':'TRUE','evidence_ids':['E8']}),
               json.dumps({'verdict':'TRUE','evidence_ids':[{}]}),
               json.dumps({'verdict':'TRUE','evidence_ids':['E1']*5}),
               json.dumps({'verdict':'FALSE','evidence_ids':['E1']}),
               json.dumps({'verdict':None,'evidence_ids':None}),
               json.dumps({'verdict':'TRUE','evidence_ids':['E1'],'extra':True}),
               (SELECTED,False)]
        for value in cases:
            with self.subTest(selection=value):
                r=Script(['FALSE','TRUE'],value).run(ROW,'S')
                self.assertEqual(r['verdict'],'REFUTED')
                self.assertTrue(r['direct_retained'])
                self.assertIsNone(r['evidence_verification'])
                Replay(r).check(ROW,'S')

    def test_check_disagreement_unknown_invalid_and_truncation_retain_direct(self):
        for answer in ('FALSE','UNKNOWN','TRUE because yes',('TRUE',False)):
            with self.subTest(answer=answer):
                r=Script(['FALSE','TRUE',answer]).run(ROW,'S')
                self.assertEqual(r['verdict'],'REFUTED')
                self.assertEqual(r['generation'],r['calls'][0]['generation'])
                self.assertEqual(r['termination_reason'],'selected_evidence_did_not_confirm')
                Replay(r).check(ROW,'S')

    def test_no_review_on_agreement_nonbinary_or_failed_extraction(self):
        cases=[Script(['TRUE','TRUE']),Script(['TRUE','UNKNOWN']),
               Script(['TRUE','TRUE'],extracts=['junk','junk'])]
        for b in cases:
            r=b.run(ROW,'S')
            self.assertEqual(r['verdict'],'SUPPORTED')
            self.assertIsNone(r['evidence_review'])
            self.assertLessEqual(r['extraction_attempts'],2)
            Replay(r).check(ROW,'S')

    def test_prompt_metadata_isolation_and_forged_provenance_rejection(self):
        b=Script(['UNKNOWN','TRUE','TRUE'])
        r=b.run(ROW,'S')
        for _,request,_ in b.requests:
            text=json.dumps(request)
            self.assertNotIn('example.invalid',text)
            self.assertNotIn('"gold"',text)
            self.assertNotIn('"id": "toy"',text)
        r['model_label_source_call_index']=0
        with self.assertRaisesRegex(ValueError,'Control-flow'): Replay(r).check(ROW,'S')


class GateTests(unittest.TestCase):
    def metrics(self):
        c={'accuracy':.625,'false_negative_rate':4/28,
           'missed_error_rate_including_abstentions':9/28,'false_positive_rate':4/28}
        return {'arms':{a:{'classification':copy.deepcopy(c)} for a in ('D','F','H','S')}}

    def test_only_S_with_strict_gain_and_all_risks_can_qualify(self):
        m=self.metrics()
        m['arms']['H']['classification']['accuracy']=1
        self.assertIsNone(choose(m)['selected_arm'])
        m['arms']['S']['classification']['accuracy']=36/56
        self.assertEqual(choose(m)['selected_arm'],'S')
        for key in ('false_negative_rate','missed_error_rate_including_abstentions','false_positive_rate'):
            bad=copy.deepcopy(m)
            bad['arms']['S']['classification'][key]+=1e-9
            self.assertIsNone(choose(bad)['selected_arm'])

    def test_test_and_semantic_freeze_require_qualified_selection(self):
        with tempfile.TemporaryDirectory() as d:
            for stage in ('test','semantic'):
                with patch('evidence_selection.metrics.validate_selection',return_value={'selected_arm':None}):
                    with self.assertRaisesRegex(ValueError,'No qualified'):
                        freeze(stage,Path(d)/'f.json',Path(d)/'s.json')

    def test_freeze_binds_65_files_and_rejects_edited_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            f=freeze('dev',Path(d)/'f.json')
            self.assertEqual(len(f['sources_sha256']),65)
            self.assertEqual(len(validate(f)),56)
            f['inputs_sha256']='wrong'
            with self.assertRaisesRegex(ValueError,'Input/gold'): validate(f)

    def test_old_58_file_contract_unchanged(self):
        p=ROOT/'reports/review_diagnostic_run_20261130/source_contract.json'
        # Local historical freeze has the canonical exact bytes; CI still checks inclusion.
        from review_diagnostic import sources as old
        self.assertEqual(len(old()),58)
        self.assertTrue(all(sources()[k]==v for k,v in old().items()))


class JournalTests(unittest.TestCase):
    def test_completed_call_replays_without_generation_and_rejects_changed_prompt(self):
        torch=MagicMock()
        torch.cuda.max_memory_allocated.return_value=123
        g=generation('sys',{'text':'x'},'feedback','{}')
        base=MagicMock()
        base._generate.return_value=g
        with tempfile.TemporaryDirectory() as d:
            folder=Path(d)
            b=JournalBackend(base,folder,torch)
            self.assertEqual(b.generate('sys',{'text':'x'},'feedback'),g)
            base._generate.assert_called_once()
            base._generate.reset_mock()
            resumed=JournalBackend(base,folder,torch)
            self.assertEqual(resumed.generate('sys',{'text':'x'},'feedback'),g)
            base._generate.assert_not_called()
            changed=JournalBackend(base,folder,torch)
            with self.assertRaisesRegex(ValueError,'Resume prompt'): changed.generate('changed',{'text':'x'},'feedback')

    def test_pending_and_nonprefix_journals_are_not_regenerated(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'call_000.pending'
            write_new(p,{})
            with self.assertRaisesRegex(ValueError,'Pending'): JournalBackend(None,Path(d),None)
        with tempfile.TemporaryDirectory() as d:
            write_new(Path(d)/'call_001.json',{})
            with self.assertRaisesRegex(ValueError,'Non-prefix'): JournalBackend(None,Path(d),None)


if __name__=='__main__': unittest.main()
