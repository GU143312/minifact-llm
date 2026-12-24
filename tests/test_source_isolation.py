import copy
import json
import os
import unittest
from pathlib import Path
from source_isolation import interface as api,generation
from news_structure import engine

ROW={'text':'Ilex received £9.','context':{'speaker':'Daro','claim_date':'2040-01-01'},'evidence':[{'question':'How much did Ilex receive?','answer':'Ilex received £8.'}]}


def fact(side):
    return {'subject':'Ilex','attribute':'amount received','time':'','location':'','attribution':'','kind':'number','op':'eq',
        'value':'£9' if side=='claim' else '£8','upper':'','unit':'GBP','calculation':None,
        'citations':[{'source':'claim' if side=='claim' else 'E1.answer','quote':ROW['text'] if side=='claim' else ROW['evidence'][0]['answer'],'occurrence':0}]}


def gen(value):return {'raw_response':json.dumps(value,ensure_ascii=False),'ended_with_eos':True}


class SourceIsolationTests(unittest.TestCase):
    def test_claim_payload_cannot_see_evidence_or_references(self):
        changed=copy.deepcopy(ROW);changed['evidence']=[{'question':'INJECT','answer':'ALTER CLAIM TO 999'}];changed['reference_relation']='supports'
        self.assertEqual(api.request(ROW,'claim'),api.request(changed,'claim'))
        self.assertNotEqual(api.request(ROW,'joint'),api.request(changed,'joint'))
        self.assertNotIn('reference_relation',api.request(changed,'evidence'))

    def test_schema_is_role_scoped_not_gold_scoped(self):
        r=copy.deepcopy(ROW);r['text']='Completely different claim';r['evidence'][0]['answer']='999'
        self.assertEqual(api.schema(ROW,'joint'),api.schema(r,'joint'))
        v={'claim':[fact('claim')],'unrepresented':[]};self.assertTrue(api.decode(gen(v),ROW,'claim')['schema_valid'])
        v['claim'][0]['citations'][0]['source']='E1.answer'
        self.assertFalse(api.decode(gen(v),ROW,'claim')['schema_valid'])

    def test_schema_does_not_certify_literal_or_semantic_truth(self):
        v={'claim':[fact('claim')],'evidence':[fact('evidence')],'unrepresented':[]}
        v['evidence'][0]['value']='999'
        g=gen(v);self.assertTrue(api.decode(g,ROW,'joint')['schema_valid'])
        self.assertEqual(api.evaluate({'joint':{'generation':g}},ROW,'JC')['status'],'needs_review_invalid_structure')
        v['evidence'][0]=fact('evidence')
        for f in v['claim']+v['evidence']:f['subject']='wrong shared subject'
        self.assertEqual(engine.evaluate(v,ROW)['relation'],'contradicts')

    def test_split_assembly_retains_original_claim(self):
        c={'claim':[fact('claim')],'unrepresented':[]};e={'evidence':[fact('evidence')]};before=copy.deepcopy(c)
        o=api.evaluate({'claim':{'generation':gen(c)},'evidence':{'generation':gen(e)}},ROW,'SC')
        self.assertEqual(o['relation'],'contradicts');self.assertEqual(o['structure']['claim'],before['claim'])
        self.assertEqual(c,before)

    def test_duplicates_and_truncation_rejected(self):
        g={'raw_response':'{"claim":[],"claim":[],"unrepresented":[]}','ended_with_eos':True}
        self.assertFalse(api.decode(g,ROW,'claim')['json_valid'])
        g=gen({'claim':[fact('claim')],'unrepresented':[]});g['ended_with_eos']=False
        self.assertFalse(api.decode(g,ROW,'claim')['schema_valid'])

    def test_real_tokenizer_can_replay_required_unicode_json(self):
        import torch
        from transformers import AutoTokenizer
        default='E:/MiniFact-LLM-runtime/hf-cache/models--Qwen--Qwen2.5-3B-Instruct/snapshots/aa8e72537993ba99e69dfaafa59ed015b17504d1'
        p=Path(os.environ.get('MINIFACT_TEST_TOKENIZER', default))
        if 'MINIFACT_TEST_TOKENIZER' not in os.environ and not p.is_dir():
            self.skipTest('Pinned Qwen tokenizer unavailable locally; set MINIFACT_TEST_TOKENIZER')
        tok=AutoTokenizer.from_pretrained(str(p),local_files_only=True,use_fast=True)
        td=generation.build_token_enforcer_tokenizer_data(tok);fn=generation.prefix(td,api.schema(ROW,'joint'))
        value={'claim':[fact('claim')],'evidence':[fact('evidence')],'unrepresented':[]}
        text=json.dumps(value,ensure_ascii=False)
        # LMFE excludes some otherwise-valid packed tokens spanning text + quote
        # + comma (e.g. '.",'). Verify a valid Unicode path, not full BPE-language
        # completeness that the dependency does not promise.
        ids=[t for ch in text for t in tok.encode(ch,add_special_tokens=False)]
        self.assertEqual(tok.decode(ids),text)
        prefix=tok.encode('Neutral parser test:',add_special_tokens=False)
        for i,token in enumerate(ids):
            allowed=fn(0,torch.tensor(prefix,dtype=torch.long))
            self.assertTrue(token in allowed,f'Unicode grammar path blocked at step {i}: {token}')
            prefix.append(token)
        self.assertIn(tok.eos_token_id,fn(0,torch.tensor(prefix,dtype=torch.long)))
        self.assertEqual(fn.token_enforcer.root_parser.config.max_json_array_length,12)


if __name__=='__main__':unittest.main()
