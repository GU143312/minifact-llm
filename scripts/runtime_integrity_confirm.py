"""Fresh confirmation of a qualified single-factor runtime candidate."""
import argparse
import contextlib
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,require,now
from scripts.runtime_integrity import D,validate,study,runtime,weights,gen,snapshot_hashes,same_or_new

H=D/'confirmation'
DATA=ROOT/'data/runtime_integrity_confirmation_20261203.json'
PRIORITY=['full_reduction','sdpa_math','no_cache']

def prepare():
    validate();write_new(H/'inputs.json',{'prepared_at_utc':now(),'data_sha256':sha(DATA),'script_sha256':sha(Path(__file__)),
        'data':read(DATA),'priority':PRIORITY,'scope':'Input set and selection priority fixed before diagnostic selection. Candidate requires all four diagnostic copies correct in both models; confirm 7B baseline versus selected arm on eight fresh cases, plus 3B baseline controls. No task-accuracy claim.'})

def freeze():
    validate();p=read(H/'inputs.json');require(p['data_sha256']==sha(DATA) and p['script_sha256']==sha(Path(__file__)),'Prepared confirmation changed')
    a=read(D/'audit.json');out=a['outputs']
    qualified=[]
    for arm in PRIORITY:
        rows=[x for x in out if x['arm']==arm]
        if len(rows)==8 and all(x['exact_copy'] for x in rows):qualified.append(arm)
    require(any(not x['exact_copy'] for x in out if x['model']=='7b' and x['arm']=='baseline'),'Baseline did not reproduce a failure')
    write_new(H/'decision.json',{'selected':qualified[0] if qualified else None,'qualified':qualified,'diagnostic_audit_sha256':sha(D/'audit.json'),
        'inputs_sha256':sha(H/'inputs.json'),'created_at_utc':now()})
    print({'qualified':qualified,'selected':qualified[0] if qualified else None})

def binding():
    r=validate();p=read(H/'inputs.json');d=read(H/'decision.json')
    require(p['data_sha256']==sha(DATA) and p['script_sha256']==sha(Path(__file__)) and d['inputs_sha256']==sha(H/'inputs.json'),'Confirmation binding')
    require(d['diagnostic_audit_sha256']==sha(D/'audit.json') and d['selected'] in PRIORITY,'No qualified candidate')
    return r,p,d

def specifications(name,p,d):
    out=[]
    for i,c in enumerate(p['data']['cases']):
        arms=['baseline'] if name=='3b' else (['baseline',d['selected']] if i%2==0 else [d['selected'],'baseline'])
        out.extend({'case':c,'arm':arm,'settings':study.ARMS[arm]} for arm in arms)
    return out

def run(name):
    from torch.nn.attention import sdpa_kernel,SDPBackend
    r,p,d=binding();cfg=r['models'][name];directory=H/name
    require(not (directory/'run.json').exists(),'Confirmation already complete')
    require(snapshot_hashes(weights.CACHE,cfg)==r['snapshot_hashes'][name],'Snapshot changed')
    base,execution,torch=runtime.load({**cfg,'max_new_tokens':96},weights.RUNTIME/'offload/runtime_integrity_confirmation_20261203'/name)
    td=gen.build_token_enforcer_tokenizer_data(base.tokenizer);eos=base.model.generation_config.eos_token_id
    same_or_new(directory/'session.json',{'execution':execution,'eos_ids':eos if isinstance(eos,list) else [eos],'decision_sha256':sha(H/'decision.json')})
    calls=[]
    for s in specifications(name,p,d):
        path=directory/'journal'/(s['case']['id']+'_'+s['arm']+'.json');settings=s['settings']
        if path.exists():call=read(path)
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
            same_or_new(path,call)
        calls.append(call);print(name,s['case']['id'],s['arm'],flush=True)
    binding();write_new(directory/'run.json',{'decision_sha256':sha(H/'decision.json'),'session_sha256':sha(directory/'session.json'),'calls':calls})

def audit():
    from transformers import AutoTokenizer
    r,p,d=binding();out=[]
    for name in ('3b','7b'):
        directory=H/name;run=read(directory/'run.json');session=read(directory/'session.json');cfg=r['models'][name]
        require(run['decision_sha256']==sha(H/'decision.json') and run['session_sha256']==sha(directory/'session.json'),'Confirmation run binding')
        tok=AutoTokenizer.from_pretrained(str(weights.snapshot(cfg)),local_files_only=True,use_fast=True);td=gen.build_token_enforcer_tokenizer_data(tok)
        specs=specifications(name,p,d);require(len(specs)==len(run['calls']),'Confirmation census')
        for s,call in zip(specs,run['calls']):
            require(s==call['spec'] and call==read(directory/'journal'/(s['case']['id']+'_'+s['arm']+'.json')),'Confirmation journal')
            g=call['generation'];gen.audit(g,tok,td,study.PROMPT,{'source':s['case']['source']},96,{**cfg,'use_cache':s['settings']['use_cache']},session['eos_ids'])
            require(call['actual_attention']==s['settings']['attention'] and call['actual_bf16_reduction']==s['settings']['bf16_reduction'],'Confirmation actual settings')
            out.append({'model':name,'id':s['case']['id'],'arm':s['arm'],'source':s['case']['source'],'raw_response':g['raw_response'],
                **study.evaluate(g['raw_response'],g['ended_with_eos'],s['case']['source']),'mean_raw_logprob':g['mean_nonspecial_generated_logprob'],
                'seconds':call['seconds'],'output_tokens':len(g['generated_token_ids'])})
    same_or_new(H/'audit.json',{'decision_sha256':sha(H/'decision.json'),'runs':{n:sha(H/n/'run.json') for n in ('3b','7b')},'outputs':out})
    print({(n,arm):sum(x['exact_copy'] for x in out if x['model']==n and x['arm']==arm) for n,arm in [('3b','baseline'),('7b','baseline'),('7b',d['selected'])]})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','freeze','run','audit']);p.add_argument('--model',choices=['3b','7b']);a=p.parse_args()
    if a.action=='run':run(a.model)
    else:globals()[a.action]()
