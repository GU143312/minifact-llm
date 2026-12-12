"""Freeze, execute and audit the small relation semantics diagnostic."""
import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import relation_format_v2 as fmt
import relation_semantic_diagnostic as diag
from relation_semantic_cases import fixtures
from relation_study import snapshot_hashes
from evidence_selection.runner import JournalBackend
from next_eval.backend import payload
from next_eval.common import now, read, require, sha, write_new
from next_eval.runner import calibration, order
from scripts.audit_accuracy import check_generation
from scripts.check_accuracy import load_backend
from scripts.check_calibrated_accuracy import validate_execution

FILES = ['relation_semantic_cases.py', 'relation_semantic_diagnostic.py',
         'scripts/relation_semantic.py', 'tests/test_relation_semantic.py',
         'docs/RELATION_SEMANTIC_DIAGNOSTIC.md']
PRIOR = 'reports/relation_v2_20261201/registration.json'


def bindings():
    old = read(ROOT/PRIOR)['bindings']
    require(all(sha(ROOT/p) == digest for p, digest in old.items()), 'Prior frozen source changed')
    return {**old, **{p: sha(ROOT/p) for p in [PRIOR, *FILES]}}


def same_or_new(path, value):
    if path.exists():
        require(read(path) == value, f'Existing artifact differs: {path.name}')
    else:
        write_new(path, value)


def freeze(directory, cache):
    rows, refs = fixtures()
    config = read(ROOT/'config.json')
    snapshots = snapshot_hashes(cache, config)
    require(snapshots == read(ROOT/PRIOR)['snapshot_sha256'], 'Model weights changed')
    plan = {'version': 'relation-semantic-diagnostic-v1', 'bindings': bindings(),
            'model': config, 'snapshot_sha256': snapshots, 'runtime': calibration()['execution'],
            'inputs': rows, 'expectations': refs,
            'prompts': {a: diag.mapper_prompt(a) for a in ('C', 'R', 'R1', 'R2', 'L0', 'L1', 'L2')},
            'D_prompt': diag.JUDGE, 'final_prompt': fmt.FINAL,
            'expected_calls': 368, 'primary_count': 24, 'perturbation_count': 16,
            'limitations': 'Agent-authored fictional diagnostic, not independently human-adjudicated news gold. No significance or generalization claim. No tuning during this run.'}
    destination = directory/'registration.json'
    if destination.exists():
        require({k: v for k, v in read(destination).items() if k != 'created_at_utc'} == plan, 'Registration changed')
    else:
        require(not directory.exists() or not list(directory.iterdir()), 'Unregistered nonempty directory')
        write_new(destination, {**plan, 'created_at_utc': now()})
    return read(destination)


def audit_one(value, row, arm, adapter, config, eos, counts):
    diag.Replay(value).check(row, arm)
    for call in value['calls']:
        generation = call['generation']
        mapping = call['role'] == 'feedback'
        # Empty labels means no label-span mean on mapper output; still audit every
        # trace token, finite logprob/entropy, decode, cap, EOS and non-special mean.
        check_generation(generation, config, eos, 'review' if mapping else 'decision', counts,
                         labels=() if mapping else ('TRUE', 'FALSE', 'UNKNOWN'), tokenizer=adapter.base.tokenizer)
        if mapping:
            grammar = adapter.label_grammar if arm.startswith('L') else adapter.card_grammar(tuple(q['id'] for q in payload(row, 'D')['evidence']))
            grammar.verify(generation['generated_token_ids'])
            probe = generation['first_step_probe']
            require(probe['allowed_token_ids'] == grammar.allowed([]), 'First choice set changed')
            logs = probe['raw_logprobs']
            require(set(logs) == set(map(str, grammar.allowed([]))), 'Missing candidate first-token score')
            require(all(math.isfinite(x) and x <= 0 for x in logs.values()), 'Invalid candidate scores')
            selected = str(generation['generated_token_ids'][0])
            require(logs[selected] == max(logs.values()), 'Greedy first token differs from best allowed logit')
            require(abs(logs[selected] - generation['token_trace'][0]['raw_logprob']) < 1e-6, 'Probe/trace mismatch')
            counts['grammar_and_first_step_audited'] += 1


def execute(directory, cache):
    reg = freeze(directory, cache)
    require(not (directory/'run.json').exists(), 'Completed run already exists; use summarize')
    base, runtime, torch = load_backend(reg['model'], cache)
    terminator = validate_execution(base, runtime, calibration())
    adapter = diag.Adapter(base, terminator)
    eos = base.model.generation_config.eos_token_id
    eos = eos if isinstance(eos, list) else [eos]
    same_or_new(directory/'session.json', {'registration_sha256': sha(directory/'registration.json'),
        'execution': runtime, 'terminator': terminator,
        'relation_token_ids': {k: list(v) for k, v in adapter.label_grammar.tokens.items()}})
    refs = {r['id']: r for r in reg['expectations']}
    results, counts = [], Counter()
    for index, row in enumerate(reg['inputs']):
        item = {'id': row['id'], 'arms': {}}
        for arm in order(diag.arms_for(refs[row['id']]), index):
            folder = directory/'journal'/row['id']/arm
            journal = JournalBackend(adapter, folder, torch)
            value = journal.finish(diag.run_arm(journal, row, arm))
            audit_one(value, row, arm, adapter, reg['model'], eos, counts)
            same_or_new(folder/'result.json', value)
            item['arms'][arm] = value
        results.append(item)
        print(f'Semantic diagnostic: {index+1}/{len(reg["inputs"])} rows; {counts["generation_calls"]}/368 calls audited', flush=True)
    require(bindings() == reg['bindings'], 'Source changed during run')
    require(counts['generation_calls'] == reg['expected_calls'], 'Incomplete call census')
    write_new(directory/'run.json', {'registration_sha256': sha(directory/'registration.json'),
        'completed_at_utc': now(), 'counts': dict(counts), 'results': results})
    summarize(directory, cache)


def summarize(directory, cache):
    from transformers import AutoTokenizer
    reg, run = read(directory/'registration.json'), read(directory/'run.json')
    require(reg['bindings'] == bindings(), 'Frozen sources changed')
    require(run['registration_sha256'] == sha(directory/'registration.json'), 'Run registration mismatch')
    require(reg['created_at_utc'] <= run['completed_at_utc'], 'Invalid chronology')
    session = read(directory/'session.json')
    require(session['registration_sha256'] == run['registration_sha256'], 'Session binding mismatch')
    snapshot = cache/('models--'+reg['model']['model_id'].replace('/', '--'))/'snapshots'/reg['model']['model_revision']
    tokenizer = AutoTokenizer.from_pretrained(str(snapshot), use_fast=True, local_files_only=True)
    from types import SimpleNamespace
    adapter = diag.Adapter(SimpleNamespace(tokenizer=tokenizer), session['terminator'])
    require(session['relation_token_ids'] == {k:list(v) for k,v in adapter.label_grammar.tokens.items()}, 'Stored tokenization changed')
    eos = session['execution']['model_generation_config']['eos_token_id']
    eos = eos if isinstance(eos, list) else [eos]
    counts, journal_hashes = Counter(), {}
    refs = {r['id']: r for r in reg['expectations']}
    require([r['id'] for r in run['results']] == [r['id'] for r in reg['inputs']], 'Incomplete/reordered rows')
    for row, result in zip(reg['inputs'], run['results']):
        require(set(result['arms']) == set(diag.arms_for(refs[row['id']])), 'Arm census mismatch')
        for arm, value in result['arms'].items():
            audit_one(value, row, arm, adapter, reg['model'], eos, counts)
            folder = directory/'journal'/row['id']/arm
            require(read(folder/'result.json') == value, 'Stored result mismatch')
            raw = [read(folder/f'call_{i:03d}.json') for i in range(len(value['calls']))]
            require(len(list(folder.glob('call_*.json'))) == len(raw), 'Extra journal call')
            for record, call in zip(raw, value['calls']):
                gen = record['generation']
                if record['role'] == 'decision':
                    gen = diag.decision_from_generation(gen)['generation']
                require(call == {'role': record['role'], 'generation': gen}, 'Raw journal mismatch')
            require(value['elapsed_seconds'] == sum(r['elapsed_seconds'] for r in raw), 'Timing sum mismatch')
            for path in folder.glob('*.json'):
                journal_hashes[path.relative_to(directory).as_posix()] = sha(path)
    require(dict(counts) == run['counts'] and counts['generation_calls'] == 368, 'Audit counts mismatch')
    require(len(list((directory/'journal').rglob('call_*.json'))) == 368, 'Extra journal folders/calls')
    require(not list(directory.rglob('*.pending')), 'Unresolved pending write')
    metrics = diag.summarize(run['results'], reg['expectations'])
    metrics.update(registration_sha256=run['registration_sha256'], run_sha256=sha(directory/'run.json'),
                   audit_counts=dict(counts), journal_sha256=journal_hashes)
    same_or_new(directory/'metrics.json', metrics)
    print(json.dumps({'gates': metrics['diagnostic_gates'], 'audit': dict(counts)}, indent=2), flush=True)
    return metrics


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['run', 'summarize'])
    parser.add_argument('--directory', required=True, type=Path)
    parser.add_argument('--cache', default='E:/MiniFact-LLM-runtime/hf-cache', type=Path)
    args = parser.parse_args()
    (execute if args.action == 'run' else summarize)(args.directory, args.cache)
