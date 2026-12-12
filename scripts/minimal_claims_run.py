"""Frozen synthetic diagnostic and two-model minimal extraction study."""
import argparse
import importlib.metadata as metadata
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,now,require
from scripts.relation_semantic import same_or_new
from source_isolation import generation as gen
from grounded_validation import acceptance as baseline
from relation_study import snapshot_hashes
import model_format_runtime as weights
import model_format_bf16_runtime as runtime
import minimal_claims as api
D=weights.RUNTIME/'experiments/minimal_claims_20261203'
PARENT=ROOT/'reports/source_isolation_20261202/artifact_manifest.json'
FILES=['minimal_claims.py','scripts/minimal_claims_run.py','tests/test_minimal_claims.py','docs/MINIMAL_CLAIMS_PROTOCOL.md']

def sources():
    p=read(PARENT);old={**p['frozen_inference_sources'],**p['delivery_files']}
    require(all(sha(ROOT/f)==h for f,h in old.items()),'Previous frozen artifacts changed')
    return {**old,**{f:sha(ROOT/f) for f in FILES}}

def packages():return {d.metadata['Name']:d.version for d in metadata.distributions()}

def freeze():
    cfg=read(ROOT/'configs/grounded_v1.json');models={'3b':cfg,'7b':{**cfg,**weights.MODEL7}}
    r={'created_at_utc':now(),'parent_sha256':sha(PARENT),'sources':sources(),'models':models,
       'packages':packages(),'snapshot_hashes':{k:snapshot_hashes(weights.CACHE,c) for k,c in models.items()},
       'neutral':api.NEUTRAL,'cases':api.CASES,'prompt':api.PROMPT,'schema':api.SCHEMA,
       'neutral_prompts':{k:api.neutral_prompt(k) for k in ('empty','description')},
       'caps':{'neutral':512,'minimal':384,'direct':16},'formal_human_accuracy':None}
    write_new(D/'registration.json',r);print('FROZEN',flush=True)

def validate():
    r=read(D/'registration.json');require(r['sources']==sources() and r['packages']==packages(),'Source/packages binding')
    require(r['parent_sha256']==sha(PARENT),'Parent changed')
    require(r['neutral']==api.NEUTRAL and r['cases']==api.CASES and r['prompt']==api.PROMPT and r['schema']==api.SCHEMA,'Input/interface binding')
    return r

def specifications(r,name):
    out=[]
    if name=='3b':
        arms=[(t,c) for t in ('empty','description') for c in (True,False)]
        for i,row in enumerate(r['neutral']):
            for template,context in arms[i%4:]+arms[:i%4]:
                payload={'statement':row['text']}
                if context:payload['context']=row['context']
                out.append({'id':row['id'],'arm':template+('_context' if context else '_bare'),'system':r['neutral_prompts'][template],
                    'request':payload,'cap':512,'schema':None,'stage':'neutral'})
    for row in r['cases']:
        for side in ('claim','evidence'):
            out.append({'id':row['id'],'arm':side,'system':r['prompt'],'request':api.request(row,side),'cap':384,'schema':r['schema'],'stage':'minimal'})
        out.append({'id':row['id'],'arm':'direct','system':baseline.prompt('minimal-0'),'request':baseline.payload(row,'minimal-0'),
            'cap':16,'schema':None,'stage':'direct'})
    return out

def run(name):
    r=validate();cfg=r['models'][name];directory=D/name
    require(not (directory/'run.json').exists(),'Run already complete')
    require(snapshot_hashes(weights.CACHE,cfg)==r['snapshot_hashes'][name],'Checkpoint changed')
    base,execution,torch=runtime.load({**cfg,'max_new_tokens':512},weights.RUNTIME/'offload/minimal_claims_20261203'/name)
    td=gen.build_token_enforcer_tokenizer_data(base.tokenizer);eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    same_or_new(directory/'session.json',{'execution':execution,'eos_ids':eos,'registration_sha256':sha(D/'registration.json')})
    calls=[];specs=specifications(r,name)
    for i,s in enumerate(specs):
        p=directory/'journal'/(s['id']+'_'+s['arm']+'.json')
        if p.exists():call=read(p)
        else:
            start=time.perf_counter();torch.cuda.reset_peak_memory_stats()
            g=gen.emit(base,s['system'],s['request'],s['cap'],td,s['schema']);torch.cuda.synchronize()
            call={'spec':s,'generation':g,'seconds':time.perf_counter()-start,'peak_cuda_bytes':torch.cuda.max_memory_allocated()}
            same_or_new(p,call)
        calls.append(call);print(f"{name} {i+1}/{len(specs)} {s['id']} {s['arm']} {len(call['generation']['generated_token_ids'])} tokens",flush=True)
    validate();write_new(directory/'run.json',{'registration_sha256':sha(D/'registration.json'),'session_sha256':sha(directory/'session.json'),
        'completed_at_utc':now(),'calls':calls})

def audit(name):
    from transformers import AutoTokenizer
    r=validate();d=D/name;run=read(d/'run.json');session=read(d/'session.json');cfg=r['models'][name]
    require(run['registration_sha256']==sha(D/'registration.json') and run['session_sha256']==sha(d/'session.json'),'Run binding')
    require(session['execution']['actual_dtype']=='torch.bfloat16' and session['execution']['actual_revision']==cfg['model_revision'],'Runtime identity')
    tok=AutoTokenizer.from_pretrained(str(weights.snapshot(cfg)),use_fast=True,local_files_only=True);td=gen.build_token_enforcer_tokenizer_data(tok)
    specs=specifications(r,name);require(len(run['calls'])==len(specs),'Call census');rows={x['id']:x for x in r['cases']};parsed=[]
    for s,call in zip(specs,run['calls']):
        require(call['spec']==s and call==read(d/'journal'/(s['id']+'_'+s['arm']+'.json')),'Journal differs')
        g=call['generation'];gen.audit(g,tok,td,s['system'],s['request'],s['cap'],cfg,session['eos_ids'],s['schema'])
        if s['stage']=='minimal':p=api.parse(g,rows[s['id']],s['arm'])
        elif s['stage']=='direct':p={'label':baseline.parse(g) or 'execution_failure'}
        else:
            try:
                import json
                v=json.loads(g['raw_response'],object_pairs_hook=api.no_duplicates);p={'complete':g['ended_with_eos'],'json_valid':True,'claim':v.get('claim'),'empty':v.get('claim')==[]}
            except Exception:p={'complete':g['ended_with_eos'],'json_valid':False,'claim':None,'empty':None}
        parsed.append({'id':s['id'],'arm':s['arm'],'stage':s['stage'],'output':p,'raw_response':g['raw_response'],
            'seconds':call['seconds'],'input_tokens':len(g['prompt_input_ids']),'output_tokens':len(g['generated_token_ids']),
            'mean_raw_logprob':g['mean_nonspecial_generated_logprob']})
    same_or_new(d/'audit.json',{'run_sha256':sha(d/'run.json'),'replayed_calls':len(parsed),'outputs':parsed})
    print({'model':name,'replayed':len(parsed),'result':'PASS'})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run','audit']);p.add_argument('--model',choices=['3b','7b']);a=p.parse_args()
    if a.action=='freeze':freeze()
    else:globals()[a.action](a.model)
