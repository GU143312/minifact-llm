import copy
import re
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import torch
import semantic_entailment as binary
from semantic_recheck_cases import fixtures
from scripts.entailment_recheck import condition_plan


class Tokenizer:
    def encode(self,text,add_special_tokens=False):
        return [126 if t=='YES' else 125 if t=='NO' else ord(t) for t in re.findall('YES|NO|.',text,re.S)]

    def decode(self,ids):
        return ''.join('YES' if i==126 else 'NO' if i==125 else chr(i) for i in ids)

    def apply_chat_template(self,messages,add_generation_prompt=True,tokenize=True):
        text='\n'.join(x['role']+': '+x['content'] for x in messages)+'\nassistant:\n'
        return self.encode(text) if tokenize else text


class Model(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding=torch.nn.Embedding(128,1)
        self.eval()

    def get_input_embeddings(self):
        return self.embedding

    def forward(self,input_ids,attention_mask,use_cache,logits_to_keep):
        assert logits_to_keep==2 and not use_cache
        logits=torch.zeros(1,2,128)
        logits[0,0,126]=4.
        logits[0,0,125]=3.
        logits[0,1,127]=-10. if input_ids[0,-1].item()==126 else 5.
        return SimpleNamespace(logits=logits)


class EntailmentTests(unittest.TestCase):
    def test_entire_truth_table_and_conflicts(self):
        for support,compatible,relation in [(True,True,'supports'),(False,False,'contradicts'),
                                            (False,True,'unresolved'),(True,False,'unresolved')]:
            result=binary.combine(support,compatible)
            self.assertEqual(result['relation'],relation)
            self.assertEqual(result['logical_checks']['inconsistent_answers'],support and not compatible)
        for missing in [(None,True),(False,None),(None,None)]:
            self.assertEqual(binary.combine(*missing)['relation'],'unresolved')
        with self.assertRaises(ValueError):
            binary.combine('yes',True)

    def test_order_only_changes_answer_enumeration(self):
        for question in binary.QUESTIONS:
            self.assertEqual(binary.prompt(question,0).replace('YES or NO','NO or YES'),binary.prompt(question,1))

    def test_complete_scores_and_audit_reject_mutation(self):
        base=SimpleNamespace(model=Model(),tokenizer=Tokenizer())
        row=fixtures()[0][0]
        with patch('torch.cuda.synchronize'),patch('torch.cuda.reset_peak_memory_stats'),patch('torch.cuda.max_memory_allocated',return_value=0):
            result=binary.score(base,127,row,'support',0)
        self.assertFalse(result['answer'])
        self.assertGreater(result['candidates'][0]['token_logprobs'][0],result['candidates'][1]['token_logprobs'][0])
        binary.audit(result,base.tokenizer,127,row,'support',0)
        bad=copy.deepcopy(result)
        bad['margin']+=1.
        with self.assertRaises(ValueError):
            binary.audit(bad,base.tokenizer,127,row,'support',0)
        bad=copy.deepcopy(result)
        bad['messages'][1]['content']+=' GOLD=SUPPORTED'
        with self.assertRaises(ValueError):
            binary.audit(bad,base.tokenizer,127,row,'support',0)

    def test_census_and_no_unneeded_comparator(self):
        reg={'stage':'test','prior_arm':'G','selection':{'arm':'B'}}
        rows,refs=fixtures()
        plans=[condition_plan(reg,r) for r in refs]
        self.assertEqual(sum(2*len(o) for o,_,_ in plans),192)
        self.assertEqual(sum(len(r) for _,r,_ in plans),36)
        self.assertEqual(sum(len(b) for _,_,b in plans),96)
        self.assertEqual(condition_plan(reg,{'kind':'paraphrase'}),([0],[],['D']))


if __name__=='__main__':
    unittest.main()
