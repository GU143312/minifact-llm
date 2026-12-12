"""Registered BF16 runtime amendment; reuse frozen corpus and scoring unchanged."""
import argparse
import copy
import json
import math
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new
from scripts import model_format as original
import model_format_study as method
import model_format_runtime as original_runtime
import model_format_bf16_runtime as runtime
from relation_study import snapshot_hashes

PARENT=original_runtime.RUNTIME/'experiments/model_format_20261202'
FILES=['model_format_bf16_runtime.py','scripts/model_format_bf16.py',
       'scripts/diagnose_model_format_runtime.py','scripts/preflight_model_format_bf16.py',
       'docs/MODEL_FORMAT_BF16_AMENDMENT.md','tests/test_model_format_bf16.py']
EVIDENCE=['registration.json','3b/run.json','7b/failure.json',
          'seven_b_neutral_numeric_diagnostic.json','seven_b_bf16_neutral_preflight.json']


def amendment_sources():return {p:sha(ROOT/p) for p in FILES}


def amended_plan(parent):
    plan=copy.deepcopy(parent);plan.pop('created_at_utc',None)
    plan['version']='model-format-bf16-amendment-v1'
    for config in plan['models'].values():config['dtype']='bfloat16'
    plan['placement']={'3b':'shared BF16 loader, GPU5GiB CPU4GiB',
                       '7b':'shared BF16 loader, GPU5GiB CPU8GiB, E: spill'}
    plan['amendment']={
        'reason':'7B FP16 neutral warm-up failed before evaluation; layer 27 and final vocabulary logits contained NaNs. Same neutral BF16 warm-up succeeded.',
        'decision_basis':'Neutral numerical feasibility only; no 7B formal case was run before amendment.',
        'exposure':'3B FP16 results were already visible. Same frozen corpus reused for a symmetric precision amendment, not a new blind test.',
        'comparison':'Both models rerun entirely in BF16; FP16 results excluded from the four primary cells.',
        'bridge':'Six old 3B FP16 controls rerun in BF16 for descriptive precision comparison; matching tokens or scores is not an acceptance condition.',
        'execution_order':['7b','3b'],
        'parent_directory':str(PARENT),
        'parent_evidence_sha256':{p:sha(PARENT/p) for p in EVIDENCE}}
    plan['amendment_sources']=amendment_sources()
    return plan


def validate(directory):
    reg=read(directory/'registration.json')
    require(original.sources()==reg['sources'],'Frozen original sources changed')
    require(sha(original.PREVIOUS)==reg['previous_manifest_sha256'],'Previous history changed')
    require({k:v for k,v in reg.items() if k!='created_at_utc'}==amended_plan(read(PARENT/'registration.json')),
            'Amendment source, evidence or plan changed')
    return reg


def freeze(directory):
    require(not (PARENT/'7b/run.json').exists() and not list((PARENT/'7b/journal').glob('*/*.json')),
            'FP16 7B evaluation unexpectedly exists')
    preflight=read(PARENT/'seven_b_bf16_neutral_preflight.json');g=preflight['generation']
    require(g['raw_response'].strip()=='OK' and g['ended_with_eos'] and
            all(math.isfinite(t['raw_logprob']) and math.isfinite(t['full_vocab_entropy_nats']) for t in g['token_trace']),
            'Neutral BF16 preflight did not pass')
    path=directory/'registration.json';plan=amended_plan(read(PARENT/'registration.json'))
    if path.exists():require({k:v for k,v in read(path).items() if k!='created_at_utc'}==plan,'Registration differs')
    else:write_new(path,{**plan,'created_at_utc':now()})
    same_or_new(directory/'tokenizer_preflight.json',read(PARENT/'tokenizer_preflight.json'))
    return validate(directory)


def run_model(directory,name):
    reg=validate(directory);config=reg['models'][name]
    require(not (directory/name/'run.json').exists(),'Completed model run; use audit')
    if name=='7b':
        same_or_new(directory/name/'official_file_checks.json',original_runtime.verify_seven(reg['seven_b_official_manifest']))
    else:
        require(snapshot_hashes(original_runtime.CACHE,config)==reg['three_b_snapshot_sha256'],'3B weights changed')
    base,execution,torch=runtime.load(config,original_runtime.RUNTIME/'offload/model_format_bf16_20261202'/name)
    eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    token_contract={f:{str(i):{label:base.tokenizer.encode(label,add_special_tokens=False) for label in method.labels(f,i)}
                       for i in range(3)} for f in method.FORMS}
    same_or_new(directory/name/'session.json',{'registration_sha256':sha(directory/'registration.json'),
        'execution':execution,'eos_ids':eos,'answer_token_ids':token_contract})
    warm_path=directory/name/'warmup.json'
    if not warm_path.exists():
        write_new(warm_path,base._generate('Reply with only OK.',{'task':'Runtime warm-up.'},trace_logits=True,max_new_tokens=16))
    if name=='3b':
        bridge=[]
        for n,(path,digest) in enumerate(reg['controls'].items()):
            require(sha(path)==digest,'Historical control changed')
            old=read(path);dest=directory/name/'controls'/f'{n}.json'
            g=read(dest) if dest.exists() else base._generate(old['messages'][0]['content'],json.loads(old['messages'][1]['content']),trace_logits=True,max_new_tokens=16)
            same_or_new(dest,g)
            require(g['messages']==old['messages'] and g['prompt_input_ids']==old['prompt_input_ids'],'Bridge prompt differs')
            identical=g['generated_token_ids']==old['generated_token_ids']
            delta=max(abs(a['raw_logprob']-b['raw_logprob']) for a,b in zip(g['token_trace'],old['token_trace'])) if identical else None
            bridge.append({'source':path,'same_tokens':identical,'max_token_logprob_gap':delta})
        same_or_new(directory/name/'bridge.json',bridge)
    refs={r['id']:r for r in reg['expectations']};results=[]
    for index,row in enumerate(reg['inputs']):
        folder=directory/name/'journal'/row['id'];saved={'id':row['id'],'calls':{}}
        slots=original.conditions(refs[row['id']]['kind']);slots=slots[index%len(slots):]+slots[:index%len(slots)]
        for form,rotation in slots:
            key=f'{form}-{rotation}';path=folder/(key+'.json')
            if path.exists():value=read(path)
            else:
                torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                g=base._generate(method.system(form,rotation),method.request(row),trace_logits=True,max_new_tokens=16)
                torch.cuda.synchronize()
                value={'generation':g,'elapsed_seconds':time.perf_counter()-start,
                       'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated(),'relation':method.parse(g,form,rotation)}
            method.audit_generation(value['generation'],base.tokenizer,row,form,rotation,config,eos)
            require(value['relation']==method.parse(value['generation'],form,rotation),'Parsed relation differs')
            same_or_new(path,value);saved['calls'][key]=value
        same_or_new(folder/'result.json',saved);results.append(saved)
        print(f'{name}: {index+1}/{len(reg["inputs"])} ({refs[row["id"]]["kind"]})',flush=True)
    validate(directory)
    write_new(directory/name/'run.json',{'registration_sha256':sha(directory/'registration.json'),
        'session_sha256':sha(directory/name/'session.json'),'completed_at_utc':now(),'results':results})
    print('Completed '+name,flush=True)


def audit(directory):
    reg=validate(directory)
    for model in ('3b','7b'):
        execution=read(directory/model/'session.json')['execution']
        require(execution['actual_dtype']=='torch.bfloat16' and execution['all_parameter_dtypes']==['torch.bfloat16'],
                'Mixed or incorrect precision')
        require(execution['actual_revision']==reg['models'][model]['model_revision'],'Revision differs')
    return original.audit(directory)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['freeze','run','audit']);p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--model',choices=['3b','7b']);a=p.parse_args()
    if a.action=='freeze':freeze(a.directory)
    elif a.action=='audit':audit(a.directory)
    else:
        require(a.model is not None,'Choose model')
        try:run_model(a.directory,a.model)
        except Exception as error:
            failure=a.directory/a.model/'failure.json'
            if not failure.exists():write_new(failure,{'failed_at_utc':now(),'type':type(error).__name__,'error':str(error)})
            raise
