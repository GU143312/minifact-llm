"""Check real-model causal score alignment on OLD development prompts only."""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from next_eval.runner import calibration
from scripts.check_accuracy import load_backend
from scripts.check_calibrated_accuracy import validate_execution
import semantic_judgment as multi
import semantic_entailment as binary

CASES=[('B','sem-01-0','support'),('B','sem-01-0','compatible'),('B','sem-01-2','compatible'),
       ('S','sem-01-0',None),('G','sem-02-0',None),('G','sem-01-2',None)]


def execute(v1,v2,output,cache):
    require(not output.exists(),'Runtime audit output exists')
    config=read(ROOT/'config.json')
    reg=read(v1/'registration.json')
    rows={r['id']:r for r in reg['inputs']}
    contract={'created_at_utc':now(),'scope':'Post-run engineering check on old development prompts; no fresh cases, no prompt tuning.',
              'cases':CASES,'script_sha256':sha(__file__),'model':config,
              'v1_registration_sha256':sha(v1/'registration.json'),'v2_registration_sha256':sha(v2/'registration.json'),
              'prefix_logprob_tolerance_nats':0.1,'repeated_candidate_logprob_tolerance_nats':1e-5}
    write_new(output.with_suffix('.registration.json'),contract)
    base,execution,torch=load_backend(config,cache)
    eos=validate_execution(base,execution,calibration())
    results=[]
    for arm,case_id,question in CASES:
        row=rows[case_id]
        if arm=='B':
            path=v2/'journal'/case_id/(question+'0.json')
            stored=read(path)
            repeated=binary.score(base,eos,row,question,0)
            mapping={'TRUE':'YES','FALSE':'NO'}
            prefix=stored['prompt_token_ids']
        else:
            path=v1/'journal'/case_id/(arm+'0.json')
            stored=read(path)
            review=read(v1/'journal'/case_id/'analysis.json')
            analysis=multi.consumed_analysis(review) if arm=='G' else None
            repeated=multi.score(base,eos,row,0,analysis)
            mapping={c:c for c in 'ABC'}
            prefix=stored['prompt_token_ids']
        require(repeated['messages']==stored['messages'],'Recheck prompt differs')
        device=base.model.get_input_embeddings().weight.device
        ids=torch.tensor([prefix],device=device,dtype=torch.long)
        with torch.inference_mode():
            result=base.model(input_ids=ids,attention_mask=torch.ones_like(ids),use_cache=False,logits_to_keep=1)
            logdist=torch.log_softmax(result.logits[0,-1].float(),dim=-1)
        checks=[]
        for old,new in zip(stored['candidates'],repeated['candidates']):
            label=old.get('label',old.get('letter'))
            prompt_logprob=float(logdist[old['token_ids'][0]].item())
            deltas=[abs(a-b) for a,b in zip(old['token_logprobs'],new['token_logprobs'])]
            checks.append({'answer':mapping[label],'saved_first_logprob':old['token_logprobs'][0],
                'prefix_only_first_logprob':prompt_logprob,'prefix_difference_nats':abs(prompt_logprob-old['token_logprobs'][0]),
                'repeat_max_token_difference_nats':max(deltas)})
        messages=stored['messages']
        generated=base._generate(messages[0]['content'],json.loads(messages[1]['content']),trace_logits=True,max_new_tokens=16)
        require(generated['prompt_input_ids']==prefix,'Greedy generation prompt differs')
        choice=(mapping['TRUE'] if stored['answer'] else mapping['FALSE']) if arm=='B' and stored['answer'] is not None else (
                stored['selection']['letter'] if arm!='B' else None)
        greedy=generated['raw_response'].strip()
        results.append({'arm':arm,'id':case_id,'question':question,'stored_file_sha256':sha(path),'checks':checks,
                        'candidate_choice':choice,'greedy_response':greedy,'greedy_ended_with_eos':generated['ended_with_eos'],
                        'candidate_and_greedy_agree':greedy==choice,'generation':generated})
    summary={'cases':len(results),
             'maximum_prefix_difference_nats':max(c['prefix_difference_nats'] for r in results for c in r['checks']),
             'maximum_repeat_difference_nats':max(c['repeat_max_token_difference_nats'] for r in results for c in r['checks']),
             'candidate_and_greedy_agree':sum(r['candidate_and_greedy_agree'] for r in results)}
    summary['prefix_alignment_within_tolerance']=summary['maximum_prefix_difference_nats']<=contract['prefix_logprob_tolerance_nats']
    summary['repeated_candidates_within_tolerance']=summary['maximum_repeat_difference_nats']<=contract['repeated_candidate_logprob_tolerance_nats']
    write_new(output,{'registration_sha256':sha(output.with_suffix('.registration.json')),'execution':execution,
                      'completed_at_utc':now(),'summary':summary,'results':results})
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--v1-development',required=True,type=Path)
    p.add_argument('--v2-development',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--cache',default='E:/MiniFact-LLM-runtime/hf-cache',type=Path)
    a=p.parse_args()
    execute(a.v1_development,a.v2_development,a.output,a.cache)
