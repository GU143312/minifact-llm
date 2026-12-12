"""Non-overwriting execution and token audit for the unified MATH task rerun."""
import argparse
import sys
import time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from next_eval.common import read, write_new, sha, now, require
from scripts.relation_semantic import same_or_new
from scripts.minimal_claims_run import packages, snapshot_hashes, weights
from scripts.runtime_integrity import validate as diagnostic_validate
from source_isolation import generation as gen
from runtime_sdpa_math import load
import runtime_integrity as copy_eval
import math_task_comparison as study

D = weights.RUNTIME / 'experiments/math_task_comparison_20261203'
PARENT = ROOT / 'reports/runtime_integrity_20261203/manifest.json'
OLD = weights.RUNTIME / 'experiments/minimal_claims_20261203'
DATA = ROOT / 'data/math_task_comparison_20261203.json'
FILES = ['math_task_comparison.py', 'scripts/math_task_run.py', 'tests/test_math_task_comparison.py',
         'docs/MATH_TASK_COMPARISON_PROTOCOL.md', 'data/math_task_comparison_20261203.json']


def parents():
    r = diagnostic_validate(); m = read(PARENT)
    require(all(sha(ROOT / p) == h for p, h in m['files'].items()), 'Runtime repair delivery changed')
    require(all(sha(Path(p)) == h for p, h in m['runtime'].items()), 'Runtime repair evidence changed')
    return r


def sources():
    return {p: sha(ROOT / p) for p in FILES}


def freeze():
    r = parents(); old = read(OLD / 'registration.json')
    data = {'kind': 'Agent-authored synthetic fresh task controls', 'human_confirmed': False,
            'cases': study.FRESH, 'relation_reasons': study.REASONS}
    same_or_new(DATA, data)
    actual = {n: snapshot_hashes(weights.CACHE, cfg) for n, cfg in r['models'].items()}
    require(actual == r['snapshot_hashes'], 'Checkpoint differs')
    configs = {n: {**cfg, 'attention_implementation': 'sdpa', 'sdpa_backend': 'MATH'} for n, cfg in r['models'].items()}
    require(packages() == r['packages'], 'Package environment changed')
    log = D.parent / 'math_task_comparison_20261203_tests.log'
    require(log.exists() and '\nOK' in log.read_text(encoding='utf-8', errors='replace'), 'Pre-run tests missing')
    write_new(D / 'registration.json', {'created_at_utc': now(), 'parent_sha256': sha(PARENT), 'source_hashes': sources(),
        'models': configs, 'packages': r['packages'], 'snapshot_hashes': actual, 'old_cases': old['cases'],
        'fresh_cases': study.FRESH, 'health': study.HEALTH, 'specifications': study.specifications(old['cases']),
        'test_log_sha256': sha(log), 'old_registration_sha256': sha(OLD / 'registration.json'),
        'human_confirmed_accuracy': None, 'production_promotion': False})
    print('FROZEN: 16 packets/model, 102 generations overall', flush=True)


def validate():
    p = parents(); r = read(D / 'registration.json')
    require(r['parent_sha256'] == sha(PARENT) and r['source_hashes'] == sources(), 'Frozen source binding')
    require(r['packages'] == packages() == p['packages'], 'Packages differ')
    require(r['old_registration_sha256'] == sha(OLD / 'registration.json'), 'Old registration differs')
    require(r['old_cases'] == read(OLD / 'registration.json')['cases'] and r['fresh_cases'] == study.FRESH, 'Cases differ')
    require(r['specifications'] == study.specifications(r['old_cases']), 'Specifications differ')
    require(read(DATA)['cases'] == study.FRESH and read(DATA)['relation_reasons'] == study.REASONS, 'Dataset differs')
    require(r['models'] == {n: {**cfg, 'attention_implementation': 'sdpa', 'sdpa_backend': 'MATH'} for n, cfg in p['models'].items()}, 'Configuration differs')
    require(r['test_log_sha256'] == sha(D.parent / 'math_task_comparison_20261203_tests.log'), 'Test evidence differs')
    return r


def state(base, torch):
    c = torch.backends.cuda
    return {'attention': base.model.config._attn_implementation, 'math': c.math_sdp_enabled(),
            'flash': c.flash_sdp_enabled(), 'efficient': c.mem_efficient_sdp_enabled(),
            'cudnn': c.cudnn_sdp_enabled(), 'math_reduction': c.fp16_bf16_reduction_math_sdp_allowed(),
            'gemm_reduction': c.matmul.allow_bf16_reduced_precision_reduction,
            'tf32_matmul': c.matmul.allow_tf32, 'tf32_cudnn': torch.backends.cudnn.allow_tf32,
            'deterministic': torch.are_deterministic_algorithms_enabled()}


EXPECTED_STATE = {'attention': 'sdpa', 'math': True, 'flash': False, 'efficient': False, 'cudnn': False,
                  'math_reduction': False, 'gemm_reduction': True, 'tf32_matmul': False, 'tf32_cudnn': False, 'deterministic': True}


def run(name):
    r = validate(); cfg = r['models'][name]; d = D / name
    require(not (d / 'run.json').exists(), 'Run already complete')
    require(snapshot_hashes(weights.CACHE, cfg) == r['snapshot_hashes'][name], 'Checkpoint changed')
    with load(cfg, weights.RUNTIME / 'offload/math_task_comparison_20261203' / name) as (base, execution, torch):
        require(execution['device_map'] == read(OLD / name / 'session.json')['execution']['device_map'], 'Old/new placement differs')
        td = gen.build_token_enforcer_tokenizer_data(base.tokenizer)
        eos = base.model.generation_config.eos_token_id; eos = eos if isinstance(eos, list) else [eos]
        require(state(base, torch) == EXPECTED_STATE, 'Runtime state differs')
        same_or_new(d / 'session.json', {'registration_sha256': sha(D / 'registration.json'), 'execution': execution, 'eos_ids': eos})
        calls = []
        for i, s in enumerate(r['specifications']):
            path = d / 'journal' / (s['id'] + '_' + s['arm'] + '.json')
            if path.exists():
                call = read(path)
                require(call['spec'] == s and call['runtime_state'] == EXPECTED_STATE, 'Resume journal differs')
            else:
                require(state(base, torch) == EXPECTED_STATE, 'Runtime state drift')
                torch.cuda.synchronize(); torch.cuda.reset_peak_memory_stats(); start = time.perf_counter()
                g = gen.emit(base, s['system'], s['request'], s['cap'], td, s['schema'])
                torch.cuda.synchronize()
                call = {'spec': s, 'generation': g, 'seconds': time.perf_counter() - start,
                        'peak_cuda_bytes': torch.cuda.max_memory_allocated(), 'runtime_state': state(base, torch)}
                same_or_new(path, call)
            calls.append(call)
            print(f"{name} {i + 1}/51 {s['id']} {s['arm']} {len(call['generation']['generated_token_ids'])} tokens", flush=True)
            if s['cohort'] == 'health':
                g = call['generation']; verdict = copy_eval.evaluate(g['raw_response'], g['ended_with_eos'], s['request']['source'])
                require(verdict['exact_copy'], 'Health copy failed; stored generation retained, task halted')
        validate()
        write_new(d / 'run.json', {'registration_sha256': sha(D / 'registration.json'), 'session_sha256': sha(d / 'session.json'),
                                  'completed_at_utc': now(), 'calls': calls})


def audit(name):
    from transformers import AutoTokenizer
    r = validate(); d = D / name; cfg = r['models'][name]
    run = read(d / 'run.json'); session = read(d / 'session.json'); ex = session['execution']
    require(run['registration_sha256'] == session['registration_sha256'] == sha(D / 'registration.json') and run['session_sha256'] == sha(d / 'session.json'), 'Run binding')
    require(ex['actual_dtype'] == 'torch.bfloat16' and ex['actual_revision'] == cfg['model_revision'] and
            ex['attention_implementation'] == 'sdpa' and ex['sdpa_backend'] == 'MATH' and not ex['math_reduced_precision'], 'Execution identity')
    require(ex['device_map'] == read(OLD / name / 'session.json')['execution']['device_map'], 'Device mapping changed')
    tok = AutoTokenizer.from_pretrained(str(weights.snapshot(cfg)), use_fast=True, local_files_only=True)
    td = gen.build_token_enforcer_tokenizer_data(tok); rows = {x['id']: x for x in r['old_cases'] + r['fresh_cases']}
    require(len(run['calls']) == len(r['specifications']) == 51, 'Call census')
    out = []
    for s, call in zip(r['specifications'], run['calls']):
        require(call['spec'] == s and call == read(d / 'journal' / (s['id'] + '_' + s['arm'] + '.json')), 'Journal binding')
        require(call['runtime_state'] == EXPECTED_STATE, 'Per-call execution differs')
        g = call['generation']; gen.audit(g, tok, td, s['system'], s['request'], s['cap'], cfg, session['eos_ids'], s['schema'])
        values = [t['raw_logprob'] for t in g['token_trace'] if not t['special']]
        require(g['mean_nonspecial_generated_logprob'] == (sum(values) / len(values) if values else None), 'Mean logprob differs')
        if s['cohort'] == 'health': p = copy_eval.evaluate(g['raw_response'], g['ended_with_eos'], s['request']['source'])
        elif s['arm'] == 'direct': p = {'label': study.direct.parse(g) or 'execution_failure'}
        else: p = study.api.parse(g, rows[s['id']], s['arm'])
        out.append({'id': s['id'], 'arm': s['arm'], 'cohort': s['cohort'], 'output': p, 'raw_response': g['raw_response'],
                    'mean_raw_logprob': g['mean_nonspecial_generated_logprob'], 'seconds': call['seconds'],
                    'input_tokens': len(g['prompt_input_ids']), 'output_tokens': len(g['generated_token_ids']), 'peak_cuda_bytes': call['peak_cuda_bytes']})
    same_or_new(d / 'audit.json', {'run_sha256': sha(d / 'run.json'), 'replayed_calls': len(out), 'outputs': out})
    print({'model': name, 'replayed_calls': len(out), 'health_passes': sum(x['output']['exact_copy'] for x in out if x['cohort'] == 'health'), 'result': 'PASS'}, flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['freeze', 'run', 'audit'])
    parser.add_argument('--model', choices=['3b', '7b']); args = parser.parse_args()
    if args.action == 'freeze': freeze()
    else: globals()[args.action](args.model)
