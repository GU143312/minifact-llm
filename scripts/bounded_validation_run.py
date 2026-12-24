"""Frozen arithmetic/format pilot with actual token tracing."""
import argparse,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,now,require
from scripts import scope_contract_run as prior
from scripts.relation_semantic import same_or_new
from scope_contract import interface as old
from source_isolation import generation as gen
from grounded_validation import acceptance as direct
from grounded_validation.arithmetic import audit_spans
from runtime_sdpa_math import load
import bounded_validation as api
from bounded_validation_cases import math_cases,format_cases
import math_task_comparison as health

D=prior.previous.weights.RUNTIME/'experiments/bounded_validation_20261204'
PARENT=ROOT/'reports/scope_contract_20261203/manifest.json'
DATA=ROOT/'data/bounded_validation_20261204.json'
LOG=D.parent/'bounded_validation_20261204_tests.log'
FILES=['bounded_validation.py','bounded_validation_cases.py','scripts/bounded_validation_run.py',
       'tests/test_bounded_validation.py','docs/BOUNDED_VALIDATION_PROTOCOL.md','data/bounded_validation_20261204.json']


def specifications():
    out=[]
    def add(i,arm,system,request,cap,schema=None):out.append(dict(id=i,arm=arm,system=system,request=request,cap=cap,schema=schema))
    for h in health.HEALTH[:2]:add(h['id'],'copy',health.HEALTH_PROMPT,{'source':h['source']},96)
    for i,row in enumerate(format_cases()):
        for side in ('claim','evidence'):
            for v in (('old','bounded') if i%2==0 else ('bounded','old')):
                req=old.extraction_request(row,side) if v=='old' else api.request(row,side)
                add(row['id'],v+'_'+side,old.EXTRACT if v=='old' else api.PROMPT,req,384,
                    old.extraction_schema(req) if v=='old' else api.schema(req))
    for row in math_cases()[:6]:
        for arm in ('minimal','guided'):add(row['id'],arm,direct.prompt('minimal-0') if arm=='minimal' else old.GUIDED,direct.payload({**row,'context':{}},'minimal-0'),16)
    h=health.HEALTH[-1];add(h['id'],'copy',health.HEALTH_PROMPT,{'source':h['source']},96)
    return out


def parent():
    r=prior.validate();m=read(PARENT)
    require(all(sha(ROOT/f)==h for f,h in m['files'].items()),'Parent sources changed')
    require(all(sha(Path(f))==h for f,h in m['runtime'].items()),'Parent runtime changed')
    return r


def sources():return {f:sha(ROOT/f) for f in FILES}


def freeze():
    p=parent();same_or_new(DATA,{'math':math_cases(),'format':format_cases(),'human_confirmed':False})
    log=LOG.read_text(encoding='utf-8',errors='replace');require('Ran 30 tests' in log and '\nOK' in log,'Tests missing')
    require(prior.previous.snapshot_hashes(prior.previous.weights.CACHE,p['config'])==p['snapshot_hashes'],'Weights changed')
    write_new(D/'registration.json',dict(created_at_utc=now(),parent_sha256=sha(PARENT),sources=sources(),
        config=p['config'],packages=p['packages'],snapshot_hashes=p['snapshot_hashes'],data=read(DATA),
        specifications=specifications(),test_sha256=sha(LOG),human_confirmed_accuracy=None))
    print('FROZEN: 28 arithmetic records; 6 format packets; 39 model calls',flush=True)


def validate():
    p=parent();r=read(D/'registration.json')
    require(r['parent_sha256']==sha(PARENT) and r['sources']==sources(),'Source freeze changed')
    require(r['config']==p['config'] and r['packages']==prior.previous.packages()==p['packages'],'Environment changed')
    require(r['snapshot_hashes']==p['snapshot_hashes'],'Snapshot metadata changed')
    require(r['data']==read(DATA)=={'math':math_cases(),'format':format_cases(),'human_confirmed':False},'Data changed')
    require(r['specifications']==specifications() and r['test_sha256']==sha(LOG),'Spec/tests changed')
    return r


def output(spec,g):
    if spec['arm']=='copy':return prior.study.output({**spec,'cohort':'health'},g,[])
    if spec['arm'] in ('minimal','guided'):return {'label':direct.parse(g) or 'execution_failure'}
    v,side=spec['arm'].split('_');row=next(x for x in format_cases() if x['id']==spec['id'])
    return old.parse_extraction(g,row,side) if v=='old' else api.parse(g,row,side)


def arithmetic():
    r=validate();rows=r['data']['math']+read(prior.DATA)['cases'][12:14]  # prior N7a/b, explicitly seen
    require([x['id'] for x in rows[-2:]]==['N7a','N7b'],'Regression selection')
    results=[]
    for row in rows:
        result=api.dose_check(row);require(audit_spans(row,result),'Span mismatch')
        results.append({'id':row['id'],'input':row,'output':result})
    same_or_new(D/'arithmetic.json',{'registration_sha256':sha(D/'registration.json'),'cases':results})
    print({'arithmetic_records':len(results),'fresh_conformance':28,'seen_regression':2},flush=True)


def run():
    r=validate();require(not (D/'run.json').exists(),'Run already complete')
    require(prior.previous.snapshot_hashes(prior.previous.weights.CACHE,r['config'])==r['snapshot_hashes'],'Weights changed')
    with load(r['config'],prior.previous.weights.RUNTIME/'offload/bounded_validation_20261204') as (base,ex,torch):
        require(ex['device_map']==read(prior.D/'3b/session.json')['execution']['device_map'],'Placement changed')
        td=gen.build_token_enforcer_tokenizer_data(base.tokenizer)
        eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
        same_or_new(D/'session.json',dict(execution=ex,eos_ids=eos,registration_sha256=sha(D/'registration.json')))
        calls=[]
        for i,s in enumerate(r['specifications']):
            require(prior.previous.state(base,torch)==prior.previous.EXPECTED_STATE,'Runtime changed')
            path=D/'journal'/(s['id']+'_'+s['arm']+'.json')
            if path.exists():
                call=read(path);require(call['spec']==s and call['runtime_state']==prior.previous.EXPECTED_STATE,'Resume mismatch')
            else:
                torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                g=gen.emit(base,s['system'],s['request'],s['cap'],td,s['schema']);torch.cuda.synchronize()
                call=dict(spec=s,generation=g,seconds=time.perf_counter()-start,peak_cuda_bytes=torch.cuda.max_memory_allocated(),runtime_state=prior.previous.state(base,torch))
                same_or_new(path,call)
            calls.append(call);print(f"{i+1}/39 {s['id']} {s['arm']} {len(call['generation']['generated_token_ids'])} tokens",flush=True)
            if s['arm']=='copy':require(output(s,call['generation'])['exact_copy'],'Health failed')
        validate();write_new(D/'run.json',dict(registration_sha256=sha(D/'registration.json'),session_sha256=sha(D/'session.json'),completed_at_utc=now(),calls=calls))


def audit():
    from transformers import AutoTokenizer
    r=validate();run=read(D/'run.json');session=read(D/'session.json')
    require(run['registration_sha256']==session['registration_sha256']==sha(D/'registration.json') and run['session_sha256']==sha(D/'session.json'),'Run binding')
    ex=session['execution'];require(ex['actual_revision']==r['config']['model_revision'] and ex['actual_dtype']=='torch.bfloat16','Model identity')
    tok=AutoTokenizer.from_pretrained(str(prior.previous.weights.snapshot(r['config'])),local_files_only=True,use_fast=True)
    td=gen.build_token_enforcer_tokenizer_data(tok);out=[];require(len(run['calls'])==len(r['specifications'])==39,'Census')
    for s,c in zip(r['specifications'],run['calls']):
        require(c['spec']==s and c==read(D/'journal'/(s['id']+'_'+s['arm']+'.json')),'Journal binding')
        require(c['runtime_state']==prior.previous.EXPECTED_STATE,'Runtime state')
        g=c['generation'];gen.audit(g,tok,td,s['system'],s['request'],s['cap'],r['config'],session['eos_ids'],s['schema'])
        p=output(s,g)
        if s['arm']=='copy':require(p['exact_copy'],'Health failed')
        scores=[t['raw_logprob'] for t in g['token_trace'] if not t['special']]
        require(g['mean_nonspecial_generated_logprob']==(sum(scores)/len(scores) if scores else None),'Mean score')
        out.append(dict(id=s['id'],arm=s['arm'],output=p,raw_response=g['raw_response'],mean_raw_logprob=g['mean_nonspecial_generated_logprob'],
            input_tokens=len(g['prompt_input_ids']),output_tokens=len(g['generated_token_ids']),seconds=c['seconds'],peak_cuda_bytes=c['peak_cuda_bytes']))
    same_or_new(D/'audit.json',dict(run_sha256=sha(D/'run.json'),outputs=out,replayed_calls=39))
    print({'result':'PASS','calls':39,'health':3},flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['freeze','arithmetic','run','audit']);globals()[p.parse_args().action]()
