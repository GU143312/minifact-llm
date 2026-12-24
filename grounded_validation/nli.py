"""Direct, source-preserving NLI adapter; never silently truncate evidence."""
import json
import math
import os
import time
from pathlib import Path
from next_eval.common import read,require

RUNTIME=Path('E:/MiniFact-LLM-runtime')
DOWNLOAD=RUNTIME/'experiments/grounded_nli_models_20261202'
EXPECTED_LABELS={'base':('contradiction','entailment','neutral'),
                 'large':('entailment','neutral','contradiction')}
RELATIONS={'entailment':'supports','contradiction':'contradicts','neutral':'unresolved'}


def manifest(name):return read(DOWNLOAD/(name+'_manifest.json'))


def snapshot(name):
    m=manifest(name)
    return RUNTIME/'hf-cache'/('models--'+m['repo_id'].replace('/','--'))/'snapshots'/m['revision']


def sentence_pair(row):
    # No source URL, dataset ID, reference label, rationale or oracle metadata.
    premise='\n\n'.join('Question: '+e['question']+'\nAnswer: '+e['answer'] for e in row['evidence'])
    context={k:row['context'].get(k) for k in ('claim_date','speaker','location_ISO_code') if row['context'].get(k) is not None}
    hypothesis=row['text']
    if context:hypothesis='Claim context: '+json.dumps(context,ensure_ascii=False)+'\nStatement: '+hypothesis
    return premise,hypothesis


def decode_scores(logits,labels):
    require(len(logits)==len(labels)==3 and set(labels)==set(RELATIONS),'Invalid classification head')
    require(all(math.isfinite(x) for x in logits),'Nonfinite class logits')
    peak=max(logits);exp=[math.exp(x-peak) for x in logits];total=sum(exp)
    probabilities=[x/total for x in exp]
    winners=[i for i,x in enumerate(logits) if x==peak]
    index=winners[0] if len(winners)==1 else None
    return {'logits':logits,'label_names':list(labels),'uncalibrated_class_probabilities':probabilities,
        'predicted_index':index,'relation':RELATIONS[labels[index]] if index is not None else None,
        'status':'classified' if index is not None else 'deferred_exact_score_tie',
        'score_definition':'Softmax over a supervised three-class head; not calibrated truth probabilities.'}


class NliBackend:
    def __init__(self,name):
        from scripts.prepare_nli_models import verify
        self.name=name;self.manifest=manifest(name);self.file_checks=verify(snapshot(name),self.manifest)
        os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG',':4096:8')
        import torch
        import minifact
        from transformers import AutoTokenizer,AutoModelForSequenceClassification
        require(torch.cuda.is_available(),'CUDA is required for this registered runtime')
        torch.manual_seed(42);torch.cuda.manual_seed_all(42);torch.use_deterministic_algorithms(True)
        torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
        self.torch=torch
        self.tokenizer=AutoTokenizer.from_pretrained(str(snapshot(name)),local_files_only=True,use_fast=True,trust_remote_code=False)
        self.model=AutoModelForSequenceClassification.from_pretrained(str(snapshot(name)),local_files_only=True,
            dtype=torch.float32,attn_implementation='eager',trust_remote_code=False).to('cuda:0').eval()
        self.labels=tuple(self.model.config.id2label[i].lower() for i in range(3))
        require(self.labels==EXPECTED_LABELS[name],'Official label mapping differs')
        require(self.model.config._commit_hash==self.manifest['revision'],'Revision differs')
        require({str(p.dtype) for p in self.model.parameters()}=={'torch.float32'},'Unexpected parameter precision')
        self.max_tokens=min(512,self.model.config.max_position_embeddings)
        self.execution={'runtime':minifact.runtime_info(torch),'model_id':self.manifest['repo_id'],
            'actual_revision':self.model.config._commit_hash,'actual_dtype':'torch.float32','all_parameter_dtypes':['torch.float32'],
            'device':'cuda:0','attention_implementation':self.model.config._attn_implementation,
            'parameter_count':sum(p.numel() for p in self.model.parameters()),'id2label':{str(i):v for i,v in enumerate(self.labels)},
            'max_input_tokens':self.max_tokens,'truncation':False,'batch_size':1,'seed':42,'quantization':False}

    def predict(self,premise,hypothesis):
        encoded=self.tokenizer(premise,hypothesis,return_tensors='pt',truncation=False,padding=False)
        ids=encoded['input_ids'][0].tolist()
        common={'premise':premise,'hypothesis':hypothesis,'encoded_input':{k:v[0].tolist() for k,v in encoded.items()},
            'input_token_count':len(ids),'max_input_tokens':self.max_tokens,'truncation':False}
        if len(ids)>self.max_tokens:
            return {**common,'status':'deferred_input_too_long','relation':None,'elapsed_seconds':0.0,
                    'logits':None,'model_forward_executed':False}
        torch=self.torch;torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
        with torch.inference_mode():output=self.model(**{k:v.to('cuda:0') for k,v in encoded.items()})
        torch.cuda.synchronize();elapsed=time.perf_counter()-start
        result=decode_scores(output.logits[0].float().cpu().tolist(),self.labels)
        return {**common,**result,'elapsed_seconds':elapsed,'peak_cuda_allocated_bytes':torch.cuda.max_memory_allocated(),
                'model_forward_executed':True}


def audit_prediction(p,tokenizer,premise,hypothesis,labels,max_tokens=512):
    require((p['premise'],p['hypothesis'])==(premise,hypothesis),'NLI text differs')
    encoded=tokenizer(premise,hypothesis,truncation=False,padding=False)
    require(p['encoded_input']==dict(encoded),'NLI encoding differs')
    require(p['input_token_count']==len(encoded['input_ids']) and p['max_input_tokens']==max_tokens and p['truncation'] is False,'NLI length contract differs')
    if p['input_token_count']>max_tokens:
        require(p['status']=='deferred_input_too_long' and p['relation'] is None and p['model_forward_executed'] is False,'Long input was not deferred')
    else:
        expected=decode_scores(p['logits'],labels)
        require(all(p[k]==v for k,v in expected.items()) and p['model_forward_executed'] is True,'NLI result differs')
