"""Frozen single-model experiment with resumable, bound per-call journals."""
import argparse
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from next_eval.common import read, write_new, sha, now, require
from scripts.relation_semantic import same_or_new
from scripts import math_task_run as previous
from scope_contract import study
from scope_contract.cases import fresh
from source_isolation import generation as gen
from runtime_sdpa_math import load

D = previous.weights.RUNTIME / 'experiments/scope_contract_20261203'
PARENT = ROOT / 'reports/math_task_comparison_20261203/manifest.json'
DATA = ROOT / 'data/scope_contract_20261203.json'
LOG = D.parent / 'scope_contract_20261203_tests.log'
FILES = ['scope_contract/__init__.py', 'scope_contract/interface.py', 'scope_contract/cases.py',
         'scope_contract/study.py', 'scripts/scope_contract_run.py', 'tests/test_scope_contract.py',
         'docs/SCOPE_CONTRACT_PROTOCOL.md', 'data/scope_contract_20261203.json']


def parent():
    p = previous.validate(); m = read(PARENT)
    require(all(sha(ROOT / f) == h for f, h in m['files'].items()), 'Parent source changed')
    require(all(sha(Path(f)) == h for f, h in m['runtime'].items()), 'Parent runtime evidence changed')
    return p


def sources(): return {f: sha(ROOT / f) for f in FILES}


def freeze():
    p = parent(); rows = fresh(); regression = p['fresh_cases']
    same_or_new(DATA, {'kind': 'Agent-authored paired synthetic diagnostics', 'human_confirmed': False, 'cases': rows})
    require(previous.packages() == p['packages'], 'Packages changed')
    require(previous.snapshot_hashes(previous.weights.CACHE, p['models']['3b']) == p['snapshot_hashes']['3b'], 'Checkpoint changed')
    test = LOG.read_text(encoding='utf-8', errors='replace')
    require('Ran 22 tests' in test and '\nOK' in test and 'skipped=' not in test, 'Tests incomplete')
    specs = study.specifications(regression, rows); require(len(specs) == 169, 'Census differs')
    write_new(D / 'registration.json', {'created_at_utc': now(), 'parent_sha256': sha(PARENT), 'sources': sources(),
        'config': p['models']['3b'], 'packages': p['packages'], 'snapshot_hashes': p['snapshot_hashes']['3b'],
        'regression': regression, 'fresh': rows, 'specifications': specs, 'test_sha256': sha(LOG),
        'human_confirmed_accuracy': None, 'production_promotion': False})
    print('FROZEN: 169 calls, 9 distinct fresh claims, 18 paired relation packets', flush=True)


def validate():
    p = parent(); r = read(D / 'registration.json')
    require(r['parent_sha256'] == sha(PARENT) and r['sources'] == sources(), 'Source freeze changed')
    require(r['packages'] == p['packages'] == previous.packages(), 'Packages changed')
    require(r['config'] == p['models']['3b'] and r['snapshot_hashes'] == p['snapshot_hashes']['3b'], 'Model changed')
    require(r['fresh'] == fresh() == read(DATA)['cases'] and r['regression'] == p['fresh_cases'], 'Data changed')
    require(r['specifications'] == study.specifications(r['regression'], r['fresh']), 'Specifications changed')
    require(r['test_sha256'] == sha(LOG), 'Test evidence changed')
    return r


def run():
    r = validate(); cfg = r['config']; d = D / '3b'
    require(not (d / 'run.json').exists(), 'Completed run exists')
    require(previous.snapshot_hashes(previous.weights.CACHE, cfg) == r['snapshot_hashes'], 'Checkpoint changed')
    with load(cfg, previous.weights.RUNTIME / 'offload/scope_contract_20261203/3b') as (base, execution, torch):
        require(execution['device_map'] == read(previous.D / '3b/session.json')['execution']['device_map'], 'Placement changed')
        td = gen.build_token_enforcer_tokenizer_data(base.tokenizer)
        eos = base.model.generation_config.eos_token_id; eos = eos if isinstance(eos, list) else [eos]
        same_or_new(d / 'session.json', {'registration_sha256': sha(D / 'registration.json'), 'execution': execution, 'eos_ids': eos})
        calls = []
        for index, spec in enumerate(r['specifications']):
            path = d / 'journal' / (spec['id'] + '_' + spec['arm'] + '.json')
            require(previous.state(base, torch) == previous.EXPECTED_STATE, 'Runtime state changed')
            if path.exists():
                call = read(path)
                require(call['spec'] == spec and call['runtime_state'] == previous.EXPECTED_STATE, 'Resume mismatch')
            else:
                torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); start = time.perf_counter()
                generation = gen.emit(base, spec['system'], spec['request'], spec['cap'], td, spec['schema'])
                torch.cuda.synchronize()
                call = {'spec': spec, 'generation': generation, 'seconds': time.perf_counter() - start,
                        'peak_cuda_bytes': torch.cuda.max_memory_allocated(), 'runtime_state': previous.state(base, torch)}
                same_or_new(path, call)
            calls.append(call)
            print(f"{index+1}/169 {spec['id']} {spec['arm']} {len(call['generation']['generated_token_ids'])} tokens", flush=True)
            if spec['cohort'] == 'health':
                require(study.output(spec, call['generation'], [])['exact_copy'], 'Health failed; journal preserved')
        validate()
        write_new(d / 'run.json', {'registration_sha256': sha(D / 'registration.json'), 'session_sha256': sha(d / 'session.json'),
            'completed_at_utc': now(), 'calls': calls})


def audit():
    from transformers import AutoTokenizer
    r = validate(); cfg = r['config']; d = D / '3b'; run = read(d / 'run.json'); session = read(d / 'session.json')
    require(run['registration_sha256'] == session['registration_sha256'] == sha(D / 'registration.json') and
            run['session_sha256'] == sha(d / 'session.json'), 'Run binding')
    ex = session['execution']
    require(ex['actual_dtype'] == 'torch.bfloat16' and ex['actual_revision'] == cfg['model_revision'] and
            ex['attention_implementation'] == 'sdpa' and ex['sdpa_backend'] == 'MATH' and not ex['math_reduced_precision'], 'Runtime identity')
    require(ex['device_map'] == read(previous.D / '3b/session.json')['execution']['device_map'], 'Placement mismatch')
    tok = AutoTokenizer.from_pretrained(str(previous.weights.snapshot(cfg)), use_fast=True, local_files_only=True)
    td = gen.build_token_enforcer_tokenizer_data(tok); rows = r['regression'] + r['fresh']; out = []
    require(len(run['calls']) == len(r['specifications']) == 169, 'Call census')
    for spec, call in zip(r['specifications'], run['calls']):
        require(call['spec'] == spec and call == read(d / 'journal' / (spec['id'] + '_' + spec['arm'] + '.json')), 'Journal binding')
        require(call['runtime_state'] == previous.EXPECTED_STATE, 'Call runtime mismatch')
        g = call['generation']; gen.audit(g, tok, td, spec['system'], spec['request'], spec['cap'], cfg, session['eos_ids'], spec['schema'])
        scores = [t['raw_logprob'] for t in g['token_trace'] if not t['special']]
        require(g['mean_nonspecial_generated_logprob'] == (sum(scores)/len(scores) if scores else None), 'Logprob differs')
        parsed = study.output(spec, g, rows)
        if spec['cohort'] == 'health': require(parsed['exact_copy'], 'Health failure')
        out.append({'id': spec['id'], 'arm': spec['arm'], 'cohort': spec['cohort'], 'output': parsed,
                    'raw_response': g['raw_response'], 'mean_raw_logprob': g['mean_nonspecial_generated_logprob'],
                    'input_tokens': len(g['prompt_input_ids']), 'output_tokens': len(g['generated_token_ids']),
                    'seconds': call['seconds'], 'peak_cuda_bytes': call['peak_cuda_bytes']})
    same_or_new(d / 'audit.json', {'run_sha256': sha(d / 'run.json'), 'replayed_calls': len(out), 'outputs': out})
    print({'result': 'PASS', 'calls': len(out), 'health_passes': sum(x['output']['exact_copy'] for x in out if x['cohort'] == 'health')}, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['freeze', 'run', 'audit']); globals()[p.parse_args().action]()
