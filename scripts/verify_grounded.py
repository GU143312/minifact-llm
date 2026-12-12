"""Opt-in bounded arithmetic verifier, otherwise the frozen Qwen3B/minimal head."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,require,now,sha
from grounded_validation import arithmetic,acceptance
import model_format_bf16_runtime as runtime
from model_format_runtime import RUNTIME


def normalize(value):
    require(isinstance(value,list) and len(value)>0,'Input must be a nonempty JSON list')
    result=[];seen=set()
    for i,row in enumerate(value):
        require(isinstance(row,dict) and isinstance(row.get('text'),str) and row['text'].strip(),'Each row needs text')
        require(isinstance(row.get('evidence'),list),'Each row needs an evidence list')
        evidence=[]
        for e in row['evidence']:
            require(isinstance(e,dict) and all(isinstance(e.get(k),str) for k in ('question','answer')),'Evidence needs question and answer strings')
            evidence.append({'question':e['question'],'answer':e['answer']})
        context=row.get('context',{});require(isinstance(context,dict),'context must be an object')
        allowed={k:context.get(k) for k in ('claim_date','speaker','location_ISO_code')}
        require(all(v is None or isinstance(v,str) for v in allowed.values()),'Context values must be text or null')
        identity=row.get('id',f'input-{i+1}')
        require(isinstance(identity,str) and identity not in seen,'IDs must be unique strings');seen.add(identity)
        result.append({'id':identity,'text':row['text'],'context':allowed,'evidence':evidence})
    return result


def run(input_path,output,rules_only=False):
    require(not output.exists(),'Output already exists; choose a new path')
    rows=normalize(read(input_path));config=read(ROOT/'configs/grounded_v1.json');backend=None;execution=None;results=[]
    for row in rows:
        parsed=arithmetic.verify(row);require(arithmetic.audit_spans(row,parsed),'Citation audit failed')
        record={'id':row['id'],'parser':parsed,'relation':parsed['relation'],'status':parsed['status'],'model_call':None}
        if parsed['status']=='out_of_scope':
            if rules_only:record['status']='needs_review_out_of_scope'
            else:
                if backend is None:backend,execution,torch=runtime.load(config,RUNTIME/'offload/grounded_cli_v1')
                call=acceptance.generate(backend,torch,row,'minimal-0')
                eos=backend.model.generation_config.eos_token_id;eos=eos if isinstance(eos,list) else [eos]
                acceptance.audit(call['generation'],backend.tokenizer,row,'minimal-0',config,eos)
                record.update(relation=call['relation'],status='unverified_model_judgment' if call['relation'] is not None else 'needs_review_invalid_output',model_call=call)
        results.append(record)
    write_new(output,{'version':'bounded-arithmetic-v1','created_at_utc':now(),'input_sha256':sha(input_path),
        'config_sha256':sha(ROOT/'configs/grounded_v1.json'),'model':config,'execution':execution,'rules_only':rules_only,
        'scope':'Opt-in experimental supplied-evidence relation, not authenticated real-world truth; no production acceptance claim',
        'results':results})
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    p.add_argument('--rules-only',action='store_true',help='Skip model; unsupported input becomes explicit review, never insufficient evidence')
    a=p.parse_args();results=run(a.input,a.output,a.rules_only)
    print(f'Saved {len(results)} results to {a.output}')
