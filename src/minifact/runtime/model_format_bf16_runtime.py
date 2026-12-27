"""Symmetric BF16 runtime amendment after a neutral 7B FP16 numerical failure."""
import os
import random
import tempfile
from next_eval.common import require
from model_format_runtime import RUNTIME,snapshot


def load(config,offload):
    require(config['dtype']=='bfloat16' and config['attention_implementation']=='eager','BF16/eager required')
    import minifact
    from accuracy_backend import AccuracyBackend
    temp_root=RUNTIME/'tmp/model_format_bf16_20261202';temp_root.mkdir(parents=True,exist_ok=True)
    os.environ['TMP']=str(temp_root);os.environ['TEMP']=str(temp_root);tempfile.tempdir=str(temp_root)
    os.environ.setdefault('CUBLAS_WORKSPACE_CONFIG',':4096:8')
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(),'Native BF16 GPU support required')
    random.seed(config['seed']);torch.manual_seed(config['seed']);torch.cuda.manual_seed_all(config['seed'])
    torch.backends.cuda.matmul.allow_tf32=False;torch.backends.cudnn.allow_tf32=False
    torch.use_deterministic_algorithms(True)
    memory={0:'5GiB','cpu':'4GiB' if config['model_id'].endswith('3B-Instruct') else '8GiB'}
    offload.mkdir(parents=True,exist_ok=True)
    tokenizer=AutoTokenizer.from_pretrained(str(snapshot(config)),use_fast=True,local_files_only=True)
    model=AutoModelForCausalLM.from_pretrained(str(snapshot(config)),dtype=torch.bfloat16,device_map='auto',
        attn_implementation='eager',max_memory=memory,offload_folder=str(offload),offload_state_dict=True,
        low_cpu_mem_usage=True,local_files_only=True).eval()
    require(str(model.dtype)=='torch.bfloat16' and model.config._commit_hash==config['model_revision'] and
            model.config._attn_implementation=='eager','BF16 execution differs')
    require({str(p.dtype) for p in model.parameters()}=={'torch.bfloat16'},'Mixed parameter precision')
    require(model.get_input_embeddings().weight.device.type!='meta','Input embeddings not materialized')
    execution={'runtime':minifact.runtime_info(torch),'actual_dtype':str(model.dtype),
       'actual_revision':model.config._commit_hash,'attention_implementation':model.config._attn_implementation,
       'device_map':{str(k):str(v) for k,v in model.hf_device_map.items()},
       'model_generation_config':model.generation_config.to_dict(),'max_memory':{str(k):v for k,v in memory.items()},
       'offload_directory':str(offload),'parameter_count':sum(p.numel() for p in model.parameters()),
       'all_parameter_dtypes':['torch.bfloat16'],'cuda_bfloat16_supported':True}
    return AccuracyBackend(model,tokenizer,config),execution,torch
