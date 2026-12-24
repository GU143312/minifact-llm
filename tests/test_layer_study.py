import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import layer_study as study
from evidence_selection.policy import Backend
from next_eval.common import ROOT,read
from tests.test_next_evaluation import generation

ROW={'id':'PRIVATE-ID','text':'Ada bought two boats in May.',
     'context':{'claim_date':'2020-01-01','speaker':None,'location_ISO_code':None},
     'evidence':[{'question':'How many boats?','answer':'Two','url':'https://hidden.invalid'},
                 {'question':'When?','answer':'In May','url':'https://hidden.invalid'}],
     'automatic_claims':[{'quote':'two boats','proposition':'Ada bought two boats.'}],
     'checked':{'checked_claims':[{'quote':'Ada bought two boats in May.','proposition':'Ada bought two boats in May.'}],
                'checked_evidence_ids':['E1','E2'],'verification_target':'Ada bought two boats in May.',
                'ambiguity_flag':'clear','agent_note':'Do not pass this rationale'}}


class Script(Backend):
    def __init__(self,text='TRUE'):
        super().__init__();self.text=text;self.requests=[];self.selected={'PRIVATE-ID':['E1']}

    def generate(self,system,request,role):
        self.requests.append((system,copy.deepcopy(request),role))
        return generation(system,request,role,self.text)

    def run(self,row,arm):return study.run_arm(self,row,arm,self.selected)


class LayerTests(unittest.TestCase):
    def test_factorial_cells_change_only_registered_fields(self):
        requests={}
        for arm in study.PROTOCOL['diagnostic_arms']:
            b=Script();result=b.run(ROW,arm)
            requests[arm]=b.requests[-1][1]
            study.ReplayStudy(result,b.selected).check(ROW,arm)
            self.assertEqual(len(result['calls']),1)
            self.assertEqual(result['generation'],result['calls'][0]['generation'])
        aa,ra,ar,rr,t=(requests[a] for a in ('AA','RA','AR','RR','T'))
        self.assertEqual({k:v for k,v in aa.items() if k!='untrusted_claims'},
                         {k:v for k,v in ra.items() if k!='untrusted_claims'})
        self.assertEqual({k:v for k,v in aa.items() if k!='evidence'},
                         {k:v for k,v in ar.items() if k!='evidence'})
        self.assertEqual(rr['untrusted_claims'],ra['untrusted_claims'])
        self.assertEqual(rr['evidence'],ar['evidence'])
        self.assertEqual({k:v for k,v in t.items() if k!='verification_target'},rr)

    def test_labels_rationales_urls_and_ids_cannot_enter_diagnostic_prompt(self):
        row=copy.deepcopy(ROW);row['gold']='SECRET';row['checked']['gold']='SECRET'
        for arm in ('Q','AA','RA','AR','RR','T'):
            b=Script('{"evidence_ids":[]}' if arm=='Q' else 'UNKNOWN');b.run(row,arm)
            raw=json.dumps(b.requests)
            for secret in ('SECRET','hidden.invalid','PRIVATE-ID','Do not pass this rationale','ambiguity_flag'):
                self.assertNotIn(secret,raw)

    def test_selector_uses_no_candidate_label_or_checked_reference(self):
        b=Script('{"evidence_ids":["E2","E1"]}');r=b.run(ROW,'Q')
        self.assertEqual(set(b.requests[0][1]),{'statement','context','evidence'})
        self.assertEqual(r['selection']['evidence_ids'],['E2','E1'])
        study.ReplayStudy(r,{}).check(ROW,'Q')

    def test_invalid_selection_never_consumed(self):
        evidence=[{'id':'E1'},{'id':'E2'}]
        cases=['bad','[]','{"evidence_ids":["E1","E1"]}','{"evidence_ids":["E3"]}',
               '{"evidence_ids":[1]}','{"evidence_ids":["E1"],"verdict":"TRUE"}',
               '{"evidence_ids":["E1","E2","E3","E4","E5"]}']
        for text in cases:
            r=study.parse_ids({'raw_response':text,'ended_with_eos':True},evidence)
            self.assertFalse(r['valid']);self.assertEqual(r['evidence_ids'],[])
        r=study.parse_ids({'raw_response':'{"evidence_ids":["E1"]}','ended_with_eos':False},evidence)
        self.assertEqual(r['error'],'missing_eos')

    def test_no_evidence_is_not_silently_replaced_by_all_qa(self):
        b=Script('UNKNOWN');b.selected={'PRIVATE-ID':[]}
        r=b.run(ROW,'AA')
        self.assertEqual(b.requests[0][1]['evidence'],[])
        self.assertEqual(r['verdict'],'NOT_ENOUGH_INFO')

    def test_test_candidate_delegates_to_exact_historical_H(self):
        sentinel={'unchanged':True}
        with patch.object(Backend,'run',return_value=sentinel) as old:
            self.assertIs(study.run_arm(object(),ROW,'H',{}),sentinel)
            old.assert_called_once()

    def test_balanced_halves_are_fixed_disjoint_and_exhaustive(self):
        gold={f'{label}-{i}':label for label in ('SUPPORTED','REFUTED') for i in range(60)}
        h=study.halves(gold)
        self.assertEqual(h,study.halves(dict(reversed(list(gold.items())))))
        self.assertFalse(set(h[0])&set(h[1]))
        self.assertEqual(set(h[0]+h[1]),set(gold))
        for ids in h:self.assertEqual([sum(gold[i]==v for i in ids) for v in ('SUPPORTED','REFUTED')],[30,30])

    def test_stability_requires_gain_uncertainty_risks_and_both_halves(self):
        c={'accuracy':.8,'false_negative_rate':.05,'missed_error_rate_including_abstentions':.1,'false_positive_rate':.1}
        m={'arms':{a:{'classification':copy.deepcopy(c)} for a in ('D','H')},
           'paired_comparisons':{'H-D':{'accuracy_gain':.05,'ci95':[.01,.1]}},
           'halves':[{'H_minus_D':{'accuracy_gain':.01}},{'H_minus_D':{'accuracy_gain':.09}}]}
        self.assertTrue(study.stability(m)['established_in_this_study'])
        for key in study.RISKS:
            bad=copy.deepcopy(m);bad['arms']['H']['classification'][key]+=.001
            self.assertFalse(study.stability(bad)['established_in_this_study'])
        for field,value in (('accuracy_gain',.049),('ci95',[0,.1])):
            bad=copy.deepcopy(m);bad['paired_comparisons']['H-D'][field]=value
            self.assertFalse(study.stability(bad)['established_in_this_study'])
        bad=copy.deepcopy(m);bad['halves'][0]['H_minus_D']['accuracy_gain']=0
        self.assertFalse(study.stability(bad)['established_in_this_study'])

    def test_curation_reference_has_exact_spans_and_no_new_test_cases(self):
        refs=read(ROOT/study.REFERENCE)['cases']
        rows={r['id']:r for r in read(ROOT/'data/pipeline_repair_v1/dev.inputs.json')}
        tests={r['id'] for r in read(ROOT/'data/pipeline_repair_v1/test.inputs.json')}
        self.assertEqual(len(refs),12)
        self.assertFalse({r['id'] for r in refs}&tests)
        for r in refs:
            for f in r['checked_claims']:
                self.assertEqual(rows[r['id']]['text'][f['start_idx']:f['end_idx']],f['quote'])


if __name__=='__main__':unittest.main()
