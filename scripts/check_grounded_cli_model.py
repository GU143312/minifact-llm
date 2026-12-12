"""Actual CLI integration probe; independent of formal accuracy denominators."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,require
from scripts.verify_grounded import run


if __name__=='__main__':
    directory=Path('E:/MiniFact-LLM-runtime/experiments/grounded_cli_check_20261202')
    parent=Path('E:/MiniFact-LLM-runtime/experiments/grounded_acceptance_20261202')
    reg=read(parent/'registration.json');actual=read(parent/'fresh/run.json')
    # Two model fallback records and one numeric record, selected by fixed IDs.
    identities=['gv-fresh-primary-01-0','gv-fresh-primary-02-2','gv-fresh-primary-03-0']
    inputs=[next(x for x in reg['inputs'] if x['id']==identity) for identity in identities]
    write_new(directory/'inputs.json',inputs)
    result=run(directory/'inputs.json',directory/'outputs.json')
    pairs=[]
    for out in result:
        if out['model_call']:
            prior=next(x for x in actual['results'] if x['id']==out['id'])['calls']['minimal-0']['generation']
            new=out['model_call']['generation']
            require(new['messages']==prior['messages'] and new['prompt_input_ids']==prior['prompt_input_ids'],'CLI prompt changed')
            require(new['generated_token_ids']==prior['generated_token_ids'],'CLI output differs')
            gap=max(abs(a['raw_logprob']-b['raw_logprob']) for a,b in zip(new['token_trace'],prior['token_trace']))
            pairs.append({'id':out['id'],'identical_input_and_output_tokens':True,'max_token_logprob_gap':gap})
        else:require(out['status']=='calculated' and out['relation']=='supports','Numeric CLI mismatch')
    checks={'scope':'integration only; three previously exposed inputs, two extra model calls, not independent accuracy samples',
            'input_sha256':sha(directory/'inputs.json'),'output_sha256':sha(directory/'outputs.json'),
            'same_config':read(ROOT/'configs/grounded_v1.json')==reg['model'],'numeric_routed_without_model':1,'model_pairs':pairs}
    require(checks['same_config'],'CLI config differs')
    write_new(directory/'checks.json',checks);print(checks)
