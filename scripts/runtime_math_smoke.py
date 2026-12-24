"""Actual-model integration check for the reusable MATH runtime context."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,require,sha,now
from scripts.runtime_integrity import D,validate,weights,snapshot_hashes,study,gen
from runtime_sdpa_math import load
H=D/'adapter_smoke'
FILES=['runtime_sdpa_math.py','scripts/runtime_math_smoke.py','tests/test_runtime_sdpa_math.py']

def freeze():
    r=validate();a=read(D/'confirmation/audit.json');rows=[x for x in a['outputs'] if x['model']=='7b' and x['arm']=='sdpa_math']
    require(len(rows)==8 and all(x['exact_copy'] for x in rows),'Fresh confirmation not fully passed')
    write_new(H/'registration.json',{'created_at_utc':now(),'source_hashes':{f:sha(ROOT/f) for f in FILES},
        'confirmation_audit_sha256':sha(D/'confirmation/audit.json'),'models':r['models'],
        'sources':{'3b':study.CASES[0]['source'],'7b':rows[0]['source']},
        'scope':'Two known-input integration checks of a reusable runtime, not additional held-out cases.'})

def binding():
    r=validate();p=read(H/'registration.json')
    require(p['source_hashes']=={f:sha(ROOT/f) for f in FILES} and p['confirmation_audit_sha256']==sha(D/'confirmation/audit.json'),'Smoke binding')
    return r,p

def reference(name):
    return read(D/'3b/journal/C0_sdpa_math.json') if name=='3b' else read(D/'confirmation/7b/journal/V1_sdpa_math.json')

def run(name):
    r,p=binding();cfg={**r['models'][name],'attention_implementation':'sdpa','sdpa_backend':'MATH','max_new_tokens':96}
    require(snapshot_hashes(weights.CACHE,cfg)==r['snapshot_hashes'][name],'Smoke snapshot')
    with load(cfg,weights.RUNTIME/'offload/runtime_math_smoke_20261203'/name) as (base,execution,torch):
        td=gen.build_token_enforcer_tokenizer_data(base.tokenizer)
        g=gen.emit(base,study.PROMPT,{'source':p['sources'][name]},96,td)
        eos=base.model.generation_config.eos_token_id
        result={'registration_sha256':sha(H/'registration.json'),'config':cfg,'execution':execution,
            'eos_ids':eos if isinstance(eos,list) else [eos],'generation':g}
    ref=reference(name)['generation']
    require(g['messages']==ref['messages'] and g['prompt_input_ids']==ref['prompt_input_ids'] and g['generated_token_ids']==ref['generated_token_ids'],'Reusable adapter changed output')
    write_new(H/(name+'.json'),result);print(name,g['raw_response'])

def audit():
    from transformers import AutoTokenizer
    r,p=binding();out=[]
    for name in ('3b','7b'):
        a=read(H/(name+'.json'));cfg=a['config'];e=a['execution'];g=a['generation']
        require(a['registration_sha256']==sha(H/'registration.json') and e['attention_implementation']=='sdpa' and
            e['sdpa_backend']=='MATH' and e['math_reduced_precision'] is False and e['actual_dtype']=='torch.bfloat16','Smoke identity')
        tok=AutoTokenizer.from_pretrained(str(weights.snapshot(cfg)),local_files_only=True,use_fast=True);td=gen.build_token_enforcer_tokenizer_data(tok)
        gen.audit(g,tok,td,study.PROMPT,{'source':p['sources'][name]},96,cfg,a['eos_ids'])
        ref=reference(name)['generation'];require(g['prompt_input_ids']==ref['prompt_input_ids'] and g['generated_token_ids']==ref['generated_token_ids'],'Smoke output binding')
        out.append({'model':name,'raw_response':g['raw_response'],**study.evaluate(g['raw_response'],g['ended_with_eos'],p['sources'][name]),'token_identical_to_diagnostic':True})
    write_new(H/'audit.json',{'outputs':out,'runs':{n:sha(H/(n+'.json')) for n in ('3b','7b')}});print(out)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','run','audit']);p.add_argument('--model',choices=['3b','7b']);a=p.parse_args()
    if a.action=='run':run(a.model)
    else:globals()[a.action]()
