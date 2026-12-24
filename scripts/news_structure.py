"""Freeze/run/audit natural-news ideal-vs-automatic structure diagnosis."""
import argparse
import copy
import json
import sys
import time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new
from news_structure import engine,prompt,development
from grounded_validation import acceptance as baseline
import model_format_bf16_runtime as runtime
import model_format_runtime as weights
from relation_study import snapshot_hashes

FILES=['news_structure/__init__.py','news_structure/engine.py','news_structure/prompt.py',
       'news_structure/development.py','scripts/news_structure.py','tests/test_news_structure_engine.py','docs/NEWS_STRUCTURE_PROTOCOL.md']
HISTORY=ROOT/'reports/grounded_validation_20261202/artifact_manifest.json'


def sources():
    old=read(HISTORY);files={**old['frozen_sources'],**old['delivery_sources']}
    require(all(sha(ROOT/p)==h for p,h in files.items()),'Earlier frozen source changed')
    return {**files,**{p:sha(ROOT/p) for p in FILES}}


def prepare_dev(directory):
    bundle={'stage':'development','created_at_utc':now(),'inputs':development.inputs(),'references':development.drafts(),
            'selection':'Purposive 12 exposed historical packets, not selected on new model outputs; one approximation-review case retained',
            'reference_status':'Agent drafts pending human structural confirmation; previous EB12/29 relation clarifications only',
            'source_sha256':{p:sha(ROOT/p) for p in ('data/next_eval_v2/inputs.json','reports/evaluation_basis_20261201/packet.json')}}
    path=directory/'bundle.json'
    if path.exists():bundle['created_at_utc']=read(path)['created_at_utc']
    same_or_new(path,bundle)


def freeze(directory,bundle_path):
    bundle=read(bundle_path);require(len(bundle['inputs'])==len(bundle['references']),'Input/reference census differs')
    require([x['id'] for x in bundle['inputs']]==[x['id'] for x in bundle['references']],'Input/reference ordering differs')
    config=read(ROOT/'configs/grounded_v1.json')
    old=read(weights.RUNTIME/'experiments/grounded_localization_20261202/registration.json')
    reg={'version':'natural-news-structure-v1','created_at_utc':now(),'sources':sources(),
         'history_manifest_sha256':sha(HISTORY),'bundle_sha256':sha(bundle_path),'bundle_path':str(bundle_path),
         'model':config,'snapshot_sha256':old['three_b_snapshot_sha256'],'prompt':prompt.PROMPT,
         'extraction_cap':prompt.CAP,'decision_cap':16,'stage':bundle['stage'],
         'inputs':bundle['inputs'],'references':bundle['references'],'human_confirmed':False,
         'denominator':'Every selected packet, including invalid output/review; draft-reference agreement only'}
    path=directory/'registration.json'
    if path.exists():reg['created_at_utc']=read(path)['created_at_utc']
    same_or_new(path,reg);return reg


def validate(directory):
    reg=read(directory/'registration.json');require(reg['sources']==sources(),'Registered source changed')
    require(reg['history_manifest_sha256']==sha(HISTORY),'Earlier manifest changed')
    require(reg['bundle_sha256']==sha(Path(reg['bundle_path'])),'Bundle changed')
    require(reg['prompt']==prompt.PROMPT and reg['extraction_cap']==prompt.CAP,'Prompt/cap changed')
    return reg


def run(directory):
    reg=validate(directory);require(not (directory/'run.json').exists(),'Completed run exists')
    config=reg['model'];require(snapshot_hashes(weights.CACHE,config)==reg['snapshot_sha256'],'Checkpoint changed')
    base,execution,torch=runtime.load(config,weights.RUNTIME/'offload/news_structure_20261202'/reg['stage'])
    eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    same_or_new(directory/'session.json',{'registration_sha256':sha(directory/'registration.json'),'execution':execution,'eos_ids':eos})
    if not (directory/'warmup.json').exists():write_new(directory/'warmup.json',base._generate('Reply with only OK.',{'task':'Runtime warm-up.'},trace_logits=True,max_new_tokens=16))
    results=[]
    for i,row in enumerate(reg['inputs']):
        result={'id':row['id'],'calls':{}}
        for condition in (('direct','extract') if i%2==0 else ('extract','direct')):
            path=directory/'journal'/row['id']/(condition+'.json')
            if path.exists():call=read(path)
            else:
                torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                g=base._generate(prompt.PROMPT,prompt.request(row),trace_logits=True,max_new_tokens=prompt.CAP) if condition=='extract' else base._generate(baseline.prompt('minimal-0'),baseline.payload(row,'minimal-0'),trace_logits=True,max_new_tokens=16)
                torch.cuda.synchronize()
                call={'generation':g,'elapsed_seconds':time.perf_counter()-start,'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated()}
            if condition=='extract':prompt.audit(call['generation'],base.tokenizer,row,config,eos)
            else:baseline.audit(call['generation'],base.tokenizer,row,'minimal-0',config,eos)
            same_or_new(path,call);result['calls'][condition]=call
        same_or_new(directory/'journal'/row['id']/'result.json',result);results.append(result)
        print(f"{reg['stage']}: {i+1}/{len(reg['inputs'])}",flush=True)
    validate(directory)
    write_new(directory/'run.json',{'registration_sha256':sha(directory/'registration.json'),'session_sha256':sha(directory/'session.json'),
        'completed_at_utc':now(),'results':results})


def relation_label(result):return result['relation'] if result['relation'] is not None else 'needs_review'


def audit(directory):
    from transformers import AutoTokenizer
    reg=validate(directory);run=read(directory/'run.json');session=read(directory/'session.json')
    require(run['registration_sha256']==sha(directory/'registration.json') and run['session_sha256']==sha(directory/'session.json'),'Run binding differs')
    require(session['execution']['actual_dtype']=='torch.bfloat16' and session['execution']['actual_revision']==reg['model']['model_revision'],'Wrong runtime')
    tok=AutoTokenizer.from_pretrained(str(weights.snapshot(reg['model'])),use_fast=True,local_files_only=True)
    require([r['id'] for r in run['results']]==[r['id'] for r in reg['inputs']],'Run census differs')
    ledger=[];parsed={};calls=0
    for row,reference,saved in zip(reg['inputs'],reg['references'],run['results']):
        require(saved==read(directory/'journal'/row['id']/'result.json'),'Journal mismatch')
        for name,call in saved['calls'].items():
            require(call==read(directory/'journal'/row['id']/(name+'.json')),'Call mismatch')
            if name=='extract':prompt.audit(call['generation'],tok,row,reg['model'],session['eos_ids'])
            else:baseline.audit(call['generation'],tok,row,'minimal-0',reg['model'],session['eos_ids'])
            calls+=1
        require(set(saved['calls'])=={'direct','extract'},'Call conditions differ')
        oracle=engine.evaluate(reference['structure'],row);auto=engine.parse(saved['calls']['extract']['generation'],row)
        direct=baseline.parse(saved['calls']['direct']['generation'])
        parsed[row['id']]={'oracle':oracle,'automatic':auto}
        ledger.append({'id':row['id'],'event_group':reference['event_group'],'reference_relation':reference['reference_relation'],
            'predictions':{'direct':direct or 'needs_review','oracle':relation_label(oracle),'automatic':relation_label(auto),
                'hybrid':relation_label(auto) if auto['relation'] is not None else direct or 'needs_review'},
            'automatic_status':auto['status'],'oracle_status':oracle['status'],
            'extraction_tokens':len(saved['calls']['extract']['generation']['generated_token_ids']),
            'extraction_ended_with_eos':saved['calls']['extract']['generation']['ended_with_eos']})
    cells={}
    for name in ('direct','oracle','automatic','hybrid'):
        classes={label:{'agree':sum(r['predictions'][name]==label for r in ledger if r['reference_relation']==label),
                        'total':sum(r['reference_relation']==label for r in ledger)} for label in ('supports','contradicts','unresolved','needs_review')}
        cells[name]={'draft_agreement':sum(r['predictions'][name]==r['reference_relation'] for r in ledger),'total':len(ledger),
                     'by_reference_class':classes,'prediction_counts':dict(Counter(r['predictions'][name] for r in ledger))}
    result={'registration_sha256':sha(directory/'registration.json'),'run_sha256':sha(directory/'run.json'),
        'actual_generation_records_replayed':calls,'scope':'Exploratory agreement with Agent draft references; NOT formal news accuracy',
        'formal_accuracy':None,'human_confirmed_structures':0,'cells':cells,'ledger':ledger,'structures':parsed,
        'status_counts':dict(Counter(r['automatic_status'] for r in ledger)),
        'generation_seconds':{c:sum(r['calls'][c]['elapsed_seconds'] for r in run['results']) for c in ('direct','extract')},
        'semantic_extraction_metrics':'Pending separately documented Agent semantic alignment; no exact-field match masquerades as semantic recall',
        'production_promotion':False}
    same_or_new(directory/'metrics.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('ledger','structures')},indent=2));return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare-dev','freeze','run','audit']);p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--bundle',type=Path);a=p.parse_args()
    if a.action=='prepare-dev':prepare_dev(a.directory)
    elif a.action=='freeze':freeze(a.directory,a.bundle or a.directory/'bundle.json')
    elif a.action=='audit':audit(a.directory)
    else:
        try:run(a.directory)
        except Exception as error:
            path=a.directory/'failure.json'
            if not path.exists():write_new(path,{'failed_at_utc':now(),'type':type(error).__name__,'error':str(error)})
            raise
