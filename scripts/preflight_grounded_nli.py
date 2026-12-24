"""Check pinned NLI runtime on a neutral identity pair, outside evaluation."""
import gc
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import write_new,now
from grounded_validation.nli import NliBackend,RUNTIME


if __name__=='__main__':
    for name in ('base','large'):
        target=RUNTIME/'experiments/grounded_nli_models_20261202'/(name+'_preflight.json')
        if target.exists():
            print(name,'preflight already saved',flush=True);continue
        backend=NliBackend(name)
        result=backend.predict('A lamp is on.','A lamp is on.')
        write_new(target,{'checked_at_utc':now(),'scope':'Neutral identity runtime check; not formal evaluation',
                         'execution':backend.execution,'prediction':result,'official_files':backend.file_checks})
        print(name,result['status'],result['relation'],result['logits'],flush=True)
        torch=backend.torch;del backend;gc.collect();torch.cuda.empty_cache()
