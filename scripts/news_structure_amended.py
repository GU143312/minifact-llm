"""Apply the predeclared 2048 extraction ceiling without altering old artifacts."""
import argparse
import copy
import sys
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from scripts import news_structure as old
from next_eval.common import read,sha,write_new,now,require
from scripts.relation_semantic import same_or_new

PARENT=old.weights.RUNTIME/'experiments/news_structure_dev_20261202'
FILES=['scripts/news_structure_amended.py','docs/NEWS_STRUCTURE_CAP_AMENDMENT.md']


def extra_sources():return {p:sha(ROOT/p) for p in FILES}


def freeze(directory,bundle_path=None):
    initial=old.validate(PARENT);require((PARENT/'failure.json').exists(),'Missing preserved cap failure')
    require(not (PARENT/'run.json').exists(),'Unexpected completed original run')
    reg=copy.deepcopy(initial)
    if bundle_path:
        bundle=read(bundle_path);reg.update(bundle_path=str(bundle_path),bundle_sha256=sha(bundle_path),stage=bundle['stage'],inputs=bundle['inputs'],references=bundle['references'])
    reg.update(version='natural-news-structure-v1-cap-amendment',created_at_utc=now(),
        parent_registration_sha256=sha(PARENT/'registration.json'),parent_failure_sha256=sha(PARENT/'failure.json'),
        amendment_sources=extra_sources(),runtime_generation_ceiling=old.prompt.CAP)
    path=directory/'registration.json'
    if path.exists():reg['created_at_utc']=read(path)['created_at_utc']
    same_or_new(path,reg);return reg


def validate(directory):
    r=old.validate(directory)
    require(r['amendment_sources']==extra_sources(),'Amended source changed')
    require(r['parent_registration_sha256']==sha(PARENT/'registration.json') and r['parent_failure_sha256']==sha(PARENT/'failure.json'),'Failure history changed')
    require(r['runtime_generation_ceiling']==2048,'Amended ceiling changed')
    return r


def run(directory):
    reg=validate(directory);require(not (directory/'run.json').exists(),'Completed run exists')
    config=reg['model'];require(old.snapshot_hashes(old.weights.CACHE,config)==reg['snapshot_sha256'],'Model changed')
    runtime_config={**config,'max_new_tokens':reg['runtime_generation_ceiling']}
    base,execution,torch=old.runtime.load(runtime_config,old.weights.RUNTIME/'offload/news_structure_amended_20261202'/reg['stage'])
    execution['runtime_generation_ceiling']=runtime_config['max_new_tokens']
    eos=base.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
    same_or_new(directory/'session.json',{'registration_sha256':sha(directory/'registration.json'),'execution':execution,'eos_ids':eos})
    neutral_path=directory/'neutral_caps.json'
    if not neutral_path.exists():
        pair={}
        for cap in (16,2048):
            g=base._generate('Reply with only OK.',{'task':'Runtime parameter check.'},trace_logits=True,max_new_tokens=cap)
            pair[str(cap)]=g;require(g['generation_params']['max_new_tokens']==cap and g['ended_with_eos'],'Neutral effective cap failed')
        write_new(neutral_path,pair)
    results=[]
    for i,row in enumerate(reg['inputs']):
        result={'id':row['id'],'calls':{}}
        for condition in (('direct','extract') if i%2==0 else ('extract','direct')):
            path=directory/'journal'/row['id']/(condition+'.json')
            if path.exists():call=read(path)
            else:
                torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                g=base._generate(old.prompt.PROMPT,old.prompt.request(row),trace_logits=True,max_new_tokens=old.prompt.CAP) if condition=='extract' else base._generate(old.baseline.prompt('minimal-0'),old.baseline.payload(row,'minimal-0'),trace_logits=True,max_new_tokens=16)
                torch.cuda.synchronize();call={'generation':g,'elapsed_seconds':time.perf_counter()-start,'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated()}
                same_or_new(path,call)
            if condition=='extract':old.prompt.audit(call['generation'],base.tokenizer,row,config,eos)
            else:old.baseline.audit(call['generation'],base.tokenizer,row,'minimal-0',config,eos)
            result['calls'][condition]=call
        same_or_new(directory/'journal'/row['id']/'result.json',result);results.append(result)
        print(f"{reg['stage']}: {i+1}/{len(reg['inputs'])}",flush=True)
    validate(directory);write_new(directory/'run.json',{'registration_sha256':sha(directory/'registration.json'),
        'session_sha256':sha(directory/'session.json'),'completed_at_utc':now(),'results':results})


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['freeze','run','audit']);p.add_argument('--directory',type=Path,required=True);p.add_argument('--bundle',type=Path)
    a=p.parse_args()
    if a.action=='freeze':freeze(a.directory,a.bundle)
    elif a.action=='audit':validate(a.directory);old.audit(a.directory)
    else:
        try:run(a.directory)
        except Exception as error:
            path=a.directory/'failure.json'
            if not path.exists():write_new(path,{'failed_at_utc':now(),'type':type(error).__name__,'error':str(error)})
            raise
