"""Neutral BF16 feasibility check; no evaluation corpus or label outcomes used."""
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,now
from model_format_runtime import RUNTIME
from model_format_bf16_runtime import load


def main():
    parent=RUNTIME/'experiments/model_format_20261202'
    config={**read(parent/'registration.json')['models']['7b'],'dtype':'bfloat16'}
    base,execution,torch=load(config,RUNTIME/'offload/model_format_bf16_preflight_20261202')
    generation=base._generate('Reply with only OK.',{'task':'Runtime warm-up.'},trace_logits=True,max_new_tokens=16)
    result={'checked_at_utc':now(),'scope':'Neutral runtime preflight, no formal evaluation case',
            'execution':execution,'generation':generation}
    write_new(parent/'seven_b_bf16_neutral_preflight.json',result)
    print(json.dumps({'raw_response':generation['raw_response'],'ended_with_eos':generation['ended_with_eos'],
        'generated_tokens':generation['generated_token_ids'],'logprobs':[t['raw_logprob'] for t in generation['token_trace']],
        'all_parameter_dtypes':execution['all_parameter_dtypes']},indent=2),flush=True)


if __name__=='__main__':main()
