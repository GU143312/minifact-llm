"""Immutable 2x2 development, fixed constrained joint/split validation."""
import copy
import importlib.metadata as metadata
import json
import time
from collections import Counter
from pathlib import Path
from next_eval.common import ROOT,read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new
from source_isolation import interface as api,generation
from news_structure import engine
from news_structure.alignment import decision_label
from grounded_validation import acceptance as baseline
import model_format_bf16_runtime as runtime
import model_format_runtime as weights
from relation_study import snapshot_hashes

RUNTIME=weights.RUNTIME/'experiments'
PARENT=ROOT/'reports/news_structure_20261202/artifact_manifest.json'
PREFLIGHT=RUNTIME/'source_isolation_preflight_20261202/preflight.json'
FILES=['source_isolation/__init__.py','source_isolation/interface.py','source_isolation/generation.py','source_isolation/runner.py',
       'scripts/source_isolation.py','tests/test_source_isolation.py','requirements-source-isolation.txt','docs/SOURCE_ISOLATION_PROTOCOL.md']
IDS=['MFN-1520','MFN-0224','MFN-2414','MFN-2804','EB12','EB29','NSV-0364','NSV-0068']
VERSIONS={'lm-format-enforcer':'0.11.3','interegular':'0.3.3','pydantic':'1.10.26','torch':'2.10.0+cu128','transformers':'4.57.6'}


def sources():
    m=read(PARENT);old={**m['frozen_sources'],**m['delivery_files']}
    require(all(sha(ROOT/p)==h for p,h in old.items()),'Prior frozen files changed')
    return {**old,**{p:sha(ROOT/p) for p in FILES}}


def packages():
    got={k:metadata.version(k) for k in VERSIONS};require(got==VERSIONS,'Pinned packages changed')
    return {d.metadata['Name']:d.version for d in metadata.distributions()}


def config():return read(ROOT/'configs/grounded_v1.json')


def prepare_dev(directory):
    regs=[read(RUNTIME/n/'registration.json') for n in ('news_structure_dev_compact_20261202','news_structure_validation_20261202')]
    rows={x['id']:x for r in regs for x in r['inputs']};refs={x['id']:x for r in regs for x in r['references']}
    bundle={'stage':'development','inputs':[rows[i] for i in IDS],'references':[refs[i] for i in IDS],
        'reference_status':'Prior Agent drafts, deliberately exposed; no new human adjudication',
        'selection':'Predeclared 8 source/condition failure cases, not chosen on this round outputs',
        'parent_manifest_sha256':sha(PARENT)}
    same_or_new(directory/'bundle.json',bundle)


def freeze(directory,bundle_path):
    b=read(bundle_path);require([r['id'] for r in b['inputs']]==[r['id'] for r in b['references']],'Bundle census')
    require(read(PREFLIGHT)['passed'],'Neutral preflight did not pass')
    prior=read(RUNTIME/'news_structure_dev_compact_20261202/registration.json')
    r={'version':'source-isolation-v1','created_at_utc':now(),'sources':sources(),'parent_manifest_sha256':sha(PARENT),
        'bundle_path':str(bundle_path),'bundle_sha256':sha(bundle_path),'stage':b['stage'],'inputs':b['inputs'],'references':b['references'],
        'model':config(),'snapshot_sha256':prior['snapshot_sha256'],'packages':packages(),'preflight_sha256':sha(PREFLIGHT),
        'prompts':{m:api.system(m) for m in api.TASKS},'caps':api.CAPS,'parser_config':generation.PARSER_CONFIG,
        'arms':list(api.ARMS) if b['stage']=='development' else ['JC','SC'],
        'schemas':{row['id']:{mode:api.schema(row,mode) for mode in api.TASKS} for row in b['inputs']},'formal_human_accuracy':None}
    p=directory/'registration.json'
    if p.exists():r['created_at_utc']=read(p)['created_at_utc']
    same_or_new(p,r);return r


def validate(directory):
    r=read(directory/'registration.json');require(r['sources']==sources() and r['parent_manifest_sha256']==sha(PARENT),'Source binding differs')
    require(r['model']==config() and r['packages']==packages() and r['preflight_sha256']==sha(PREFLIGHT),'Runtime changed')
    require(r['bundle_sha256']==sha(Path(r['bundle_path'])),'Bundle bytes changed')
    b=read(r['bundle_path']);require(r['inputs']==b['inputs'] and r['references']==b['references'],'Input/reference projection changed')
    require(r['prompts']=={m:api.system(m) for m in api.TASKS} and r['caps']==api.CAPS and r['parser_config']==generation.PARSER_CONFIG,'Interface changed')
    require(r['schemas']=={row['id']:{mode:api.schema(row,mode) for mode in api.TASKS} for row in r['inputs']},'Schemas changed')
    require(r['arms']==(list(api.ARMS) if r['stage']=='development' else ['JC','SC']),'Condition census changed')
    return r


def preflight(directory):
    packages();sources();cfg=config();base,execution,torch=runtime.load({**cfg,'max_new_tokens':2048},weights.RUNTIME/'offload/source_isolation_preflight_20261202')
    td=generation.build_token_enforcer_tokenizer_data(base.tokenizer);sys='Reply with only OK.';request={'task':'Neutral generator equivalence.'}
    a=base._generate(sys,request,trace_logits=True,max_new_tokens=16);same_or_new(directory/'old_neutral.json',a)
    b=generation.emit(base,sys,request,16,td);same_or_new(directory/'new_neutral.json',b)
    require(a['prompt_input_ids']==b['prompt_input_ids'] and a['generated_token_ids']==b['generated_token_ids'],'Free generator bridge differs')
    require(all(abs(x['raw_logprob']-y['raw_logprob'])<1e-6 for x,y in zip(a['token_trace'],b['token_trace'])),'Raw logits bridge differs')
    row={'text':'Ilex received 7 parcels.','context':{},'evidence':[{'question':'How many parcels did Ilex receive?','answer':'Ilex received 8 parcels.'}]}
    s=api.schema(row,'joint');g=generation.emit(base,api.system('joint'),api.request(row,'joint'),2048,td,s);same_or_new(directory/'schema_neutral.json',g)
    eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    generation.audit(g,base.tokenizer,td,api.system('joint'),api.request(row,'joint'),2048,cfg,eos,s)
    parsed=api.decode(g,row,'joint');require(parsed['schema_valid'],'Neutral constrained schema did not complete')
    out={'passed':True,'created_at_utc':now(),'sources':sources(),'packages':packages(),'execution':execution,'eos_ids':eos,
        'free_bridge_same_tokens':True,'free_bridge_max_raw_logprob_gap':max(abs(x['raw_logprob']-y['raw_logprob']) for x,y in zip(a['token_trace'],b['token_trace'])),
        'neutral_schema_valid':True,'neutral_schema_tokens':len(g['generated_token_ids']),
        'neutral_calls_sha256':{name:sha(directory/name) for name in ('old_neutral.json','new_neutral.json','schema_neutral.json')}}
    same_or_new(directory/'preflight.json',out);print({'passed':True,'neutral_schema_tokens':out['neutral_schema_tokens']},flush=True)


def run(directory):
    r=validate(directory);require(not (directory/'run.json').exists(),'Completed run exists')
    require(snapshot_hashes(weights.CACHE,r['model'])==r['snapshot_sha256'],'Checkpoint changed')
    base,execution,torch=runtime.load({**r['model'],'max_new_tokens':2048},weights.RUNTIME/'offload/source_isolation_20261202'/r['stage'])
    td=generation.build_token_enforcer_tokenizer_data(base.tokenizer);eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    same_or_new(directory/'session.json',{'execution':execution,'eos_ids':eos,'registration_sha256':sha(directory/'registration.json')})
    results=[]
    for i,row in enumerate(r['inputs']):
        arms=r['arms'];order=arms[i%len(arms):]+arms[:i%len(arms)]
        order=(['direct']+order) if i%2==0 else (order+['direct']);saved={'id':row['id'],'calls':{},'order':order}
        for arm in order:
            for mode in (('direct',) if arm=='direct' else api.MODES[arm]):
                key='direct' if arm=='direct' else arm+'_'+mode;p=directory/'journal'/row['id']/(key+'.json')
                if p.exists():call=read(p)
                else:
                    torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                    if arm=='direct':g=base._generate(baseline.prompt('minimal-0'),baseline.payload(row,'minimal-0'),trace_logits=True,max_new_tokens=16)
                    else:g=generation.emit(base,api.system(mode),api.request(row,mode),api.CAPS[mode],td,api.schema(row,mode) if arm.endswith('C') else None)
                    torch.cuda.synchronize();call={'generation':g,'elapsed_seconds':time.perf_counter()-start,'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated()}
                    same_or_new(p,call)
                saved['calls'][key]=call
                print(f"{r['stage']} {i+1}/{len(r['inputs'])} {row['id']} {key}: {len(call['generation']['generated_token_ids'])} tokens",flush=True)
        same_or_new(directory/'journal'/row['id']/'result.json',saved);results.append(saved)
    validate(directory);write_new(directory/'run.json',{'registration_sha256':sha(directory/'registration.json'),'session_sha256':sha(directory/'session.json'),'completed_at_utc':now(),'results':results})


def audit(directory):
    from transformers import AutoTokenizer
    r=validate(directory);run=read(directory/'run.json');session=read(directory/'session.json')
    require(run['registration_sha256']==sha(directory/'registration.json') and run['session_sha256']==sha(directory/'session.json'),'Run binding differs')
    require(session['execution']['actual_dtype']=='torch.bfloat16' and session['execution']['actual_revision']==r['model']['model_revision'],'Execution dtype/revision differs')
    tok=AutoTokenizer.from_pretrained(str(weights.snapshot(r['model'])),use_fast=True,local_files_only=True)
    td=generation.build_token_enforcer_tokenizer_data(tok);ledger=[];parsed={};count=0;format_counts={};cost={}
    require([x['id'] for x in run['results']]==[x['id'] for x in r['inputs']],'Run case census differs')
    for row,ref,saved in zip(r['inputs'],r['references'],run['results']):
        require(saved==read(directory/'journal'/row['id']/'result.json'),'Journal differs');pred={};structures={}
        expected={'direct'}|{arm+'_'+mode for arm in r['arms'] for mode in api.MODES[arm]};require(set(saved['calls'])==expected,'Call census differs')
        for key,call in saved['calls'].items():
            require(call==read(directory/'journal'/row['id']/(key+'.json')),'Call bytes differ');g=call['generation']
            if key=='direct':baseline.audit(g,tok,row,'minimal-0',r['model'],session['eos_ids'])
            else:
                arm,mode=key.split('_');generation.audit(g,tok,td,api.system(mode),api.request(row,mode),api.CAPS[mode],r['model'],session['eos_ids'],api.schema(row,mode) if arm.endswith('C') else None)
            count+=1
        pred['direct']=baseline.parse(saved['calls']['direct']['generation']) or 'execution_failure'
        oracle=engine.evaluate(ref['structure'],row);pred['reference_structure']=decision_label(oracle);structures['reference_structure']=oracle
        for arm in r['arms']:
            calls={mode:saved['calls'][arm+'_'+mode] for mode in api.MODES[arm]};out=api.evaluate(calls,row,arm);pred[arm]=api.label(out);structures[arm]=out
            pred[arm+'_fallback']=out['relation'] if out['relation'] is not None else pred['direct']
            fc=format_counts.setdefault(arm,Counter());fc['packets']+=1;fc['schema_valid_packets']+=all(p['schema_valid'] for p in out['decodes'].values())
            fc['executable_packets']+=pred[arm]!='execution_failure';fc['relation_outputs']+=out['relation'] is not None
            c=cost.setdefault(arm,Counter())
            for call in calls.values():
                g=call['generation'];c['calls']+=1;c['generated_tokens']+=len(g['generated_token_ids']);c['input_tokens']+=len(g['prompt_input_ids']);c['seconds']+=call['elapsed_seconds']
                c['forced_steps']+=sum(t.get('raw_argmax_allowed') is False for t in g['token_trace'])
        parsed[row['id']]=structures;ledger.append({'id':row['id'],'reference_relation':ref['reference_relation'],'predictions':pred})
    methods=list(ledger[0]['predictions']);cells={}
    for method in methods:
        cells[method]={'by_reference_class':{k:{'agree':sum(x['predictions'][method]==k for x in ledger if x['reference_relation']==k),'total':sum(x['reference_relation']==k for x in ledger)} for k in ('supports','contradicts','unresolved','needs_review')},
            'prediction_counts':dict(Counter(x['predictions'][method] for x in ledger))}
    result={'registration_sha256':sha(directory/'registration.json'),'run_sha256':sha(directory/'run.json'),'actual_generation_records_replayed':count,
        'format_counts':{k:dict(v) for k,v in format_counts.items()},'cost':{k:dict(v) for k,v in cost.items()},'cells':cells,'ledger':ledger,'structures':parsed,
        'scope':'Agent draft references, same frozen engine; not formal human accuracy','formal_human_accuracy':None,'production_promotion':False}
    same_or_new(directory/'metrics.json',result);print(json.dumps({k:v for k,v in result.items() if k not in ('structures','ledger')},indent=2));return result
