"""Read-only inspection of loaded rotary buffers after numeric-copy failures."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import sha,write_new,require,now
from scripts.minimal_claims_run import D,validate,runtime,weights,snapshot_hashes

def main(name):
    r=validate();cfg=r['models'][name]
    require(snapshot_hashes(weights.CACHE,cfg)==r['snapshot_hashes'][name],'Checkpoint changed')
    base,execution,torch=runtime.load({**cfg,'max_new_tokens':128},weights.RUNTIME/'offload/minimal_claims_20261203_probe'/name)
    rope=base.model.model.rotary_emb;expected,scale=rope.rope_init_fn(base.model.config,torch.device('cpu'))
    rows={}
    for key in ('inv_freq','original_inv_freq'):
        value=getattr(rope,key);row={'device':str(value.device),'dtype':str(value.dtype),'shape':list(value.shape),'meta':value.is_meta}
        if not value.is_meta:
            actual=value.detach().float().cpu();finite=bool(torch.isfinite(actual).all())
            row.update(finite=finite,equal_to_config=bool(torch.equal(actual,expected)),
                max_absolute_difference=float((actual-expected).abs().max()) if finite else None,
                first_eight=[float(x) if torch.isfinite(x) else str(x) for x in actual[:8]])
        rows[key]=row
    write_new(D/('runtime_probe_'+name+'.json'),{'created_at_utc':now(),'probe_source_sha256':sha(Path(__file__)),
        'registration_sha256':sha(D/'registration.json'),'model':name,'execution':execution,'buffers':rows,
        'expected_dtype':str(expected.dtype),'expected_first_eight':expected[:8].tolist(),
        'attention_scaling':rope.attention_scaling,'expected_attention_scaling':scale,
        'scope':'Read-only loaded rotary-buffer inspection; no model inference, weight changes or runtime repairs.'})
    print(name,rows)

if __name__=='__main__':main(sys.argv[1])
