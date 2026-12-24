import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import review_diagnostic as study


def fixture():
    inputs=[];results=[];eligible=[];excluded=[]
    for i in range(56):
        row={'id':f'case-{i}','text':'Ada bought two boats in May.',
             'context':{'claim_date':'2020-01-01','speaker':None,'location_ISO_code':None},
             'evidence':[{'question':'Did Ada buy two boats in May?','answer':'Yes','url':'https://example.invalid/secret'}]}
        inputs.append(row)
        direct='SUPPORTED' if i<7 else 'REFUTED'
        candidate='REFUTED' if i<47 else 'NOT_ENOUGH_INFO'
        request={**study.payload(row,'D'),'direct_label':study.LABELS[direct],
                 'proposed_label':study.LABELS[candidate],
                 'proposed_claims':[{'quote':row['text'],'proposition':row['text']}]}
        proposal={'fallback_to_D':37<=i<47,'candidate_verdict':candidate,
                  'extraction':{'accepted':[{'claim':row['text'],'proposition':row['text']}]},
                  'evidence_review':{} if i<7 else None,
                  'calls':[{'generation':{'messages':study.messages(study.REVIEW,request)}}]}
        results.append({'id':row['id'],'source':row['text'],
                        'arms':{'D':{'raw_label':study.LABELS[direct],'verdict':direct},'P2':proposal}})
        if i<37:
            eligible.append({'id':row['id'],'direct_verdict':direct,'candidate_verdict':candidate,
                             'disagreement':i<7,'gold':'REFUTED' if i<5 or i>=7 else 'SUPPORTED'})
        else:excluded.append({'id':row['id'],'reason':'invalid_extraction' if i<47 else 'candidate_abstained_or_invalid'})
    return {'results':results},inputs,{'eligible':eligible,'excluded':excluded}


def gen(text,eos=True):return {'raw_response':text,'ended_with_eos':eos}


class InputTests(unittest.TestCase):
    def test_census_and_no_gold_or_source_url_in_requests(self):
        previous,inputs,inventory=fixture();rows=study.derive_rows(previous,inputs,inventory)
        self.assertEqual(len(rows),37)
        self.assertEqual(sum(r['historical_A'] is not None for r in rows),7)
        for row in rows:
            self.assertEqual(set(row['request']),{'statement','context','evidence','direct_label','proposed_label','proposed_claims'})
            self.assertNotIn('secret',json.dumps(row['request']))
            self.assertNotIn('gold',row['request'])

    def test_conditions_change_only_the_planned_factors(self):
        rows=study.derive_rows(*fixture());row=rows[0];original=copy.deepcopy(row)
        a,b,c,d=[study.condition(row,x) for x in study.CELLS]
        self.assertEqual(a[0],b[0]);self.assertEqual(c[0],d[0]);self.assertEqual(a[1],c[1]);self.assertEqual(b[1],d[1])
        self.assertEqual(b[1],{k:v for k,v in a[1].items() if k!='direct_label'})
        self.assertEqual(row,original)
        self.assertEqual(a[0],study.REVIEW)
        self.assertTrue(c[0].startswith(study.PREFIX))

    def test_tampered_history_and_inventory_are_rejected(self):
        for field in ('source','message','inventory','excluded'):
            p,i,v=fixture()
            if field=='source':p['results'][0]['source']='different'
            if field=='message':p['results'][0]['arms']['P2']['calls'][0]['generation']['messages'][1]['content']='{}'
            if field=='inventory':v['eligible'][0]['candidate_verdict']='SUPPORTED'
            if field=='excluded':v['excluded'].pop()
            with self.subTest(field=field),self.assertRaises(ValueError):study.derive_rows(p,i,v)

    def test_prefix_rejects_missing_reordered_and_duplicate_calls(self):
        rows=study.derive_rows(*fixture())
        records=[{'index':n,'id':r['id'],'cell':c} for n,(r,c) in enumerate(study.schedule(rows))]
        study.check_prefix(records[:3],rows)
        study.check_prefix(records,rows,True)
        for bad in (records[1:],records[:1]*2,records[:-1]):
            with self.subTest(length=len(bad)),self.assertRaises(ValueError):study.check_prefix(bad,rows,True)


class ParsingTests(unittest.TestCase):
    def setUp(self):self.request=study.derive_rows(*fixture())[0]['request']

    def test_valid_abstention_is_distinct_from_invalid_json(self):
        result=study.parse(gen('{"verdict":null,"evidence_id":null,"quote":null}'),self.request,'A')
        self.assertTrue(result['valid']);self.assertEqual(result['behavior'],'abstain')
        self.assertEqual(study.parse(gen('not JSON'),self.request,'A')['behavior'],'invalid')

    def test_exact_quote_and_eos_required_for_json_approval(self):
        value={'verdict':'FALSE','evidence_id':'E1','quote':'Yes'}
        self.assertEqual(study.parse(gen(json.dumps(value)),self.request,'A')['behavior'],'approve')
        for field,replacement in (('quote','invented'),('evidence_id','E2'),('verdict','TRUE')):
            bad={**value,field:replacement}
            self.assertEqual(study.parse(gen(json.dumps(bad)),self.request,'B')['behavior'],'invalid')
        self.assertEqual(study.parse(gen(json.dumps(value),False),self.request,'B')['behavior'],'invalid')

    def test_label_only_rejection_abstention_and_strict_format(self):
        for value,behavior in [('FALSE','approve'),('TRUE','reject'),('UNKNOWN','abstain'),('FALSE because yes','invalid'),('false','invalid')]:
            with self.subTest(value=value):self.assertEqual(study.parse(gen(value),self.request,'C')['behavior'],behavior)
        self.assertEqual(study.parse(gen('FALSE',False),self.request,'D')['behavior'],'invalid')


class StorageTests(unittest.TestCase):
    def test_call_is_write_once_and_rename_retry_does_not_regenerate(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'call.json';original=Path.replace;attempts=[]
            def replace(src,dest):
                attempts.append(1)
                if len(attempts)==1:raise PermissionError('busy')
                return original(src,dest)
            with patch.object(Path,'replace',replace),patch.object(study.time,'sleep'):
                study.save_call(path,{'observed':'one generation'})
            self.assertEqual(len(attempts),2);self.assertEqual(study.read(path),{'observed':'one generation'})
            with self.assertRaises(ValueError):study.save_call(path,{'different':True})

    def test_failed_io_keeps_pending_evidence_and_blocks_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'call.json'
            with patch.object(Path,'replace',side_effect=PermissionError('busy')),patch.object(study.time,'sleep'):
                with self.assertRaises(PermissionError):study.save_call(path,{'observed':1})
            self.assertEqual(study.read(path.with_suffix('.pending')),{'observed':1})
            with self.assertRaises(ValueError):study.save_call(path,{'observed':2})


class MetricsTests(unittest.TestCase):
    def records(self):
        _,_,inventory=fixture();records=[]
        for row in inventory['eligible']:
            for cell in study.CELLS:
                approved=cell=='C' and row['id']=='case-0'
                records.append({'id':row['id'],'cell':cell,'elapsed_seconds':1,
                    'parsed':{'valid':True,'behavior':'approve' if approved else 'abstain','citation':None},
                    'generation':{'raw_response':'FALSE' if approved else 'UNKNOWN','ended_with_eos':True,
                                  'prompt_input_ids':[1]*10,'generated_token_ids':[2,3],
                                  'mean_nonspecial_generated_logprob':-.1}})
        return records,inventory

    def test_strata_denominators_and_diagnostic_signal(self):
        records,inventory=self.records();m=study.summarize(records,inventory)
        self.assertEqual(m['cells']['C']['disagreement']['correct_proposals'],5)
        self.assertEqual(m['cells']['C']['disagreement']['wrong_proposals'],2)
        self.assertEqual(m['cells']['C']['agreement']['samples'],30)
        self.assertEqual(m['diagnostic_signal'],{'B':False,'C':True,'D':False})
        self.assertIsNone(m['cells']['C']['all']['exact_approved_citations'])
        self.assertFalse(m['test_may_run'])

    def test_new_wrong_approval_prevents_signal(self):
        records,inventory=self.records()
        next(r for r in records if r['id']=='case-5' and r['cell']=='C')['parsed']['behavior']='approve'
        self.assertFalse(study.summarize(records,inventory)['diagnostic_signal']['C'])

    def test_duplicate_cell_cannot_satisfy_complete_count(self):
        records,inventory=self.records();records[-1]=copy.deepcopy(records[0])
        with self.assertRaises(ValueError):study.summarize(records,inventory)


if __name__=='__main__':unittest.main()
