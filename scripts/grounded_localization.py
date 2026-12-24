"""Freeze, run and audit the exposed-case grounding localization study."""
import argparse
import json
import random
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new
from grounded_validation import oracles,localization as method
import model_format_runtime as weights
import model_format_bf16_runtime as runtime
from relation_study import snapshot_hashes

PREVIOUS=ROOT/'reports/model_format_20261202'
PARENT=weights.RUNTIME/'experiments/model_format_bf16_20261202'
FILES=['grounded_validation/__init__.py','grounded_validation/oracles.py','grounded_validation/localization.py',
       'scripts/grounded_localization.py','tests/test_grounded_localization.py',
       'docs/GROUNDED_VALIDATION_PLAN.md']


def bindings():
    old=read(PREVIOUS/'artifact_manifest.json')
    for path,digest in old['source_files_sha256'].items():require(sha(ROOT/path)==digest,'Historical source differs: '+path)
    for path,digest in old['files_sha256'].items():require(sha(PREVIOUS/path)==digest,'Previous report differs: '+path)
    return {**old['source_files_sha256'],**{p:sha(ROOT/p) for p in FILES}}


def freeze(directory):
    rows,refs=oracles.build();old=read(PARENT/'registration.json')
    reg={'version':'grounded-localization-v1','created_at_utc':now(),'sources':bindings(),
        'previous_manifest_sha256':sha(PREVIOUS/'artifact_manifest.json'),
        'parent_registration_sha256':sha(PARENT/'registration.json'),
        'models':old['models'],'three_b_snapshot_sha256':old['three_b_snapshot_sha256'],
        'seven_b_official_manifest':old['seven_b_official_manifest'],
        'inputs':rows,'expectations':refs,'conditions':list(method.CONDITIONS),
        'prompts':{c:method.prompt(c) for c in method.CONDITIONS},
        'model_order':['3b','7b'],'calls_per_model':180,
        'scope':'Previously exposed diagnostic cases. Agent-curated oracle transformations, not independent human gold or an automatic extraction result.',
        'interpretation':'Expanded/structured are representation bundles including supplied context. Minimal changes an instruction bundle, not length alone. No output-based tuning in this study.',
        'development_flag':{'net_gain':6,'no_class_regression':True,'each_class':10,'valid_primary':35,'anchors':9},
        'selection_boundary':'No production promotion. Select a subsequent implementation only after both models finish; oracle gains must be reproduced by an automatic method before they count as system improvement.',
        'numeric_boundary':'BF16 avoids the observed FP16 7B failure; previous prefix-path tolerance remains unresolved.'}
    path=directory/'registration.json'
    if path.exists():
        existing=read(path);reg['created_at_utc']=existing['created_at_utc'];require(existing==reg,'Registration differs')
    else:write_new(path,reg)
    return reg


def validate(directory):
    reg=read(directory/'registration.json')
    require(reg['sources']==bindings(),'Frozen sources changed')
    require(reg['previous_manifest_sha256']==sha(PREVIOUS/'artifact_manifest.json'),'Previous manifest changed')
    require(reg['parent_registration_sha256']==sha(PARENT/'registration.json'),'Parent registration changed')
    rows,refs=oracles.build()
    require(rows==reg['inputs'] and refs==reg['expectations'],'Inputs/reference changed')
    require(reg['prompts']=={c:method.prompt(c) for c in method.CONDITIONS},'Prompt changed')
    require(reg['models']==read(PARENT/'registration.json')['models'],'Model settings changed')
    return reg


def run(directory,name):
    reg=validate(directory);config=reg['models'][name];out=directory/name
    require(not (out/'run.json').exists(),'Completed run exists')
    if name=='7b':same_or_new(out/'official_file_checks.json',weights.verify_seven(reg['seven_b_official_manifest']))
    else:require(snapshot_hashes(weights.CACHE,config)==reg['three_b_snapshot_sha256'],'3B weights changed')
    base,execution,torch=runtime.load(config,weights.RUNTIME/'offload/grounded_localization_20261202'/name)
    eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    same_or_new(out/'session.json',{'registration_sha256':sha(directory/'registration.json'),'execution':execution,'eos_ids':eos})
    if not (out/'warmup.json').exists():write_new(out/'warmup.json',base._generate('Reply with only OK.',{'task':'Runtime warm-up.'},trace_logits=True,max_new_tokens=16))
    results=[]
    for index,row in enumerate(reg['inputs']):
        value={'id':row['id'],'calls':{}};conditions=list(method.CONDITIONS)
        conditions=conditions[index%4:]+conditions[:index%4]
        for condition in conditions:
            path=out/'journal'/row['id']/(condition+'.json')
            if path.exists():call=read(path)
            else:
                torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                g=base._generate(method.prompt(condition),method.payload(row,condition),trace_logits=True,max_new_tokens=16)
                torch.cuda.synchronize()
                call={'generation':g,'relation':method.parse(g),'elapsed_seconds':time.perf_counter()-start,
                      'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated()}
            method.audit_generation(call['generation'],base.tokenizer,row,condition,config,eos)
            require(call['relation']==method.parse(call['generation']),'Stored parser result differs')
            same_or_new(path,call);value['calls'][condition]=call
        same_or_new(out/'journal'/row['id']/'result.json',value);results.append(value)
        print(f'{name}: {index+1}/45',flush=True)
    validate(directory)
    write_new(out/'run.json',{'registration_sha256':sha(directory/'registration.json'),
        'session_sha256':sha(out/'session.json'),'completed_at_utc':now(),'results':results})
    print('Completed '+name,flush=True)


def effect(ledger,positive,negative):
    diffs=[int(r['predictions'][positive]==r['expected'])-int(r['predictions'][negative]==r['expected']) for r in ledger]
    groups=list(dict.fromkeys(r['group'] for r in ledger))
    totals={g:sum(d for d,r in zip(diffs,ledger) if r['group']==g) for g in groups}
    rng=random.Random(20261202)
    samples=sorted(sum(totals[rng.choice(groups)] for _ in groups)/len(ledger)*100 for _ in range(10000))
    return {'corrected':sum(d==1 for d in diffs),'harmed':sum(d==-1 for d in diffs),'net_correct':sum(diffs),
        'percentage_points':sum(diffs)/len(ledger)*100,'group_bootstrap_95_percentile_pp':[samples[249],samples[9749]]}


def audit(directory):
    from transformers import AutoTokenizer
    reg=validate(directory);runs={};cells={};sessions={};counts={};bridges={};common={};tokens=0
    inputs={r['id']:r for r in reg['inputs']}
    for name in ('3b','7b'):
        run=read(directory/name/'run.json');sessions[name]=read(directory/name/'session.json')
        require(run['registration_sha256']==sha(directory/'registration.json') and run['session_sha256']==sha(directory/name/'session.json'),'Run binding differs')
        require([r['id'] for r in run['results']]==[r['id'] for r in reg['inputs']],'Case census differs')
        require(sessions[name]['execution']['actual_dtype']=='torch.bfloat16' and sessions[name]['execution']['all_parameter_dtypes']==['torch.bfloat16'],'Precision differs')
        require(sessions[name]['execution']['actual_revision']==reg['models'][name]['model_revision'],'Revision differs')
        tokenizer=AutoTokenizer.from_pretrained(str(weights.snapshot(reg['models'][name])),use_fast=True,local_files_only=True)
        old={r['id']:r for r in read(PARENT/name/'run.json')['results']};bridge=[]
        for row in run['results']:
            require(row==read(directory/name/'journal'/row['id']/'result.json'),'Row journal differs')
            require(set(row['calls'])==set(method.CONDITIONS),'Condition census differs')
            for c,call in row['calls'].items():
                require(call==read(directory/name/'journal'/row['id']/(c+'.json')),'Call journal differs')
                method.audit_generation(call['generation'],tokenizer,inputs[row['id']],c,reg['models'][name],sessions[name]['eos_ids'])
                require(call['relation']==method.parse(call['generation']),'Parse differs')
                g=call['generation'];tokens+=len(g['generated_token_ids']);key=(row['id'],c)
                pair=(g['messages'],g['prompt_input_ids'])
                if name=='3b':common[key]=pair
                else:require(common[key]==pair,'Cross-model prompt text/encoding differs')
            g=row['calls']['raw']['generation'];p=old[row['id']]['calls']['semantic-0']['generation']
            require(g['messages']==p['messages'] and g['prompt_input_ids']==p['prompt_input_ids'],'Old baseline input differs')
            identical=g['generated_token_ids']==p['generated_token_ids']
            bridge.append({'id':row['id'],'same_tokens':identical,'max_token_logprob_gap':
                max(abs(a['raw_logprob']-b['raw_logprob']) for a,b in zip(g['token_trace'],p['token_trace'])) if identical else None})
        counts[name]=sum(len(r['calls']) for r in run['results']);require(counts[name]==180,'Call count differs')
        bridges[name]=bridge;runs[name]={r['id']:r for r in run['results']}
        for c in method.CONDITIONS:cells[name+'-'+c]=method.metrics(run['results'],reg['expectations'],c)
    require(sessions['3b']['execution']['runtime']==sessions['7b']['execution']['runtime'],'Runtime differs')
    ledger=[{'id':r['id'],'group':r['group'],'expected':r['relation'],
        'predictions':{name+'-'+c:runs[name][r['id']]['calls'][c]['relation'] for name in runs for c in method.CONDITIONS}}
        for r in reg['expectations'] if r['kind']=='primary']
    effects={name+'-'+c:effect(ledger,name+'-'+c,name+'-raw') for name in runs for c in method.CONDITIONS if c!='raw'}
    flags={}
    for name in runs:
        for c in method.CONDITIONS:
            cell=cells[name+'-'+c];base=cells[name+'-raw']
            flags[name+'-'+c]={'each_class_at_least_10':all(v['correct']>=10 for v in cell['by_class'].values()),
                'valid_at_least_35':cell['valid']>=35,'anchors_9':cell['anchors_correct']==9,
                'net_gain_at_least_6':cell['correct']-base['correct']>=6,
                'no_class_regression':all(cell['by_class'][k]['correct']>=base['by_class'][k]['correct'] for k in base['by_class'])}
    result={'registration_sha256':sha(directory/'registration.json'),'run_sha256':{n:sha(directory/n/'run.json') for n in runs},
        'counts':counts,'cells':cells,'effects':effects,'development_flags':flags,'ledger':ledger,'history_bridges':bridges,
        'replay_checks':{'actual_generation_records':sum(counts.values()),'generated_tokens':tokens,'identical_cross_model_prompt_pairs':len(common)},
        'order_stability_measured':False,'production_promotion':False}
    same_or_new(directory/'metrics.json',result)
    print(json.dumps({k:result[k] for k in ('counts','effects','development_flags','replay_checks')},indent=2),flush=True)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['freeze','run','audit'])
    p.add_argument('--directory',type=Path,required=True);p.add_argument('--model',choices=['3b','7b']);a=p.parse_args()
    if a.action=='freeze':freeze(a.directory)
    elif a.action=='audit':audit(a.directory)
    else:
        require(a.model is not None,'Choose model')
        try:run(a.directory,a.model)
        except Exception as error:
            path=a.directory/a.model/'failure.json'
            if not path.exists():write_new(path,{'failed_at_utc':now(),'type':type(error).__name__,'error':str(error)})
            raise
