"""Independent fixed-model repair study CLI; no bypass of frozen human gates."""
import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('check-data'); q.add_argument('--bundle',type=Path,required=True)
    q=sub.add_parser('freeze')
    q.add_argument('--stage',choices=('dev','test','semantic'),required=True)
    q.add_argument('--adjustment',type=int,choices=(1,2),required=True)
    q.add_argument('--prior-selection',type=Path)
    q.add_argument('--bundle',type=Path,required=True); q.add_argument('--selection',type=Path)
    q.add_argument('--output',type=Path,required=True)
    q=sub.add_parser('run'); q.add_argument('--freeze',type=Path,required=True)
    q.add_argument('--output',type=Path,required=True); q.add_argument('--resume',action='store_true')
    q.add_argument('--cache-dir',type=Path,default=Path('E:/MiniFact-LLM-runtime/hf-cache'))
    for cmd in ('audit','evaluate','select'):
        q=sub.add_parser(cmd); q.add_argument('--run',type=Path,required=True)
        q.add_argument('--freeze',type=Path,required=True); q.add_argument('--output',type=Path,required=True)
        if cmd != 'select': q.add_argument('--cache-dir',type=Path)
    args=p.parse_args(argv)
    if args.command=='check-data':
        from benchmark_eval.data import validate_bundle
        m=validate_bundle(args.bundle); result={'passed':True,'dev':m['dev_samples'],'test':m['test_samples']}
    elif args.command=='freeze':
        from pipeline_rounds.runner import freeze
        f=freeze(args.stage,args.bundle,args.output,args.selection,args.adjustment,args.prior_selection)
        result={'stage':f['stage'],'samples':len(f['ids']),'arms':f['arms']}
    elif args.command=='run':
        from pipeline_rounds.runner import execute
        r=execute(args.freeze,args.output,args.cache_dir,args.resume)
        result={'completed':r['completed'],'samples':len(r['results'])}
    elif args.command=='select':
        from pipeline_rounds.metrics import select
        result=select(args.run,args.freeze,args.output)
    else:
        frozen,run=read(args.freeze),read(args.run)
        tokenizer=None
        if args.cache_dir:
            from transformers import AutoTokenizer
            c=frozen['model']
            snapshot=args.cache_dir/('models--'+c['model_id'].replace('/','--'))/'snapshots'/c['model_revision']
            tokenizer=AutoTokenizer.from_pretrained(str(snapshot),use_fast=True,local_files_only=True)
        if args.command=='audit':
            from pipeline_rounds.runner import audit
            result=audit(run,frozen,args.freeze,tokenizer)
        else:
            from pipeline_rounds.metrics import summarize
            result=summarize(run,frozen,args.freeze,tokenizer)
        write_new(args.output,result)
        if args.command=='evaluate': result={'stage':result['stage'],'selection':result.get('selection'),'output':str(args.output)}
    import json
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__': main()
