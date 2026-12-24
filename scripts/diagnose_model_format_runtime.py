"""Inspect neutral first-token arithmetic after the 7B FP16 warmup failure."""
import json
import math
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,now
import model_format_runtime as runtime


def main():
    directory=runtime.RUNTIME/'experiments/model_format_20261202'
    config=read(directory/'registration.json')['models']['7b']
    base,execution,torch=runtime.load(config,runtime.RUNTIME/'offload/model_format_neutral_diagnostic_20261202')
    summaries=[];handles=[]
    def stats(t):
        v=t.detach().float()
        finite=v[torch.isfinite(v)]
        return {'dtype':str(t.dtype),'shape':list(t.shape),'nan':int(torch.isnan(v).sum().item()),
          'positive_inf':int(torch.isposinf(v).sum().item()),'negative_inf':int(torch.isneginf(v).sum().item()),
          'finite_min':float(finite.min().item()) if finite.numel() else None,
          'finite_max':float(finite.max().item()) if finite.numel() else None}
    def hook(name):
        def capture(module,args,output):
            t=output[0] if isinstance(output,(tuple,list)) else output
            summaries.append({'module':name,'last_position':stats(t[0,-1])})
        return capture
    for n,layer in enumerate(base.model.model.layers):handles.append(layer.register_forward_hook(hook('layer_'+str(n))))
    handles.append(base.model.model.norm.register_forward_hook(hook('norm')))
    messages=[{'role':'system','content':'Reply with only OK.'},
              {'role':'user','content':json.dumps({'task':'Runtime warm-up.'},ensure_ascii=False)}]
    encoded=base.tokenizer.apply_chat_template(messages,add_generation_prompt=True,tokenize=True,return_dict=True,return_tensors='pt')
    encoded={k:v.to(base.model.get_input_embeddings().weight.device) for k,v in encoded.items()}
    with torch.inference_mode():
        output=base.model(**encoded,use_cache=True,logits_to_keep=1)
        logits=output.logits[0,-1].float();logdist=torch.log_softmax(logits,-1);p=logdist.exp()
        entropies={'naive':float((-(p*logdist).sum()).item()),
                   'zero_probability_masked':float((-(torch.where(p>0,p*logdist,torch.zeros_like(p))).sum()).item())}
        entropies={k:v if math.isfinite(v) else str(v) for k,v in entropies.items()}
        result={'checked_at_utc':now(),'scope':'Neutral first-token diagnostic, no formal sample inference',
            'execution':execution,'messages':messages,'prompt_token_ids':encoded['input_ids'][0].tolist(),
            'layer_outputs':summaries,'logits':stats(logits),'logprob':stats(logdist),'entropy':entropies,
            'argmax_id':int(logits.argmax().item()),'argmax_text':base.tokenizer.decode([int(logits.argmax().item())]),
            'cuda_bfloat16_supported':torch.cuda.is_bf16_supported()}
    for handle in handles:handle.remove()
    write_new(directory/'seven_b_neutral_numeric_diagnostic.json',result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('execution','messages','prompt_token_ids','layer_outputs')},indent=2),flush=True)
    print('Nonfinite layers:',[s['module'] for s in summaries if s['last_position']['nan'] or s['last_position']['positive_inf'] or s['last_position']['negative_inf']],flush=True)


if __name__=='__main__':main()
