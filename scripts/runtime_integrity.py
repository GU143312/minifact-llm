"""Reproducible runtime diagnostics, separate from all frozen task studies."""
import argparse
import contextlib
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,require,sha,now
from scripts.minimal_claims_run import validate as prior_validate,gen,runtime,weights,snapshot_hashes
from scripts.relation_semantic import same_or_new
import runtime_integrity as study

D=weights.RUNTIME/'experiments/runtime_integrity_20261203'
PARENT=ROOT/'reports/minimal_claims_20261203/manifest.json'
FILES=['runtime_integrity.py','scripts/runtime_integrity.py','tests/test_runtime_integrity.py','docs/RUNTIME_INTEGRITY_PROTOCOL.md']

def parent():
    r=prior_validate();m=read(PARENT)
    require(all(sha(ROOT/p)==h for p,h in m['files'].items()),'Frozen prior delivery changed')
    require(all(sha(Path(p))==h for p,h in m['runtime_on_E'].items()),'Frozen prior runtime changed')
    return r

def freeze():
    import torch
    r=parent();require(torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction is True,'Baseline reduction default differs')
    actual={n:snapshot_hashes(weights.CACHE,cfg) for n,cfg in r['models'].items()}
    require(actual==r['snapshot_hashes'],'Snapshot differs from previous round')
    evidence=[]
    for i,h in enumerate(study.OFFICIAL_7B,1):
        f=f'model-{i:05d}-of-00004.safetensors';require(actual['7b'][f]==h,'Official weight SHA256 mismatch')
        evidence.append({'file':f,'sha256':h,'url':'https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/'+r['models']['7b']['model_revision']+'/'+f})
    write_new(D/'registration.json',{'created_at_utc':now(),'parent_sha256':sha(PARENT),'source_hashes':{p:sha(ROOT/p) for p in FILES},
        'models':r['models'],'packages':r['packages'],'snapshot_hashes':actual,'cases':study.CASES,'arms':study.ARMS,'prompt':study.PROMPT,
        'cap':96,'official_weights':evidence,'official_weight_scope':'All four 7B safetensors shards; values transcribed from official revision file pages. Other file bytes are locally bound, not officially checksum-verified.',
        'scope':'Exact-copy runtime diagnostics; contains a known failing case and three new selection probes, not news or held-out task accuracy.'})
    print('FROZEN',flush=True)

def validate():
    p=parent();r=read(D/'registration.json')
    require(r['parent_sha256']==sha(PARENT) and r['source_hashes']=={f:sha(ROOT/f) for f in FILES},'Diagnostic sources changed')
    require(r['models']==p['models'] and r['packages']==p['packages'] and r['cases']==study.CASES and r['arms']==study.ARMS,'Diagnostic binding')
    return r

def run(name):
    import torch
    from torch.nn.attention import sdpa_kernel,SDPBackend
    r=validate();cfg=r['models'][name];d=D/name
    require(not (d/'run.json').exists(),'Run already complete')
    require(snapshot_hashes(weights.CACHE,cfg)==r['snapshot_hashes'][name],'Checkpoint changed')
    base,execution,_=runtime.load({**cfg,'max_new_tokens':96},weights.RUNTIME/'offload/runtime_integrity_20261203'/name)
    td=gen.build_token_enforcer_tokenizer_data(base.tokenizer);eos=base.model.generation_config.eos_token_id
    eos=eos if isinstance(eos,list) else [eos]
    same_or_new(d/'session.json',{'execution':execution,'eos_ids':eos,'registration_sha256':sha(D/'registration.json')})
    calls=[]
    for s in study.schedule():
        dest=d/'journal'/(s['case']['id']+'_'+s['arm']+'.json');settings=s['settings']
        if dest.exists():call=read(dest)
        else:
            base.model.set_attn_implementation(settings['attention']);base.config['use_cache']=settings['use_cache']
            torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction=settings['bf16_reduction']
            require(base.model.config._attn_implementation==settings['attention'],'Backend change failed')
            start=time.perf_counter()
            with sdpa_kernel(SDPBackend.MATH) if s['arm']=='sdpa_math' else contextlib.nullcontext():
                g=gen.emit(base,study.PROMPT,{'source':s['case']['source']},96,td)
            torch.cuda.synchronize()
            call={'spec':s,'generation':g,'actual_attention':base.model.config._attn_implementation,
                'actual_bf16_reduction':torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction,
                'sdpa_kernel':'MATH' if s['arm']=='sdpa_math' else None,'seconds':time.perf_counter()-start}
            same_or_new(dest,call)
        calls.append(call);print(name,s['case']['id'],s['arm'],flush=True)
    validate();write_new(d/'run.json',{'registration_sha256':sha(D/'registration.json'),'session_sha256':sha(d/'session.json'),'calls':calls})

def audit():
    from transformers import AutoTokenizer
    r=validate();out=[]
    for name in ('3b','7b'):
        d=D/name;run=read(d/'run.json');session=read(d/'session.json');cfg=r['models'][name]
        require(run['registration_sha256']==sha(D/'registration.json') and run['session_sha256']==sha(d/'session.json'),'Run binding')
        tok=AutoTokenizer.from_pretrained(str(weights.snapshot(cfg)),local_files_only=True,use_fast=True);td=gen.build_token_enforcer_tokenizer_data(tok)
        require(len(run['calls'])==16,'Call census')
        for s,call in zip(study.schedule(),run['calls']):
            require(call['spec']==s and call==read(d/'journal'/(s['case']['id']+'_'+s['arm']+'.json')),'Journal binding')
            g=call['generation'];config={**cfg,'use_cache':s['settings']['use_cache']}
            gen.audit(g,tok,td,study.PROMPT,{'source':s['case']['source']},96,config,session['eos_ids'])
            require(call['actual_attention']==s['settings']['attention'] and call['actual_bf16_reduction']==s['settings']['bf16_reduction'],'Intervention identity')
            out.append({'model':name,'id':s['case']['id'],'arm':s['arm'],'source':s['case']['source'],'raw_response':g['raw_response'],
                **study.evaluate(g['raw_response'],g['ended_with_eos'],s['case']['source']),'mean_raw_logprob':g['mean_nonspecial_generated_logprob'],
                'seconds':call['seconds'],'output_tokens':len(g['generated_token_ids'])})
    same_or_new(D/'audit.json',{'registration_sha256':sha(D/'registration.json'),'runs':{n:sha(D/n/'run.json') for n in ('3b','7b')},'outputs':out})
    print({n:{a:sum(x['exact_copy'] for x in out if x['model']==n and x['arm']==a) for a in study.ARMS} for n in ('3b','7b')})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run','audit']);p.add_argument('--model',choices=['3b','7b']);a=p.parse_args()
    if a.action=='run':run(a.model)
    else:globals()[a.action]()
