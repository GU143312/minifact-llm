"""One generator, optional token mask; raw and constrained scores distinguished."""
import hashlib
import json
import math
from lmformatenforcer import JsonSchemaParser,CharacterLevelParserConfig
from lmformatenforcer.integrations.transformers import build_transformers_prefix_allowed_tokens_fn,build_token_enforcer_tokenizer_data
from next_eval.common import require

PARSER_CONFIG={'max_consecutive_whitespaces':12,'force_json_field_order':False,'max_json_array_length':12}
PARAMS=('max_new_tokens','do_sample','num_beams','repetition_penalty','temperature','top_p','top_k','use_cache')


def allowed_digest(ids):return hashlib.sha256(','.join(map(str,sorted(set(ids)))).encode()).hexdigest()


def prefix(tokenizer_data,schema):
    # LMFE's TokenEnforcer constructor resets root config. Construct the context
    # with the tokenizer alphabet, then restore our explicit limits afterwards.
    cfg=CharacterLevelParserConfig(alphabet=tokenizer_data.tokenizer_alphabet,**PARSER_CONFIG)
    fn=build_transformers_prefix_allowed_tokens_fn(tokenizer_data,JsonSchemaParser(schema,config=cfg))
    fn.token_enforcer.root_parser.config=cfg
    return fn


def emit(base,system,request,cap,tokenizer_data,schema=None):
    import torch
    messages=[{'role':'system','content':system},{'role':'user','content':json.dumps(request,ensure_ascii=False)}]
    encoded=base.tokenizer.apply_chat_template(messages,add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt')
    device=base.model.get_input_embeddings().weight.device;require(device.type!='meta','Input embedding is not materialized')
    encoded={k:v.to(device) for k,v in encoded.items()};prompt_ids=encoded['input_ids'][0].tolist()
    params={k:base.config[k] for k in PARAMS};params['max_new_tokens']=cap
    mask_records=[];extras={}
    if schema is not None:
        fn=prefix(tokenizer_data,schema)
        def mask(batch,ids):
            require(batch==0,'Only single-sequence greedy supported');allowed=sorted(set(fn(batch,ids)))
            require(allowed,'Empty grammar token set');mask_records.append(allowed);return allowed
        extras['prefix_allowed_tokens_fn']=mask
    with torch.inference_mode():
        output=base.model.generate(**encoded,**params,**extras,return_dict_in_generate=True,output_logits=True,pad_token_id=base.tokenizer.eos_token_id)
    ids=output.sequences[0,len(prompt_ids):].tolist();logits=output.logits
    require(len(ids)==len(logits)>0,'Generated/logit census')
    require(schema is None or len(mask_records)==len(ids),'One grammar mask per step required')
    specials=set(base.tokenizer.all_special_ids);trace=[]
    for i,(token,raw) in enumerate(zip(ids,logits)):
        raw=raw[0].float();dist=torch.log_softmax(raw,dim=-1);raw_top=int(raw.argmax().item());value=float(dist[token].item())
        t={'step':i,'token_id':token,'decoded_piece':base.tokenizer.decode([token],skip_special_tokens=True),'special':token in specials,
            'raw_logprob':value,'raw_argmax_id':raw_top,'raw_argmax_logprob':float(dist[raw_top].item())}
        if schema is not None:
            allowed=mask_records[i];require(token in allowed,'Selected token violates mask')
            ix=torch.tensor(allowed,device=raw.device);selected=raw[ix]
            require(token==allowed[int(selected.argmax().item())],'Not greedy within grammar')
            t.update(allowed_count=len(allowed),allowed_sha256=allowed_digest(allowed),raw_argmax_allowed=raw_top in allowed,
                constrained_logprob=float((raw[token]-torch.logsumexp(selected,dim=0)).item()))
        else:require(token==raw_top,'Free generation not greedy')
        require(math.isfinite(value) and value<=1e-6,'Raw logprob invalid');trace.append(t)
    eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    scores=[t['raw_logprob'] for t in trace if not t['special']]
    return {'messages':messages,'prompt_input_ids':prompt_ids,'raw_response':base.tokenizer.decode(ids,skip_special_tokens=True),
        'raw_response_with_special_tokens':base.tokenizer.decode(ids,skip_special_tokens=False),'generated_token_ids':ids,
        'generation_params':params,'ended_with_eos':bool(ids[-1] in eos),'token_trace':trace,
        'constraint_schema':schema,'parser_config':PARSER_CONFIG if schema is not None else None,
        'mean_nonspecial_generated_logprob':sum(scores)/len(scores) if scores else None,
        'score_definition':'Raw full-vocabulary logits at actual generated tokens; constrained logprob is separately normalized over allowed tokens. Neither is a truth probability.'}


def audit(g,tokenizer,tokenizer_data,system,request,cap,config,eos,schema=None):
    import torch
    messages=[{'role':'system','content':system},{'role':'user','content':json.dumps(request,ensure_ascii=False)}]
    require(g['messages']==messages and g['constraint_schema']==schema,'Input/schema changed')
    prompt_ids=tokenizer.apply_chat_template(messages,add_generation_prompt=True,tokenize=True)
    require(g['prompt_input_ids']==prompt_ids,'Prompt token replay differs')
    expected={k:config[k] for k in PARAMS};expected['max_new_tokens']=cap
    require(g['generation_params']==expected,'Actual generation config differs')
    ids=g['generated_token_ids'];require(0<len(ids)<=cap and len(g['token_trace'])==len(ids),'Trace census')
    require(g['raw_response']==tokenizer.decode(ids,skip_special_tokens=True) and g['ended_with_eos']==bool(ids[-1] in eos),'Response/EOS replay')
    fn=prefix(tokenizer_data,schema) if schema is not None else None
    for i,(tok,t) in enumerate(zip(ids,g['token_trace'])):
        require(t['step']==i and t['token_id']==tok and math.isfinite(t['raw_logprob']) and t['raw_logprob']<=1e-6,'Raw token trace')
        if fn:
            allowed=fn(0,torch.tensor(prompt_ids+ids[:i],dtype=torch.long))
            require(tok in allowed and len(set(allowed))==t['allowed_count'] and allowed_digest(allowed)==t['allowed_sha256'],'Grammar token replay differs')
            require(t['raw_argmax_allowed']==(t['raw_argmax_id'] in allowed),'Raw argmax mask flag differs')
            require(math.isfinite(t['constrained_logprob']) and t['constrained_logprob']<=1e-6,'Constrained score invalid')
        else:require(t['raw_argmax_id']==tok,'Free greedy trace mismatch')
