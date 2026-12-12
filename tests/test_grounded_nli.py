import math
import unittest
from grounded_validation.nli import decode_scores,sentence_pair,EXPECTED_LABELS,audit_prediction
from model_format_cases import fixtures


class NliTests(unittest.TestCase):
    def test_different_checkpoint_head_orders_map_to_same_relation(self):
        self.assertEqual(decode_scores([0,4,-2],EXPECTED_LABELS['base'])['relation'],'supports')
        self.assertEqual(decode_scores([4,-2,0],EXPECTED_LABELS['large'])['relation'],'supports')
        self.assertEqual(decode_scores([0,-2,4],EXPECTED_LABELS['base'])['relation'],'unresolved')
        self.assertEqual(decode_scores([-2,4,0],EXPECTED_LABELS['large'])['relation'],'unresolved')

    def test_nonfinite_rejected_and_ties_not_coerced_to_neutral(self):
        with self.assertRaises(ValueError):decode_scores([math.nan,1,2],EXPECTED_LABELS['base'])
        result=decode_scores([2,2,1],EXPECTED_LABELS['base'])
        self.assertIsNone(result['relation']);self.assertEqual(result['status'],'deferred_exact_score_tie')

    def test_pair_contains_evidence_and_excludes_reference_metadata(self):
        row=fixtures()[0][0];dirty={**row,'expected':'SECRET','reason':'SECRET'}
        premise,hypothesis=sentence_pair(dirty)
        self.assertEqual(hypothesis,row['text']);self.assertIn(row['evidence'][0]['answer'],premise)
        self.assertIn(row['evidence'][0]['question'],premise)
        self.assertNotIn('SECRET',premise+hypothesis);self.assertNotIn('fiction.invalid',premise+hypothesis)

    def test_audit_rejects_silent_truncation(self):
        def tokenizer(*args,**kwargs):return {'input_ids':list(range(513)),'attention_mask':[1]*513}
        p={'premise':'p','hypothesis':'h','encoded_input':tokenizer(),'input_token_count':513,
           'max_input_tokens':512,'truncation':False,'status':'deferred_input_too_long','relation':None,'model_forward_executed':False}
        audit_prediction(p,tokenizer,'p','h',EXPECTED_LABELS['base'])
        p['relation']='unresolved'
        with self.assertRaises(ValueError):audit_prediction(p,tokenizer,'p','h',EXPECTED_LABELS['base'])


if __name__=='__main__':unittest.main()
