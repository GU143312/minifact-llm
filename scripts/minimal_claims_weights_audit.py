"""Compare the registered 7B snapshot with official revision file metadata."""
import hashlib
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from huggingface_hub import HfApi
from next_eval.common import write_new,require,sha,now
from scripts.minimal_claims_run import D,validate,weights,snapshot_hashes

def main():
    r=validate();cfg=r['models']['7b'];local=snapshot_hashes(weights.CACHE,cfg)
    require(local==r['snapshot_hashes']['7b'],'Snapshot changed')
    info=HfApi(token=False).model_info(cfg['model_id'],revision=cfg['model_revision'],files_metadata=True,timeout=30)
    require(info.sha==cfg['model_revision'],'Official revision differs')
    remote={x.rfilename:x for x in info.siblings};rows=[]
    for name,h in local.items():
        item=remote[name]
        if item.lfs:
            expected=item.lfs.sha256;actual=h;kind='LFS sha256'
        else:
            b=(weights.snapshot(cfg)/name).read_bytes()
            actual=hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest();expected=item.blob_id;kind='Git blob sha1'
        rows.append({'file':name,'kind':kind,'expected':expected,'actual':actual,'match':actual==expected})
    out={'created_at_utc':now(),'script_sha256':sha(Path(__file__)),'registration_sha256':sha(D/'registration.json'),
        'model_id':cfg['model_id'],'revision':info.sha,'official_url':'https://huggingface.co/'+cfg['model_id']+'/tree/'+info.sha,
        'files':rows,'all_match':all(x['match'] for x in rows)}
    write_new(D/'weights_audit_7b.json',out);print({'files':len(rows),'all_match':out['all_match']})
    require(out['all_match'],'Official snapshot mismatch')

if __name__=='__main__':main()
