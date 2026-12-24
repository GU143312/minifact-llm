"""Download two public NLI candidate checkpoints with pinned official hashes to E:."""
import hashlib
import json
import os
from pathlib import Path

RUNTIME=Path('E:/MiniFact-LLM-runtime')
MODELS={'base':'cross-encoder/nli-deberta-v3-base',
        'large':'MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli'}


def configure_network():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Internet Settings') as key:
        enabled=winreg.QueryValueEx(key,'ProxyEnable')[0];server=winreg.QueryValueEx(key,'ProxyServer')[0]
    if enabled and server and '=' not in server:
        proxy=server if '://' in server else 'http://'+server
        os.environ['HTTP_PROXY']=proxy;os.environ['HTTPS_PROXY']=proxy
    for key,value in {'HF_HOME':'hf-home','HF_HUB_CACHE':'hf-cache','HF_XET_CACHE':'hf-xet'}.items():os.environ[key]=str(RUNTIME/value)
    os.environ['HF_HUB_DISABLE_XET']='1';os.environ['HF_HUB_ETAG_TIMEOUT']='30';os.environ['HF_HUB_DOWNLOAD_TIMEOUT']='120'


def verify(folder,manifest):
    checks={}
    for item in manifest['files']:
        path=folder/item['name'];assert path.stat().st_size==item['size']
        digest=hashlib.sha256() if item['sha256'] else hashlib.sha1()
        if not item['sha256']:digest.update(b'blob '+str(item['size']).encode()+b'\0')
        with path.open('rb') as source:
            for part in iter(lambda:source.read(16*1024*1024),b''):digest.update(part)
        actual=digest.hexdigest();assert actual==(item['sha256'] or item['git_blob_id'])
        checks[item['name']]={'bytes':item['size'],'digest':actual}
    return checks


def main():
    configure_network()
    from huggingface_hub import HfApi,snapshot_download
    out=RUNTIME/'experiments/grounded_nli_models_20261202';out.mkdir(parents=True,exist_ok=True)
    for name,model in MODELS.items():
        target=out/(name+'_manifest.json')
        if target.exists():manifest=json.loads(target.read_bytes())
        else:
            info=HfApi(token=False).model_info(model,files_metadata=True,timeout=30)
            files=[{'name':f.rfilename,'size':f.size,'git_blob_id':f.blob_id,'sha256':f.lfs.sha256 if f.lfs else None}
                   for f in info.siblings if '/' not in f.rfilename and
                   (f.rfilename.endswith(('.json','.safetensors','.model','.txt')) or f.rfilename in ('README.md','LICENSE'))]
            manifest={'repo_id':model,'revision':info.sha,'source':'https://huggingface.co/'+model,'files':files}
            target.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
        print(name,'pinned revision',manifest['revision'],'bytes',sum(f['size'] for f in manifest['files']),flush=True)
        folder=Path(snapshot_download(model,revision=manifest['revision'],cache_dir=RUNTIME/'hf-cache',
            allow_patterns=[f['name'] for f in manifest['files']],token=False,max_workers=2))
        checks=verify(folder,manifest);check_path=out/(name+'_checks.json')
        if check_path.exists():assert json.loads(check_path.read_bytes())==checks
        else:check_path.write_text(json.dumps(checks,indent=2)+'\n',encoding='utf-8')
        print(name,'verified',len(checks),'files',flush=True)


if __name__=='__main__':main()
