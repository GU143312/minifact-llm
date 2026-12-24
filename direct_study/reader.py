"""Run one-position readers on neutral packets. No answer key, no text generation."""
import argparse
from contextlib import contextmanager
from importlib.metadata import version
import os
import random
from types import SimpleNamespace

from direct_study.boundary import COHORT, FINAL, OPEN, access, bind, check_cohort, seal_run, stamp
from direct_study.common import BASE, HOME, ROOT, object_sha, put, read, require, sha
from direct_study.fetch import model_files
from direct_study.readings import (MODELS, PROMPTS, controls, encode, label_ids, measure, prompt,
                                   validate_features)
from model_format_runtime import CACHE, snapshot
from next_eval.common import checkpoint, now
from relation_study import snapshot_hashes
from runtime_sdpa_math import load, precision_context

# The old generator imports a token enforcement library only compatible with transformers 4.
# Record the same runtime flags without importing that generator in the new text-only process.
EXPECTED_STATE = dict(attention='sdpa', math=True, flash=False, efficient=False, cudnn=False,
                      math_reduction=False, gemm_reduction=True, tf32_matmul=False, tf32_cudnn=False,
                      deterministic=True)


def state(engine, torch):
    c = torch.backends.cuda
    return dict(attention=engine.model.config._attn_implementation, math=c.math_sdp_enabled(),
                flash=c.flash_sdp_enabled(), efficient=c.mem_efficient_sdp_enabled(),
                cudnn=c.cudnn_sdp_enabled(), math_reduction=c.fp16_bf16_reduction_math_sdp_allowed(),
                gemm_reduction=c.matmul.allow_bf16_reduced_precision_reduction,
                tf32_matmul=c.matmul.allow_tf32, tf32_cudnn=torch.backends.cudnn.allow_tf32,
                deterministic=torch.are_deterministic_algorithms_enabled())

FILES = ['direct_study/' + k + '.py' for k in
         ('__init__', 'common', 'boundary', 'readings', 'reader', 'fetch')]
FILES += ['direct_study/models.json', 'docs/DIRECT_COHORT.md', 'docs/DIRECT_DEVELOPMENT.md']
SPEC7 = HOME/'experiments/math_task_comparison_20261203/registration.json'


def spec_for(family):
    if family == 'q25_7':
        prev = read(SPEC7)
        return dict(config=prev['models']['7b'], snapshot=prev['snapshot_hashes']['7b'])
    return read(ROOT/'direct_study/models.json')[family]


def registration(signal, create=False):
    check_cohort()
    model = MODELS[signal]
    versions = {k: version(k) for k in ('torch', 'transformers', 'accelerate', 'tokenizers', 'numpy',
                                       'huggingface_hub', 'safetensors')}
    require(versions['transformers'] == ('4.57.6' if model == 'q25_7' else '5.27.1'),
            'Reader environment does not match the selected model')
    deps = {**read(BASE/'baseline.json')['sources'], **bind(FILES)}
    require(all(sha(ROOT/k) == v for k,v in deps.items()), 'Reader code or dependency drift')
    spec = dict(signal=signal, family=model, checkpoint=spec_for(model), packages=versions,
                system=PROMPTS[signal[0]], control=controls(), sources=deps, cohort=COHORT,
                position='first', dtype='bfloat16', seed=42, attention='sdpa_math',
                use_cache=False, text_only=True, thinking=False, generation=False)
    lock = BASE / (signal + '.json')
    stamp(lock, spec, create)
    return spec


def source(spec, verify=False):
    if spec['family'] == 'q25_7':
        cfg = spec['checkpoint']['config']
        if verify:
            require(snapshot_hashes(CACHE, cfg) == spec['checkpoint']['snapshot'], '7B weights changed')
        return snapshot(cfg)
    rec = spec['checkpoint']
    if verify:
        return model_files(rec)
    return HOME/'hf-cache'/('models--' + rec['repo_id'].replace('/', '--'))/'snapshots'/rec['revision']


def load_tokenizer(spec):
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(str(source(spec)), local_files_only=True, use_fast=True)


@contextmanager
def launch(spec):
    os.environ['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
    path = source(spec, verify=True)
    if spec['family'] == 'q25_7':
        with load(spec['checkpoint']['config'], BASE/'runtime/Q7/offload') as live:
            yield live
        return
    from transformers import AutoConfig, Qwen3_5ForCausalLM
    import torch
    random.seed(42)
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    cfg = AutoConfig.from_pretrained(str(path), local_files_only=True).text_config
    tok = load_tokenizer(spec)
    model = Qwen3_5ForCausalLM.from_pretrained(
        str(path), config=cfg, use_kernels=False, local_files_only=True,
        dtype=torch.bfloat16, attn_implementation='sdpa', device_map='auto',
        max_memory={0: '4800MiB', 'cpu': '20GiB'}).eval()
    require(str(model.config._name_or_path) == str(path)
            and str(model.dtype) == 'torch.bfloat16' and {p.dtype for p in model.parameters()} == {torch.bfloat16}
            and model.get_input_embeddings().weight.device.type == 'cuda', 'Unexpected model placement')
    execution = dict(actual_dtype=str(model.dtype), actual_revision=path.name, use_kernels=False,
                     actual_family=type(model).__name__, parameter_count=sum(p.numel() for p in model.parameters()),
                     device_map={k: str(v) for k,v in model.hf_device_map.items()},
                     gpu=torch.cuda.get_device_name(0), torch_cuda=torch.version.cuda)
    with precision_context():
        yield SimpleNamespace(model=model, tokenizer=tok), execution, torch


def journal(stage, spec, tokenizer, live=None):
    signal, family = spec['signal'], spec['family']
    dep, rows = access(stage, signal)
    folder = BASE/stage/signal
    common = dict(signal=signal, stage=stage, registration=sha(BASE/(signal+'.json')), **dep,
                  label_ids=label_ids(tokenizer), state=EXPECTED_STATE)
    if live:
        engine, execution, torch = live
        require(state(engine, torch) == EXPECTED_STATE, 'Inconsistent precision state')
        put(folder/'session.json', dict(**common, execution=execution, hidden_size=engine.model.config.hidden_size))
    session = read(folder/'session.json')
    ex = session['execution']
    require(all(session[k] == v for k,v in common.items()) and ex['actual_revision'] == source(spec).name
            and ex['actual_dtype'] == 'torch.bfloat16', 'Unmatched reader session')
    rows_out, health = {}, []
    checks = controls()
    for i, row in enumerate([*checks[:-1], *rows, checks[-1]]):
        sid = row['id']
        msg = prompt(row, signal)
        ids = encode(tokenizer, msg, family)
        path = folder/'journal'/(sid + '.json')
        expected = dict(sid=sid, session=object_sha(session), messages_sha256=object_sha(msg),
                        input_ids=ids, input_sha256=object_sha(row))
        if not path.exists():
            require(live is not None, 'Missing reader record')
            value = measure(engine, torch, ids, session)
            require(state(engine, torch) == EXPECTED_STATE, 'Precision changed')
            path.parent.mkdir(parents=True, exist_ok=True)
            checkpoint(path, dict(**expected, **value, utc=now()))
        rec = read(path)
        require(all(rec[k] == v for k,v in expected.items()), 'Reader ID or prompt mismatch')
        validate_features(rec, session)
        brief = {k:rec[k] for k in ('lp', 'top_id', 'top_lp', 'seconds', 'peak_bytes', 'messages_sha256')}
        brief.update(tokens=len(ids), record=sha(path))
        if sid.startswith('CHECK-'):
            health.append({**brief, 'vector': object_sha(rec['hidden_f32'])})
            if len(health) < 3:
                want = ('TRUE', 'FALSE')[len(health)-1]
                require(max(rec['lp'], key=rec['lp'].get) == want, 'Synthetic control failed ' + sid)
        else:
            rows_out[sid] = brief
            if live and (len(rows_out) == 1 or len(rows_out) % 50 == 0):
                print(now(), stage, signal, len(rows_out), '/', len(rows), flush=True)
    require(all(health[0][k] == health[-1][k] for k in ('lp', 'vector', 'messages_sha256', 'top_id'))
            and {p.stem for p in (folder/'journal').glob('*.json')} ==
            set(rows_out) | {c['id'] for c in checks}, 'Reader repeat or completeness failure')
    require(registration(signal) == spec, 'Registration changed')
    out = dict(session=sha(folder/'session.json'), cases=rows_out, controls=health)
    if live:
        seal_run(folder, out)
    else:
        require(read(folder/'records.json') == out, 'Reader replay failed')
        stamp(folder/'sealed.json', dict(records=sha(folder/'records.json'), session=sha(folder/'session.json')))
        put(folder/'audit.json', dict(replayed=True, sealed=sha(folder/'sealed.json')))
        print(now(), stage, signal, 'input and feature replay OK', len(rows), flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('open', 'final', 'audit', 'audit-open', 'register'))
    parser.add_argument('signals', nargs='+', choices=tuple(MODELS))
    args = parser.parse_args()
    require(len({MODELS[s] for s in args.signals}) == 1, 'One set of weights per invocation')
    stages = OPEN if args.mode in ('open', 'audit-open', 'register') else FINAL
    specs, todo = [], []
    for s in args.signals:
        spec = registration(s, args.mode in ('open', 'register'))
        specs.append(spec)
        for st in stages:
            access(st, s)
            if not (BASE/st/s/'sealed.json').exists():
                todo.append((st,spec))
    if args.mode == 'register':
        return
    if todo and args.mode in ('open', 'final'):
        with launch(specs[0]) as live:
            for stage,spec in todo:
                journal(stage, spec, live[0].tokenizer, live)
    tok = load_tokenizer(specs[0])
    for spec in specs:
        for stage in stages:
            journal(stage, spec, tok)


if __name__ == '__main__':
    main()
