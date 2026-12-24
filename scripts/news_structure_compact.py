"""Second and final development interface, then immutable news validation."""
import argparse
import copy
import json
import sys
import time
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts import news_structure as old,news_structure_amended as amended
from news_structure import compact as prompt,engine
from next_eval.common import read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new

PARENT=old.weights.RUNTIME/'experiments/news_structure_dev_capfix_20261202'
FILES=['news_structure/compact.py','scripts/news_structure_compact.py','tests/test_news_structure_compact.py','docs/NEWS_STRUCTURE_COMPACT_PROTOCOL.md',
       'news_structure/alignment.py','news_structure/semantic_units.py','tests/test_news_structure_alignment.py','docs/NEWS_STRUCTURE_ALIGNMENT.md']


def extras():return {p:sha(ROOT/p) for p in FILES}


def freeze(directory,bundle_path=None):
    r=copy.deepcopy(amended.validate(PARENT));require((PARENT/'metrics.json').exists(),'Finish/audit first development interface')
    if bundle_path:
        b=read(bundle_path);require(b['stage']=='validation','Expected validation bundle')
        require([x['id'] for x in b['inputs']]==[x['id'] for x in b['references']],'Validation census')
        r.update(bundle_path=str(bundle_path),bundle_sha256=sha(bundle_path),stage=b['stage'],inputs=b['inputs'],references=b['references'])
    r.update(version='natural-news-structure-v2-compact',created_at_utc=now(),prompt=prompt.PROMPT,
        compact_sources=extras(),development_v1_registration_sha256=sha(PARENT/'registration.json'),
        development_v1_metrics_sha256=sha(PARENT/'metrics.json'))
    path=directory/'registration.json'
    if path.exists():r['created_at_utc']=read(path)['created_at_utc']
    same_or_new(path,r);return r


def validate(directory):
    r=read(directory/'registration.json');amended.validate(PARENT)
    require(r['sources']==old.sources() and r['amendment_sources']==amended.extra_sources() and r['compact_sources']==extras(),'Compact source changed')
    require(r['development_v1_registration_sha256']==sha(PARENT/'registration.json') and r['development_v1_metrics_sha256']==sha(PARENT/'metrics.json'),'Development history changed')
    require(r['bundle_sha256']==sha(Path(r['bundle_path'])) and r['prompt']==prompt.PROMPT,'Compact bundle/prompt changed')
    require(r['model']==read(ROOT/'configs/grounded_v1.json') and r['runtime_generation_ceiling']==2048,'Runtime changed')
    b=read(r['bundle_path']);require(r['inputs']==b['inputs'] and r['references']==b['references'],'Bundle projection differs')
    return r


def run(directory):
    reg=validate(directory);require(not (directory/'run.json').exists(),'Completed run exists')
    config=reg['model'];require(old.snapshot_hashes(old.weights.CACHE,config)==reg['snapshot_sha256'],'Checkpoint changed')
    base,execution,torch=old.runtime.load({**config,'max_new_tokens':2048},old.weights.RUNTIME/'offload/news_structure_compact_20261202'/reg['stage'])
    execution['runtime_generation_ceiling']=2048;eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    same_or_new(directory/'session.json',{'registration_sha256':sha(directory/'registration.json'),'execution':execution,'eos_ids':eos})
    if not (directory/'neutral_caps.json').exists():
        pair={}
        for cap in (16,2048):
            g=base._generate('Reply with only OK.',{'task':'Runtime parameter check.'},trace_logits=True,max_new_tokens=cap)
            pair[str(cap)]=g;require(g['generation_params']['max_new_tokens']==cap and g['ended_with_eos'],'Neutral cap mismatch')
        write_new(directory/'neutral_caps.json',pair)
    results=[]
    for i,row in enumerate(reg['inputs']):
        result={'id':row['id'],'calls':{}}
        for c in (('direct','extract') if i%2==0 else ('extract','direct')):
            path=directory/'journal'/row['id']/(c+'.json')
            if path.exists():call=read(path)
            else:
                torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                g=base._generate(prompt.PROMPT,prompt.request(row),trace_logits=True,max_new_tokens=2048) if c=='extract' else base._generate(old.baseline.prompt('minimal-0'),old.baseline.payload(row,'minimal-0'),trace_logits=True,max_new_tokens=16)
                torch.cuda.synchronize();call={'generation':g,'elapsed_seconds':time.perf_counter()-start,'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated()}
                same_or_new(path,call)
            if c=='extract':prompt.audit(call['generation'],base.tokenizer,row,config,eos)
            else:old.baseline.audit(call['generation'],base.tokenizer,row,'minimal-0',config,eos)
            result['calls'][c]=call
        same_or_new(directory/'journal'/row['id']/'result.json',result);results.append(result)
        print(f"{reg['stage']} compact: {i+1}/{len(reg['inputs'])}",flush=True)
    validate(directory);write_new(directory/'run.json',{'registration_sha256':sha(directory/'registration.json'),
        'session_sha256':sha(directory/'session.json'),'completed_at_utc':now(),'results':results})


def audit(directory):
    from transformers import AutoTokenizer
    reg=validate(directory);run=read(directory/'run.json');session=read(directory/'session.json')
    require(run['registration_sha256']==sha(directory/'registration.json') and run['session_sha256']==sha(directory/'session.json'),'Compact run bindings')
    require(session['execution']['actual_dtype']=='torch.bfloat16' and session['execution']['actual_revision']==reg['model']['model_revision'] and session['execution']['runtime_generation_ceiling']==2048,'Compact execution differs')
    tok=AutoTokenizer.from_pretrained(str(old.weights.snapshot(reg['model'])),use_fast=True,local_files_only=True)
    require([r['id'] for r in run['results']]==[r['id'] for r in reg['inputs']],'Compact run census')
    ledger=[];structures={};calls=0
    for row,ref,saved in zip(reg['inputs'],reg['references'],run['results']):
        require(saved==read(directory/'journal'/row['id']/'result.json') and set(saved['calls'])=={'direct','extract'},'Compact journal differs')
        for c,call in saved['calls'].items():
            require(call==read(directory/'journal'/row['id']/(c+'.json')),'Compact call journal differs')
            if c=='extract':prompt.audit(call['generation'],tok,row,reg['model'],session['eos_ids'])
            else:old.baseline.audit(call['generation'],tok,row,'minimal-0',reg['model'],session['eos_ids'])
            calls+=1
        oracle=engine.evaluate(ref['structure'],row);auto=prompt.parse(saved['calls']['extract']['generation'],row)
        direct=old.baseline.parse(saved['calls']['direct']['generation']);structures[row['id']]={'oracle':oracle,'automatic':auto}
        ledger.append({'id':row['id'],'event_group':ref['event_group'],'reference_relation':ref['reference_relation'],
            'predictions':{'direct':direct or 'needs_review','oracle':old.relation_label(oracle),'automatic':old.relation_label(auto),
                'hybrid':old.relation_label(auto) if auto['relation'] is not None else direct or 'needs_review'},
            'automatic_status':auto['status'],'oracle_status':oracle['status'],'extraction_tokens':len(saved['calls']['extract']['generation']['generated_token_ids']),
            'extraction_ended_with_eos':saved['calls']['extract']['generation']['ended_with_eos']})
    cells={}
    for name in ('direct','oracle','automatic','hybrid'):
        classes={label:{'agree':sum(x['predictions'][name]==label for x in ledger if x['reference_relation']==label),
                        'total':sum(x['reference_relation']==label for x in ledger)} for label in ('supports','contradicts','unresolved','needs_review')}
        cells[name]={'draft_agreement':sum(x['predictions'][name]==x['reference_relation'] for x in ledger),'total':len(ledger),
            'by_reference_class':classes,'prediction_counts':dict(Counter(x['predictions'][name] for x in ledger))}
    result={'registration_sha256':sha(directory/'registration.json'),'run_sha256':sha(directory/'run.json'),
        'actual_generation_records_replayed':calls,'scope':'Exploratory agreement with Agent drafts, not formal news accuracy',
        'formal_accuracy':None,'human_confirmed_structures':0,'cells':cells,'ledger':ledger,'structures':structures,
        'status_counts':dict(Counter(x['automatic_status'] for x in ledger)),
        'generation_seconds':{c:sum(x['calls'][c]['elapsed_seconds'] for x in run['results']) for c in ('direct','extract')},
        'semantic_extraction_metrics':'Separate Agent semantic alignment required; schema matching is not semantic recall',
        'production_promotion':False}
    same_or_new(directory/'metrics.json',result);print(json.dumps({k:v for k,v in result.items() if k not in ('structures','ledger')},indent=2));return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['freeze','run','audit']);p.add_argument('--directory',type=Path,required=True);p.add_argument('--bundle',type=Path);a=p.parse_args()
    if a.action=='freeze':freeze(a.directory,a.bundle)
    elif a.action=='audit':audit(a.directory)
    else:
        try:run(a.directory)
        except Exception as error:
            path=a.directory/'failure.json'
            if not path.exists():write_new(path,{'failed_at_utc':now(),'type':type(error).__name__,'error':str(error)})
            raise
