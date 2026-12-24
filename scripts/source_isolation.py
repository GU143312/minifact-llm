"""Entry point for the isolated-source / constrained-decoding controlled study."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from source_isolation import runner
from next_eval.common import write_new,now

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare-dev','preflight','freeze','run','audit']);p.add_argument('--directory',type=Path,required=True);p.add_argument('--bundle',type=Path);a=p.parse_args()
    try:
        if a.action=='prepare-dev':runner.prepare_dev(a.directory)
        elif a.action=='freeze':runner.freeze(a.directory,a.bundle or a.directory/'bundle.json')
        else:getattr(runner,a.action)(a.directory)
    except Exception as error:
        f=a.directory/(a.action+'_failure.json')
        if not f.exists():write_new(f,{'failed_at_utc':now(),'type':type(error).__name__,'error':str(error)})
        raise
