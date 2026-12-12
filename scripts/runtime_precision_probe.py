"""Posthoc mechanism probe: original eager logic with FP32 attention arithmetic."""
import argparse
import functools
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,require,sha,now
from scripts.runtime_integrity import D,validate,study,runtime,weights,snapshot_hashes,gen,same_or_new
H=D/'precision_probe'

def freeze():
    r=validate();write_new(H/'registration.json',{'created_at_utc':now(),'script_sha256':sha(Path(__file__)),
        'parent_registration_sha256':sha(D/'registration.json'),'cases':study.CASES[:2],
        'model':r['models']['7b'],'scope':'Posthoc mechanism check on two known failures, not fresh validation. Keep eager algorithm/weight BF16/cache; cast Q/K/V and mask to FP32 inside attention and cast output back to original query dtype. No package files modified.'})

def binding():
    r=validate();p=read(H/'registration.json');require(p['script_sha256']==sha(Path(__file__)) and
        p['parent_registration_sha256']==sha(D/'registration.json'),'Precision probe binding');return r,p

def run():
    import transformers.models.qwen2.modeling_qwen2 as qwen
    r,p=binding();cfg=p['model'];require(snapshot_hashes(weights.CACHE,cfg)==r['snapshot_hashes']['7b'],'Snapshot changed')
    base,execution,torch=runtime.load({**cfg,'max_new_tokens':96},weights.RUNTIME/'offload/runtime_precision_probe_20261203')
    require(base.model.config._attn_implementation=='eager','Probe needs eager')
    original=qwen.eager_attention_forward;calls=[];observed=[]
    @functools.wraps(original)
    def fp32_attention(module,query,key,value,attention_mask,*args,**kwargs):
        dtype=query.dtype
        if not observed:observed.append({'original_query_dtype':str(dtype),'internal_dtype':'torch.float32','returned_output_dtype':str(dtype)})
        out,attn=original(module,query.float(),key.float(),value.float(),
            attention_mask.float() if attention_mask is not None else None,*args,**kwargs)
        return out.to(dtype),attn
    td=gen.build_token_enforcer_tokenizer_data(base.tokenizer);eos=base.model.generation_config.eos_token_id
    eos=eos if isinstance(eos,list) else [eos]
    same_or_new(H/'session.json',{'execution':execution,'registration_sha256':sha(H/'registration.json'),'eos_ids':eos,'original_module_sha256':sha(Path(qwen.__file__))})
    qwen.eager_attention_forward=fp32_attention
    try:
        for c in p['cases']:
            path=H/'journal'/(c['id']+'.json')
            if path.exists():call=read(path)
            else:
                start=time.perf_counter();g=gen.emit(base,study.PROMPT,{'source':c['source']},96,td);torch.cuda.synchronize()
                require(observed,'Precision wrapper not executed')
                call={'case':c,'generation':g,'observed_attention':observed[0],'seconds':time.perf_counter()-start};same_or_new(path,call)
            calls.append(call);print(c['id'],call['generation']['raw_response'],flush=True)
    finally:qwen.eager_attention_forward=original
    binding();write_new(H/'run.json',{'registration_sha256':sha(H/'registration.json'),'session_sha256':sha(H/'session.json'),'calls':calls})

def audit():
    from transformers import AutoTokenizer
    r,p=binding();run=read(H/'run.json');session=read(H/'session.json');cfg=p['model']
    require(run['registration_sha256']==sha(H/'registration.json') and run['session_sha256']==sha(H/'session.json'),'Precision run binding')
    tok=AutoTokenizer.from_pretrained(str(weights.snapshot(cfg)),local_files_only=True,use_fast=True);td=gen.build_token_enforcer_tokenizer_data(tok)
    require(len(run['calls'])==2,'Precision census');out=[]
    for c,call in zip(p['cases'],run['calls']):
        require(call['case']==c and call==read(H/'journal'/(c['id']+'.json')),'Precision journal')
        g=call['generation'];gen.audit(g,tok,td,study.PROMPT,{'source':c['source']},96,cfg,session['eos_ids'])
        out.append({'id':c['id'],'source':c['source'],'raw_response':g['raw_response'],**study.evaluate(g['raw_response'],g['ended_with_eos'],c['source']),
            'seconds':call['seconds'],'mean_raw_logprob':g['mean_nonspecial_generated_logprob']})
    same_or_new(H/'audit.json',{'run_sha256':sha(H/'run.json'),'outputs':out});print(out)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run','audit']);a=p.parse_args();globals()[a.action]()
