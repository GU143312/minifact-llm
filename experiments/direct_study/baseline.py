"""Rerun the exact D generator, then retokenize every request without loading weights."""
import argparse
from importlib.metadata import version

from accuracy_study.run import Capture, LABEL_IDS, observe_case
from accuracy_study.trial import BASE as PRIOR
from direct_study.boundary import COHORT, FINAL, OPEN, access, bind, check_cohort, seal_run, stamp
from direct_study.common import BASE, ROOT, put, read, require, sha
from mechanism_study.run import HEALTH, Journal, runtime
from model_format_runtime import CACHE, snapshot
from next_eval.backend import JUDGE
from next_eval.common import now
from relation_study import snapshot_hashes
from scripts.math_task_run import EXPECTED_STATE, state

FILES = ['direct_study/' + k + '.py' for k in ('__init__', 'common', 'boundary', 'baseline')]
FILES += ['docs/DIRECT_COHORT.md']
LOCK = BASE/'baseline.json'


def registration(create=False):
    check_cohort()
    before = read(PRIOR/'registration.json')
    cfg = before['config']
    deps = {**before['sources'], **bind(FILES)}
    require(all(sha(ROOT/f) == h for f,h in deps.items()) and before['prompts']['D'] == JUDGE
            and all(version(k) == v for k,v in before['packages'].items()), 'D or environment differs')
    spec = dict(schema=1, cohort=COHORT, sources=deps, prior=sha(PRIOR/'registration.json'),
                model=cfg, snapshot=before['snapshot'], packages=before['packages'], system=JUDGE,
                labels=LABEL_IDS, execution_sha256=sha(PRIOR/'fit/session.json'))
    stamp(LOCK, spec, create)
    return spec


def collect(stage, tokenizer, live=None):
    dep, rows = access(stage, 'D')
    p = BASE/stage/'D'
    cfg = read(LOCK)['model']
    prev = read(PRIOR/'fit/session.json')
    common = dict(mode='bf16', stage=stage, cfg=cfg, registration=sha(LOCK), **dep)
    for k, token in LABEL_IDS.items():
        require(tokenizer.encode(k, add_special_tokens=False) == [token], 'D token changed')
    if live:
        engine, execution, torch = live
        eos = engine.model.generation_config.eos_token_id
        put(p/'session.json', dict(**common, state=state(engine, torch), execution=execution,
                                   eos=eos if isinstance(eos, list) else [eos]))
    else:
        engine, torch = None, None
    session = read(p/'session.json')
    require(all(session[k] == v for k,v in common.items()) and session['state'] == EXPECTED_STATE
            and session['eos'] == prev['eos'] and all(session['execution'][k] == prev['execution'][k]
            for k in ('device_map', 'actual_revision', 'actual_dtype', 'attention_implementation',
                      'sdpa_backend', 'math_reduced_precision', 'bf16_gemm_reduction', 'all_parameter_dtypes')),
            'D runtime changed')
    log = Journal(p, session, tokenizer, engine, torch)
    log.controller = Capture(engine)
    controls = [log.health(test) for test in HEALTH[:-1]]
    cases = {}
    for i, row in enumerate(rows):
        cases[row['id']] = observe_case(log, row, i, ['D'], ['D'], None)
        if live and (i == 0 or (i+1) % 50 == 0):
            print(now(), stage, 'D', i+1, '/', len(rows), flush=True)
    controls.append(log.health(HEALTH[-1]))
    require(log.stats['tokenizer_replayed_calls'] == log.stats['generation_calls'] ==
            len(log.seen) == len(rows) + len(controls) and
            {x.relative_to(p).as_posix() for x in (p/'journal').rglob('*.json')} == log.seen,
            'Missing or extra D calls')
    registration()
    out = dict(session=sha(p/'session.json'), cases=cases, controls=controls, stats=dict(log.stats))
    if live:
        seal_run(p, out)
    else:
        require(out == read(p/'records.json'), 'Independent D replay failed')
        stamp(p/'sealed.json', dict(records=sha(p/'records.json'), session=sha(p/'session.json')))
        put(p/'audit.json', dict(replayed=True, sealed=sha(p/'sealed.json')))
        print(now(), stage, 'D replay OK', len(cases), flush=True)


def main():
    from transformers import AutoTokenizer
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('open', 'final', 'audit', 'audit-open'))
    opts = parser.parse_args()
    reg = registration(opts.mode == 'open')
    cfg = reg['model']
    stages = OPEN if opts.mode in ('open', 'audit-open') else FINAL
    for stage in stages:
        access(stage, 'D')
    if opts.mode in ('open', 'final'):
        require(snapshot_hashes(CACHE, cfg) == reg['snapshot'], 'D weights changed')
        remaining = [s for s in stages if not (BASE/s/'D/sealed.json').exists()]
        if remaining:
            with runtime('bf16', cfg, BASE/'runtime/D') as live:
                for stage in remaining:
                    collect(stage, live[0].tokenizer, live)
    tok = AutoTokenizer.from_pretrained(str(snapshot(cfg)), use_fast=True, local_files_only=True)
    for stage in stages:
        collect(stage, tok)


if __name__ == '__main__':
    main()
