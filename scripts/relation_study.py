"""Register, run once, and evaluate the bounded relation-card study."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import relation_study as study
from next_eval.common import read, write_new


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    q = sub.add_parser('register')
    q.add_argument('--output', type=Path, required=True)
    q.add_argument('--prior-run', type=Path, required=True)
    q.add_argument('--cache-dir', type=Path, default=Path('E:/MiniFact-LLM-runtime/hf-cache'))
    q = sub.add_parser('run')
    q.add_argument('--registration', type=Path, required=True)
    q.add_argument('--cache-dir', type=Path, default=Path('E:/MiniFact-LLM-runtime/hf-cache'))
    q.add_argument('--resume', action='store_true')
    for name in ('audit', 'evaluate'):
        q = sub.add_parser(name)
        q.add_argument('--registration', type=Path, required=True)
        q.add_argument('--output', type=Path, required=True)
        q.add_argument('--cache-dir', type=Path)
    a = p.parse_args()
    if a.command == 'register':
        v = study.register(a.output, a.prior_run, a.cache_dir)
        result = {'registered': str(a.output), 'sources': len(v['sources_sha256']), 'cases': len(v['ids'])}
    elif a.command == 'run':
        v = study.execute(a.registration, a.cache_dir, a.resume)
        result = {'completed': v['completed'], 'cases': len(v['results'])}
    else:
        reg = read(a.registration); run = read(reg['output_file']); tokenizer = None
        if a.cache_dir:
            from transformers import AutoTokenizer
            c = reg['model']
            snapshot = a.cache_dir/('models--'+c['model_id'].replace('/', '--'))/'snapshots'/c['model_revision']
            tokenizer = AutoTokenizer.from_pretrained(str(snapshot), use_fast=True, local_files_only=True)
        v = (study.audit if a.command == 'audit' else study.summarize)(run, reg, a.registration, tokenizer)
        write_new(a.output, v)
        result = v if a.command == 'audit' else {'decision': v['decision'], 'output': str(a.output)}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
