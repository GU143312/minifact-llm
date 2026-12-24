import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from collections import Counter
import semantic_robustness as method
import semantic_robustness_cases as data
import semantic_judgment as old
from tests.test_semantic_judgment import Tokenizer,ToyModel
from scripts.semantic_robustness import conditions,key,summarize,select,gates


class RobustnessTests(unittest.TestCase):
    def test_new_census_and_counterfactual_notes_are_balanced(self):
        rows,refs,notes=data.fixtures()
        self.assertEqual(len(rows),36)
        self.assertEqual(Counter(r['relation'] for r in refs),dict.fromkeys(old.RELATIONS,12))
        self.assertFalse({r['text'] for r in rows}&{r['text'] for r in data.development()[0]})
        indexed={r['id']:r for r in rows};refmap={r['id']:r for r in refs}
        pairs=Counter()
        for r in refs:
            n=notes[r['id']]; donor=n['donor_id']
            self.assertEqual(indexed[r['id']]['text'],indexed[donor]['text'])
            self.assertNotEqual(indexed[r['id']]['evidence'],indexed[donor]['evidence'])
            self.assertEqual(n['wrong'],notes[donor]['correct'])
            self.assertEqual(n['wrong_relation'],refmap[donor]['relation'])
            self.assertNotEqual(r['relation'],n['wrong_relation'])
            pairs[(r['relation'],n['wrong_relation'])]+=1
        self.assertEqual(set(pairs.values()),{6})

    def test_condition_counts_and_payload_isolation(self):
        self.assertEqual(len(conditions('dev')),6)
        self.assertEqual(len(conditions('test')),14)
        row=data.fixtures()[0][0]
        dirty={**row,'gold':'SECRET','wrong_relation':'SECRET','donor_id':'SECRET'}
        value=method.request(dirty,'An explicitly supplied note.')
        self.assertNotIn('SECRET',json.dumps(value))
        self.assertNotIn(row['id'],json.dumps(value))
        self.assertNotIn('url',json.dumps(value))
        self.assertEqual(value['untrusted_analysis'],'An explicitly supplied note.')
        self.assertNotIn('untrusted_analysis',method.request(dirty,None))
        for i in (0,1,2):
            self.assertEqual(method.system('long',i),old.decision_prompt(i))
            self.assertTrue(method.system('short',i).endswith(old.decision_prompt(i).split('Choose the option')[1]))

    def test_full_sequence_scores_match_old_scorer_and_reject_tampering(self):
        base=SimpleNamespace(model=ToyModel(),tokenizer=Tokenizer()); row=data.fixtures()[0][0]
        current=method.score(base,127,row,'long',0,'A note.')
        with patch('torch.cuda.synchronize'),patch('torch.cuda.reset_peak_memory_stats'),patch('torch.cuda.max_memory_allocated',return_value=0):
            previous=old.score(base,127,row,0,'A note.')
        for field in ('messages','prompt_token_ids','candidates','selection'):
            self.assertEqual(current[field],previous[field])
        method.audit_score(current,base.tokenizer,127,row,'long',0,'A note.')
        bad=copy.deepcopy(current);bad['candidates'][0]['token_logprobs'][0]+=1
        with self.assertRaises(ValueError):method.audit_score(bad,base.tokenizer,127,row,'long',0,'A note.')
        bad=copy.deepcopy(current);bad['selection']['relation']='unresolved'
        with self.assertRaises(ValueError):method.audit_score(bad,base.tokenizer,127,row,'long',0,'A note.')

    def test_harm_denominator_and_order_do_not_reward_consistent_errors(self):
        inputs,refs,notes=data.fixtures(); results=[]
        for index,r in enumerate(refs):
            scores={}
            for p,n,rotation in conditions('test'):
                prediction=r['relation']
                if n=='none' and index==0:prediction=notes[r['id']]['wrong_relation']
                if n=='wrong' and index==1:prediction=notes[r['id']]['wrong_relation']
                scores[key(p,n,rotation)]={'selection':{'relation':prediction}}
            results.append({'id':r['id'],'scores':scores})
        m=summarize(results,refs,notes,'test');s=m['arms']['short']
        self.assertEqual(s['interference']['baseline_correct_denominator'],35)
        self.assertEqual(s['interference']['new_errors'],1)
        self.assertEqual(s['interference']['directed_new_errors'],1)
        self.assertEqual(s['interference']['repaired_errors'],1)
        self.assertEqual(s['order']['none']['agreement'],36)
        self.assertEqual(s['order']['none']['all_rotation_correct'],35)
        self.assertEqual(select(m),'long')


if __name__=='__main__':unittest.main()
