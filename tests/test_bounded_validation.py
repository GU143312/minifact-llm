import unittest
import json
from copy import deepcopy
from bounded_validation import dose_check, request, schema, parse
from bounded_validation_cases import math_cases,format_cases
from jsonschema import Draft7Validator,ValidationError
from grounded_validation.arithmetic import audit_spans


class BoundedTests(unittest.TestCase):
    def test_actual_call_specs_and_information_boundary(self):
        from scripts.bounded_validation_run import specifications
        specs=specifications();self.assertEqual(len(specs),39)
        self.assertEqual(len({(s['id'],s['arm']) for s in specs}),39)
        for s in specs:
            self.assertNotIn('reference',s['request'])
            self.assertNotIn('id',s['request'])
            if s['arm'] in ('minimal','guided'):self.assertEqual(s['request']['context'],{})

    def test_recognized_reference_and_proof(self):
        for row in math_cases()[:18]:
            with self.subTest(id=row['id']):
                out=dose_check(row)
                self.assertEqual(out['status'],row['reference']['status'])
                self.assertEqual(out['relation'],row['reference']['relation'])
                self.assertEqual(out['proof']['total'],row['reference']['total'])
                self.assertTrue(audit_spans(row,out))

    def test_boundaries_abstain_not_unknown(self):
        for row in math_cases()[18:]:
            with self.subTest(id=row['id']):
                out=dose_check(row);self.assertEqual(out['status'],'out_of_scope');self.assertIsNone(out['relation'])

    def test_references_never_affect_calculation(self):
        row=math_cases()[0];before=dose_check(row)
        row['reference']={'relation':'contradicts'};row['id']='evil';self.assertEqual(before,dose_check(row))

    def test_general_values_not_memorized_answers(self):
        for n in [1,7,1001,999999]:
            for k in [1,2,5,17]:
                row=deepcopy(math_cases()[0]);q=row['evidence'][0]
                row['text']=row['text'].replace('11 doses',f'{n*k:,} doses')
                q['answer']=q['answer'].replace('11 people',f'{n:,} people').replace('1 dose',f'{k} '+('dose' if k==1 else 'doses'))
                self.assertEqual(dose_check(row)['relation'],'supports')

    def test_payload_hides_offsets_and_metadata(self):
        r=request(format_cases()[0],'claim')
        self.assertEqual(set(r),{'units'})
        self.assertEqual(set(r['units'][0]),{'id','text'})
        self.assertNotIn('reference',request(format_cases()[0],'evidence'))

    def test_length_and_duplicate_pointer_rejected(self):
        row=format_cases()[0];sc=schema(request(row,'claim'))
        for text,ids in [('x'*241,['S1']),('valid',['S1','S1'])]:
            with self.assertRaises(ValidationError): Draft7Validator(sc).validate({'facts':[dict(text=text,source_ids=ids)]})

    def test_no_partial_recovery_or_truth_certification(self):
        row=format_cases()[0];g={'ended_with_eos':False,'raw_response':'{"facts":[]'}
        self.assertEqual(parse(g,row,'claim')['facts'],[])
        g={'ended_with_eos':True,'raw_response':json.dumps({'facts':[{'text':'The technician flew to Mars.','source_ids':['S1']}]})}
        out=parse(g,row,'claim');self.assertTrue(out['schema_valid'])
        self.assertNotIn('semantically_valid',out)
        for s in out['facts'][0]['selected_spans']:self.assertEqual(row['text'][s['start_idx']:s['end_idx']],s['text'])


if __name__=='__main__':unittest.main()
