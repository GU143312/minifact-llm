"""Replay both tokenizers and compare all model/format inputs without loading weights."""
import argparse
import ast
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,require,now
from scripts.relation_semantic import same_or_new
from scripts.model_format import sources,FILES
import model_format_study as method
import model_format_runtime as runtime


def verify(directory,destination):
    from transformers import AutoTokenizer
    reg=read(directory/'registration.json')
    require(sources()==reg['sources'],'Frozen source differs')
    amendment_files=[]
    if 'amendment' in reg:
        from scripts.model_format_bf16 import validate,FILES as amendment_files
        validate(directory)
        parent=Path(reg['amendment']['parent_directory']);prior=read(parent/'3b/run.json')
        require(prior['registration_sha256']==sha(parent/'registration.json') and
                prior['session_sha256']==sha(parent/'3b/session.json'),'Prior FP16 run binding differs')
        require(read(parent/'3b/session.json')['execution']['actual_dtype']=='torch.float16','Prior precision differs')
    inputs={r['id']:r for r in reg['inputs']}
    common={};calls=0;tokens=0;prompt_ids_equal=True
    for model in ('3b','7b'):
        config=reg['models'][model];session=read(directory/model/'session.json')
        require(session['registration_sha256']==sha(directory/'registration.json'),'Session registration differs')
        require(session['execution']['actual_revision']==config['model_revision'],'Checkpoint differs')
        require(session['execution']['actual_dtype']=='torch.'+config['dtype'],'Precision differs')
        if amendment_files:require(session['execution']['all_parameter_dtypes']==['torch.bfloat16'],'Mixed precision')
        tokenizer=AutoTokenizer.from_pretrained(str(runtime.snapshot(config)),use_fast=True,local_files_only=True)
        for row in read(directory/model/'run.json')['results']:
            for key,v in row['calls'].items():
                form,rotation=key.split('-');g=v['generation']
                method.audit_generation(g,tokenizer,inputs[row['id']],form,int(rotation),config,session['eos_ids'])
                require(v['relation']==method.parse(g,form,int(rotation)),'Parsing differs')
                identity=(row['id'],key)
                if model=='3b':common[identity]=(g['messages'],g['prompt_input_ids'])
                else:
                    require(common[identity][0]==g['messages'],'Different models received different text')
                    prompt_ids_equal &= common[identity][1]==g['prompt_input_ids']
                calls+=1;tokens+=len(g['generated_token_ids'])
    require(calls==468 and len(common)==234,'Evaluation census differs')
    require(prompt_ids_equal,'Tokenized model inputs differ')
    sessions={name:read(directory/name/'session.json') for name in ('3b','7b')}
    require(sessions['3b']['execution']['runtime']==sessions['7b']['execution']['runtime'],'Runtime versions differ')
    shared={name:{k:v for k,v in reg['models'][name].items() if k not in ('model_id','model_revision')} for name in ('3b','7b')}
    require(shared['3b']==shared['7b'],'Non-checkpoint model settings differ')
    bridge=read(directory/'3b/bridge.json')
    require(len(bridge)==6,'Bridge census differs')
    seven=read(directory/'7b/official_file_checks.json')
    require(set(seven)=={f['name'] for f in reg['seven_b_official_manifest']['files']},'Official-file census differs')
    for f in reg['seven_b_official_manifest']['files']:
        require(seven[f['name']]['digest']==(f['sha256'] or f['git_blob_id']),'Recorded official hash differs')
    prior_count=0
    for name in ('semantic_recheck_20261201','semantic_followup_20261201','semantic_robustness_20261201'):
        folder=ROOT/'reports'/name;manifest=read(folder/'artifact_manifest.json')
        for path,digest in manifest['files_sha256'].items():
            require(sha(folder/path)==digest,'Previous report changed: '+path);prior_count+=1
    files=FILES+amendment_files+['scripts/report_model_format.py','scripts/verify_model_format_delivery.py']
    for path in files:
        text=(ROOT/path).read_text(encoding='utf-8')
        if path.endswith('.py'):ast.parse(text,filename=path)
        require(not any(line.rstrip()!=line for line in text.splitlines()),'Trailing whitespace: '+path)
    dest=destination/'delivery_checks.json'
    checked_at=read(dest)['checked_at_utc'] if dest.exists() else now()
    result={'checked_at_utc':checked_at,'generation_calls_replayed':calls,'generated_tokens_checked':tokens,
        'identical_prompt_text_pairs_across_models':len(common),'prompt_token_ids_equal_across_models':prompt_ids_equal,
        'bridge_same_token_sequences':sum(r['same_tokens'] for r in bridge),
        'bridge_max_logprob_gap':max((r['max_token_logprob_gap'] for r in bridge if r['max_token_logprob_gap'] is not None),default=None),
        'official_download_files_checked_before_loading':len(seven),'previous_report_files_unchanged':prior_count,
        'source_files_checked':files,'frozen_source_count':len(sources()),
        'frozen_amendment_source_count':len(amendment_files),'primary_precision':reg['models']['3b']['dtype'],
        'runtime_versions_and_non_checkpoint_settings_equal':True}
    same_or_new(dest,result)
    print(result)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',type=Path,required=True)
    p.add_argument('--destination',type=Path,required=True)
    a=p.parse_args();verify(a.directory,a.destination)
