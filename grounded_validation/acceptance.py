"""Frozen fresh-input transforms and option-order tests, separate dimensions."""
import copy
import json
import math
import time
import model_format_study as forms
from grounded_validation.localization import MINIMAL
from next_eval.common import require

CONDITIONS=('raw-0','raw-1','raw-2','minimal-0','minimal-1','minimal-2','minimal-answer-first','minimal-distractor')
LABELS=('SUPPORTED','REFUTED','NOT_ENOUGH_INFO')
ENDING='Reply with exactly SUPPORTED, REFUTED, or NOT_ENOUGH_INFO and nothing else.'
DISTRACTOR={'question':'What colour is the separate Ulmo storage label?',
            'answer':'The separate Ulmo storage label is green.','url':'https://fiction.invalid/unrelated'}


def transformed(row,condition):
    r=copy.deepcopy(row)
    if condition=='minimal-distractor':r['evidence'].append(copy.deepcopy(DISTRACTOR))
    return r


def prompt(condition):
    if condition.startswith('raw-'):return forms.system('semantic',int(condition[-1]))
    rotation=int(condition[-1]) if condition[-1].isdigit() else 0
    if rotation==0:return MINIMAL
    labels=LABELS[rotation:]+LABELS[:rotation]
    return MINIMAL.replace(ENDING,f'Reply with exactly {labels[0]}, {labels[1]}, or {labels[2]} and nothing else.')


def payload(row,condition):
    value=forms.request(transformed(row,condition))
    if condition=='minimal-answer-first':
        value['evidence']=[{'id':e['id'],'answer':e['answer'],'question':e['question']} for e in value['evidence']]
    return value


def parse(g):return forms.parse(g,'semantic',0)


def audit(g,tokenizer,row,condition,config,eos):
    messages=[{'role':'system','content':prompt(condition)},
              {'role':'user','content':json.dumps(payload(row,condition),ensure_ascii=False)}]
    require(g['messages']==messages,'Acceptance messages changed')
    require(g['prompt_input_ids']==tokenizer.apply_chat_template(messages,add_generation_prompt=True,tokenize=True),'Acceptance tokens changed')
    ids=g['generated_token_ids'];trace=g['token_trace']
    require(0<len(ids)<=16 and len(trace)==len(ids),'Trace length')
    require(g['raw_response']==tokenizer.decode(ids,skip_special_tokens=True),'Decode mismatch')
    require(g['ended_with_eos']==bool(ids[-1] in eos),'EOS mismatch')
    for i,(token,t) in enumerate(zip(ids,trace)):
        require(t['step']==i and t['token_id']==token and math.isfinite(t['raw_logprob']) and t['raw_logprob']<=1e-6,'Invalid token trace')
        require(math.isfinite(t['full_vocab_entropy_nats']) and t['full_vocab_entropy_nats']>=-1e-6,'Invalid entropy')
    require(g['generation_params']=={k:config[k] for k in ('max_new_tokens','do_sample','num_beams','repetition_penalty','temperature','top_p','top_k','use_cache')},'Generation changed')


def generate(base,torch,row,condition):
    torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
    g=base._generate(prompt(condition),payload(row,condition),trace_logits=True,max_new_tokens=16)
    torch.cuda.synchronize()
    return {'generation':g,'relation':parse(g),'elapsed_seconds':time.perf_counter()-start,
            'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated()}
