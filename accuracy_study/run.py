"""Seal, resume, replay, and score in that order. All heavy artifacts live on E:."""
import argparse
from importlib.metadata import version
import math

from accuracy_backend import decision_from_generation, LABEL_MAP
from accuracy_study.design import CANDIDATES, PROMPTS, U, decide, request
from accuracy_study.trial import BASE, FILES, METHODS, evaluate, packets, projection
from mechanism_study.design import rotate
from mechanism_study.history import DEFAULT, immutable
from mechanism_study.run import HEALTH, Journal, runtime
from model_format_runtime import CACHE, snapshot
from next_eval.backend import EvaluationBackend
from next_eval.common import ROOT, now, object_sha, read, require, sha, write_new
from relation_study import snapshot_hashes
from scripts.math_task_run import EXPECTED_STATE, state

FILES_BOUND = ['accuracy_study/'+s+'.py' for s in ('__init__', 'design', 'trial', 'run')] + [
    'docs/ACCURACY_STAGE_PROTOCOL.md', 'tests/test_accuracy_study.py']
LABEL_IDS = {'TRUE': 20611, 'FALSE': 30351, 'UNKNOWN': 51378}


def registration(create=False, base=BASE):
    parent = read(DEFAULT/'registration.json')
    original_session = read(DEFAULT/'bf16/session.json')
    require(original_session['registration_sha256'] == sha(DEFAULT/'registration.json'),
            'Unexpected previous registration')
    hashes = {**parent['old_files'], **parent['sources'], **{k: sha(ROOT/k) for k in FILES_BOUND}}
    require(all(sha(ROOT/f) == h for f, h in hashes.items()), 'Frozen study or dependency changed')
    versions = {k: version(k) for k in parent['packages']}
    require(versions == parent['packages'], 'Runtime versions changed')
    cfg = parent['config']['bf16']
    weights = snapshot_hashes(CACHE, cfg)
    require(weights == parent['snapshot'], 'Checkpoint changed')
    rows, data = packets()
    spec = dict(schema=1, config=cfg, snapshot=weights, data=data, sources=hashes,
                packages={**versions, 'numpy': version('numpy')}, prompts=PROMPTS, label_ids=LABEL_IDS,
                parent_sha256=sha(DEFAULT/'registration.json'), prior_session_sha256=sha(DEFAULT/'bf16/session.json'),
                candidates=list(CANDIDATES), diagnostic_only=['E', 'B'], production_upgrade=False,
                target='accuracy > 80%, no increase in strict or inclusive misses, no increase in FP',
                message_sha256={k: object_sha([[list(request(row, name)) for name in PROMPTS]
                                                  for row in values]) for k, values in rows.items()})
    path = base/'registration.json'
    if create and not path.exists():
        write_new(path, {**spec, 'created_at_utc': now()})
    reg = read(path)
    require({k: v for k, v in reg.items() if k != 'created_at_utc'} == spec, 'Registration differs')
    return reg, rows


class Capture(EvaluationBackend):
    """Observe the same forward pass used by greedy generation, without altering logits."""
    def generate(self, system, request_data, role):
        if role != 'decision':
            return super().generate(system, request_data, role)
        import torch
        first = {}

        def observe(module, inputs, output):
            if first:
                return
            with torch.inference_mode():
                full = torch.log_softmax(output.logits[0, -1].float(), dim=-1)
                ids = list(LABEL_IDS.values())
                first.update(zip(LABEL_IDS, full[ids].tolist()))

        handle = self.base.model.register_forward_hook(observe)
        try:
            result = super().generate(system, request_data, role)
        finally:
            handle.remove()
        require(set(first) == set(LABEL_IDS), 'No first-token logits')
        result['first_label_lp'] = first
        return result


def check_lp(g):
    first = g['first_label_lp']
    trace = g['token_trace'][0]
    require(set(first) == set(LABEL_IDS) and all(math.isfinite(v) and v <= 1e-6 for v in first.values())
            and sum(math.exp(v) for v in first.values()) <= 1.00001, 'Invalid label log masses')
    for label, idx in LABEL_IDS.items():
        if trace['token_id'] == idx:
            require(abs(first[label]-trace['raw_logprob']) < 1e-5, 'Greedy raw logprob differs')
    require(max(first.values()) <= trace['raw_logprob']+1e-5, 'Greedy output differs from raw logits')


def observe_case(log, row, i, keys, methods, model):
    log.sid, log.records = row['id'], {}
    calls = {}
    for name in rotate(keys, i):
        g = log.emit(name, *request(row, name), 'decision')
        check_lp(g)
        result = decision_from_generation(g)
        v = result['verdict']
        if name == 'B' and v == U:
            v = None
        record = log.records[name]
        calls[name] = dict(verdict=v, first_label_lp=g['first_label_lp'],
                           label_lp=g['mean_label_token_logprob'] if v else None,
                           seconds=record['seconds'], peak_bytes=record['peak_bytes'],
                           input_tokens=len(g['prompt_input_ids']), generated_tokens=len(g['generated_token_ids']))
    predictions = {k: decide(k, calls, model) for k in methods}
    return log.finish({'readings': calls, 'predictions': predictions})


def run_stage(stage, reg, rows, tokenizer, live=None, base=BASE):
    path = base/stage
    keys, dependencies, model = projection(stage, base)
    methods = () if stage == 'fit' else METHODS if stage == 'dev' else (
        'D', read(base/'dev'/'outcome.json')['winner'])
    cfg = reg['config']
    for k, token in LABEL_IDS.items():
        require(tokenizer.encode(k, add_special_tokens=False) == [token], 'Not a single label token')
    common = dict(mode='bf16', stage=stage, registration_sha256=sha(base/'registration.json'),
                  cfg=cfg, readings=keys, dependencies=dependencies, methods=list(methods))
    if live:
        engine, execution, torch = live
        eos = engine.model.generation_config.eos_token_id
        session = {**common, 'execution': execution, 'eos': eos if isinstance(eos, list) else [eos],
                   'state': state(engine, torch)}
        immutable(path/'session.json', session)
    else:
        engine, torch = None, None
        session = read(path/'session.json')
    prior = read(DEFAULT/'bf16/session.json')
    require(all(session[k] == v for k, v in common.items()) and session['state'] == EXPECTED_STATE
            and session['eos'] == prior['eos'] and
            all(session['execution'][k] == prior['execution'][k] for k in
                ('actual_revision', 'device_map', 'actual_dtype', 'attention_implementation',
                 'sdpa_backend', 'math_reduced_precision', 'bf16_gemm_reduction', 'all_parameter_dtypes')),
            'Execution or model selection drift')
    log = Journal(path, session, tokenizer, engine, torch)
    log.controller = Capture(engine)
    health = [log.health(s) for s in HEALTH[:-1]]
    cases = {}
    for i, row in enumerate(rows):
        cases[row['id']] = observe_case(log, row, i, keys, methods, model)
        if live and (i == 0 or (i+1) % 10 == 0):
            print(now(), stage, i+1, '/', len(rows), 'calls', len(log.seen), flush=True)
    health.append(log.health(HEALTH[-1]))
    require({p.relative_to(path).as_posix() for p in (path/'journal').rglob('*.json')} == log.seen,
            'Unexpected files in journal')
    require(all(sha(ROOT/f) == h for f, h in reg['sources'].items()) and read(base/'registration.json') == reg,
            'Source or registration changed during execution')
    require(log.stats['tokenizer_replayed_calls'] == log.stats['generation_calls'] == len(rows)*len(keys)+len(health),
            'Missing generations or token replays')
    out = dict(session_sha256=sha(path/'session.json'), health=health, cases=cases, stats=dict(log.stats))
    if live:
        write_new(path/'completed.json', out)
    else:
        require(read(path/'completed.json') == out, 'Journal replay differs')
        immutable(path/'audit.json', {'tokenizer_replay_ok': True, 'completed_sha256': sha(path/'completed.json')})
    print(now(), stage, 'complete' if live else 'audited', out['stats'], flush=True)


def pipeline(audit=False, base=BASE):
    from transformers import AutoTokenizer
    from contextlib import nullcontext
    reg, rows = registration(base=base)
    cfg = reg['config']
    tokenizer = AutoTokenizer.from_pretrained(str(snapshot(cfg)), use_fast=True, local_files_only=True)
    with (nullcontext(None) if audit else runtime('bf16', cfg, base)) as live:
        for stage in FILES:
            path = base/stage
            if not (path/'completed.json').exists():
                require(live is not None, 'Missing completed stage')
                run_stage(stage, reg, rows[stage], live[0].tokenizer, live, base)
            if audit:
                require((path/'audit.json').is_file() and (path/'outcome.json').is_file(), 'Missing audit/outcome')
            run_stage(stage, reg, rows[stage], tokenizer, base=base)
            result = evaluate(stage, base)
            print(stage, sha(path/'outcome.json'), result.get('winner'), flush=True)
            if stage == 'dev' and result['winner'] is None:
                require(not (base/'history').exists(), 'History may not run without a winner')
                print('No eligible candidate. Stop.', flush=True)
                break


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['seal', 'run', 'audit'])
    action = parser.parse_args().stage
    if action == 'seal':
        print(registration(create=True)[0]['created_at_utc'], sha(BASE/'registration.json'))
    else:
        pipeline(action == 'audit')
