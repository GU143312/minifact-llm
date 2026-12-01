"""Execute the frozen layer diagnosis and one prospective H validation."""
import argparse
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import layer_study as study
from next_eval.common import read,write_new


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='command',required=True)
    q=sub.add_parser('register')
    for name in ('prior-run','prior-freeze','output'):q.add_argument('--'+name,type=Path,required=True)
    q=sub.add_parser('freeze');q.add_argument('--stage',choices=('selection','diagnostic','test'),required=True)
    q.add_argument('--registration',type=Path,required=True);q.add_argument('--previous-run',type=Path)
    q.add_argument('--output',type=Path,required=True)
    q=sub.add_parser('run')
    q.add_argument('--freeze',type=Path,required=True);q.add_argument('--output',type=Path,required=True)
    q.add_argument('--cache-dir',type=Path,default=Path('E:/MiniFact-LLM-runtime/hf-cache'))
    q.add_argument('--resume',action='store_true')
    for name in ('audit','evaluate'):
        q=sub.add_parser(name)
        for arg in ('run','freeze','output'):q.add_argument('--'+arg,type=Path,required=True)
        q.add_argument('--cache-dir',type=Path)
    a=p.parse_args()
    if a.command=='register':
        v=study.register(a.output,a.prior_run,a.prior_freeze)
        result={'sources':len(v['sources_sha256']),'candidate':'H','diagnostic_cases':12,'test_cases':120}
    elif a.command=='freeze':
        v=study.freeze(a.stage,a.registration,a.output,a.previous_run)
        result={'stage':v['stage'],'arms':v['arms'],'samples':len(v['ids'])}
    elif a.command=='run':
        v=study.execute(a.freeze,a.output,a.cache_dir,a.resume)
        result={'stage':v['stage'],'completed':v['completed'],'samples':len(v['results'])}
    else:
        run,frozen=read(a.run),read(a.freeze);tokenizer=None
        if a.cache_dir:
            from transformers import AutoTokenizer
            c=read(frozen['registration_file'])['model']
            snapshot=a.cache_dir/('models--'+c['model_id'].replace('/','--'))/'snapshots'/c['model_revision']
            tokenizer=AutoTokenizer.from_pretrained(str(snapshot),use_fast=True,local_files_only=True)
        v=(study.audit if a.command=='audit' else study.summarize)(run,frozen,a.freeze,tokenizer)
        write_new(a.output,v)
        result=v if a.command=='audit' else {'stage':v['stage'],'stability':v.get('stability'),'output':str(a.output)}
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
