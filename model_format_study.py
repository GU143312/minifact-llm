"""Only answer encoding varies: opaque letters versus direct semantic labels."""
import json
import math
import semantic_judgment as original
from semantic_robustness import SHORT
from next_eval.common import require

FORMS=('letters','semantic')


def labels(form,rotation):
    require(form in FORMS and rotation in (0,1,2),'Invalid form or rotation')
    relations=original.ORDERS[rotation]
    names=list('ABC') if form=='letters' else [original.CANONICAL[r] for r in relations]
    return dict(zip(names,relations))


def system(form,rotation):
    mapping=labels(form,rotation)
    options='\n'.join(f'{name}: {original.MEANINGS[relation]}' for name,relation in mapping.items())
    ending='Answer with exactly one of the option labels above and nothing else.'
    return SHORT+'\nChoose the option that is true of the current packet:\n'+options+'\n'+ending


def request(row):
    return original.request_for(row,None)


def parse(generation,form,rotation):
    # Invalid/truncated output remains invalid, never silently converted to NEI.
    if not generation['ended_with_eos']:return None
    return labels(form,rotation).get(generation['raw_response'].strip())


def audit_generation(generation,tokenizer,row,form,rotation,config,eos_ids):
    messages=[{'role':'system','content':system(form,rotation)},
              {'role':'user','content':json.dumps(request(row),ensure_ascii=False)}]
    require(generation['messages']==messages,'Message/payload differs')
    prefix=tokenizer.apply_chat_template(messages,add_generation_prompt=True,tokenize=True)
    require(generation['prompt_input_ids']==prefix,'Prompt token IDs differ')
    ids=generation['generated_token_ids'];trace=generation['token_trace']
    require(len(ids)==len(trace) and 0<len(ids)<=16,'Generation length differs')
    require(generation['raw_response']==tokenizer.decode(ids,skip_special_tokens=True),'Raw decode differs')
    require(generation['ended_with_eos']==bool(ids[-1] in eos_ids),'EOS flag differs')
    for index,(token,t) in enumerate(zip(ids,trace)):
        require(t['token_id']==token and t['step']==index,'Trace token order differs')
        require(math.isfinite(t['raw_logprob']) and t['raw_logprob']<=1e-6,'Invalid token logprob')
        require(math.isfinite(t['full_vocab_entropy_nats']) and t['full_vocab_entropy_nats']>=-1e-6,'Invalid entropy')
    expected={k:config[k] for k in ('max_new_tokens','do_sample','num_beams','repetition_penalty','temperature','top_p','top_k','use_cache')}
    expected['max_new_tokens']=16
    require(generation['generation_params']==expected,'Generation settings differ')
