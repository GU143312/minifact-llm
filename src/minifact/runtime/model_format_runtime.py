"""Pinned local model loading; larger model may spill weights to the E: disk."""
import hashlib
import os
import random
from pathlib import Path
from next_eval.common import read,require,sha

RUNTIME=Path('E:/MiniFact-LLM-runtime')
CACHE=RUNTIME/'hf-cache'
MODEL7={'model_id':'Qwen/Qwen2.5-7B-Instruct','model_revision':'a09a35458c702b33eeacc393d103063234e8bc28'}


def snapshot(config):
    return CACHE/('models--'+config['model_id'].replace('/','--'))/'snapshots'/config['model_revision']


def verify_seven(manifest):
    root=snapshot(MODEL7);results={}
    require(manifest['repo_id']==MODEL7['model_id'] and manifest['revision']==MODEL7['model_revision'],'Download identity differs')
    for f in manifest['files']:
        path=root/f['name']
        require(path.is_file() and path.stat().st_size==f['size'],'Missing/incomplete official artifact: '+f['name'])
        digest=hashlib.sha256() if f['sha256'] else hashlib.sha1()
        if not f['sha256']:digest.update(f'blob {f["size"]}\0'.encode())
        with path.open('rb') as handle:
            for block in iter(lambda:handle.read(16*1024*1024),b''):digest.update(block)
        expected=f['sha256'] or f['git_blob_id']
        require(digest.hexdigest()==expected,'Official artifact checksum differs: '+f['name'])
        results[f['name']]={'bytes':f['size'],'algorithm':'sha256' if f['sha256'] else 'git_blob_sha1','digest':expected}
    return results


def load(config,offload):
    # Keep the already audited 3B placement and loader unchanged.
    if config['model_id'].endswith('3B-Instruct'):
        from scripts.check_accuracy import load_backend
        from scripts.check_calibrated_accuracy import validate_execution
        from next_eval.runner import calibration
        base,execution,torch=load_backend(config,CACHE)
        validate_execution(base,execution,calibration())
        return base,execution,torch
    import minifact
    from accuracy_backend import AccuracyBackend
    require(config['model_id']==MODEL7['model_id'] and config['model_revision']==MODEL7['model_revision'],'Unknown comparison model')
    # Transformers may spill a temporary state dictionary while loading shards.
    # Keep those multi-GB temporary files on E: as requested.
    import tempfile
    temp_root=RUNTIME/'tmp/model_format_20261202'
    temp_root.mkdir(parents=True,exist_ok=True)
    os.environ['TMP']=str(temp_root);os.environ['TEMP']=str(temp_root)
    tempfile.tempdir=str(temp_root)
    os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG',':4096:8')
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    require(torch.cuda.is_available(),'CUDA unavailable')
    random.seed(config['seed']);torch.manual_seed(config['seed']);torch.cuda.manual_seed_all(config['seed'])
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    torch.use_deterministic_algorithms(True)
    offload.mkdir(parents=True,exist_ok=True)
    tokenizer=AutoTokenizer.from_pretrained(str(snapshot(config)),use_fast=True,local_files_only=True)
    model=AutoModelForCausalLM.from_pretrained(str(snapshot(config)),dtype=torch.float16,device_map='auto',
        attn_implementation='eager',max_memory={0:'5GiB','cpu':'8GiB'},offload_folder=str(offload),
        offload_state_dict=True,low_cpu_mem_usage=True,local_files_only=True).eval()
    require(str(model.dtype)=='torch.float16' and model.config._commit_hash==config['model_revision'] and
            model.config._attn_implementation=='eager','Model execution differs')
    require(model.get_input_embeddings().weight.device.type!='meta','Input embeddings not materialized')
    execution={'runtime':minifact.runtime_info(torch),'actual_dtype':str(model.dtype),
       'actual_revision':model.config._commit_hash,'attention_implementation':model.config._attn_implementation,
       'device_map':{str(k):str(v) for k,v in model.hf_device_map.items()},
       'model_generation_config':model.generation_config.to_dict(),'max_memory':{'cuda:0':'5GiB','cpu':'8GiB'},
       'offload_directory':str(offload),'parameter_count':sum(p.numel() for p in model.parameters())}
    return AccuracyBackend(model,tokenizer,config),execution,torch
