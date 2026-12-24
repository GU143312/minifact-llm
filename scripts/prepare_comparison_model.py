"""Download a public pinned comparison model to E:, preserving official file hashes."""
import json
import os
from pathlib import Path

RUNTIME=Path('E:/MiniFact-LLM-runtime')


def main():
    import winreg
    # Use the user's already enabled Windows proxy, without persisting or logging it.
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Microsoft\Windows\CurrentVersion\Internet Settings') as key:
        enabled=winreg.QueryValueEx(key,'ProxyEnable')[0]
        server=winreg.QueryValueEx(key,'ProxyServer')[0]
    if enabled and server and '=' not in server:
        proxy=server if '://' in server else 'http://'+server
        os.environ['HTTP_PROXY']=proxy;os.environ['HTTPS_PROXY']=proxy
    os.environ['HF_HOME']=str(RUNTIME/'hf-home')
    os.environ['HF_HUB_CACHE']=str(RUNTIME/'hf-cache')
    os.environ['HF_XET_CACHE']=str(RUNTIME/'hf-xet')
    os.environ['HF_HUB_DISABLE_XET']='1'
    os.environ['HF_HUB_ETAG_TIMEOUT']='30'
    os.environ['HF_HUB_DOWNLOAD_TIMEOUT']='120'
    from huggingface_hub import HfApi,snapshot_download
    model='Qwen/Qwen2.5-7B-Instruct'
    revision='a09a35458c702b33eeacc393d103063234e8bc28'
    info=HfApi(token=False).model_info(model,revision=revision,files_metadata=True,timeout=30)
    assert info.sha==revision
    files=[]
    for f in info.siblings:
        if f.rfilename.endswith(('.json','.safetensors','.txt','.model','.tiktoken')) or f.rfilename in ('LICENSE','README.md'):
            files.append({'name':f.rfilename,'size':f.size,'git_blob_id':f.blob_id,
                          'sha256':f.lfs.sha256 if f.lfs else None})
    output=RUNTIME/'experiments/model_format_20261202_download.json'
    manifest={'repo_id':model,'revision':revision,'source':'https://huggingface.co/Qwen/Qwen2.5-7B-Instruct','files':files}
    if output.exists():assert json.loads(output.read_bytes())==manifest
    else:output.write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print('Pinned revision:',revision,'; bytes:',sum(f['size'] for f in files),flush=True)
    path=snapshot_download(model,revision=revision,cache_dir=RUNTIME/'hf-cache',allow_patterns=[f['name'] for f in files],
                           token=False,max_workers=2)
    print('Snapshot downloaded:',path,flush=True)


if __name__=='__main__':main()
