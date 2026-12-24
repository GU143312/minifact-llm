"""Finalize selection for E-drive raw runs without changing frozen execution code.

The v1 CLI inherited a repository-only path encoder. This postprocessing entry
preserves the frozen run, recomputes its audited metrics and records absolute
runtime artifact locations. Keep the small selection/freeze files in work/ when
using the frozen runner's test/semantic entry points.
"""
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,object_sha,now,require
from benchmark_eval.metrics import summarize


def select_external_run(run_path,freeze_path,output):
    run_path,freeze_path=Path(run_path).resolve(),Path(freeze_path).resolve()
    run,frozen=read(run_path),read(freeze_path)
    require(frozen['stage']=='dev','Selection must use development')
    metrics=summarize(run,frozen,freeze_path)
    result={'created_at_utc':now(),'run_file':run_path.as_posix(),'run_sha256':sha(run_path),
            'freeze_file':freeze_path.as_posix(),'freeze_sha256':sha(freeze_path),
            'metrics_sha256':object_sha(metrics),**metrics['selection'],
            'postprocessor':{'file':'scripts/select_pipeline_repair.py','sha256':sha(Path(__file__)),
                             'reason':'Support external raw artifacts while retaining v1 frozen execution bytes.'}}
    write_new(output,result)
    return result


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--run',type=Path,required=True)
    p.add_argument('--freeze',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args(argv)
    import json
    print(json.dumps(select_external_run(args.run,args.freeze,args.output),indent=2))


if __name__=='__main__': main()
