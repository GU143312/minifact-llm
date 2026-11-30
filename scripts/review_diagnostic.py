"""Freeze, execute and audit the predeclared 37 x 4 review diagnostic."""
import argparse
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import review_diagnostic as study
from next_eval.common import read,write_new


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    p=sub.add_parser('freeze');p.add_argument('--previous-run',type=Path,required=True)
    p.add_argument('--previous-freeze',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    for cmd in ('run','audit','summarize'):
        p=sub.add_parser(cmd);p.add_argument('--freeze',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
        p.add_argument('--cache-dir',type=Path,default=Path('E:/MiniFact-LLM-runtime/hf-cache'))
        if cmd=='run':p.add_argument('--resume',action='store_true')
        else:p.add_argument('--run',type=Path,required=True)
    args=parser.parse_args()
    if args.command=='freeze':
        f=study.freeze(args.previous_run,args.previous_freeze,args.output)
        result={'samples':len(f['rows']),'calls':148,'sources':len(f['sources_sha256'])}
    elif args.command=='run':
        r=study.execute(args.freeze,args.output,args.cache_dir,args.resume);result={'completed':r['completed'],'calls':len(r['records'])}
    else:
        from transformers import AutoTokenizer
        frozen,run=read(args.freeze),read(args.run);config=frozen['model']
        snapshot=args.cache_dir/('models--'+config['model_id'].replace('/','--'))/'snapshots'/config['model_revision']
        tokenizer=AutoTokenizer.from_pretrained(str(snapshot),local_files_only=True,use_fast=True)
        audited=study.audit(run,frozen,args.freeze,tokenizer)
        result=audited if args.command=='audit' else {
            'audit':audited,**study.summarize(run['records'],read(ROOT/study.INVENTORY))}
        write_new(args.output,result)
        if args.command=='summarize':result={'signal':result['diagnostic_signal'],'test_may_run':False}
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
