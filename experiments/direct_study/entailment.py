"""A frozen discriminative reader. Score the joint packet and its original evidence units."""
import argparse
from importlib.metadata import version
import math

from direct_study.boundary import COHORT, FINAL, OPEN, access, bind, check_cohort, seal_run, stamp
from direct_study.common import BASE, QUESTION, ROOT, object_sha, put, read, require, sha
from direct_study.readings import controls
from grounded_validation import nli
from next_eval.common import checkpoint, now

SIGNAL = 'NLI'
LOCK = BASE/'NLI.json'
FILES = ['direct_study/' + k + '.py' for k in
         ('__init__', 'common', 'boundary', 'readings', 'entailment')]
FILES += ['direct_study/models.json', 'docs/DIRECT_COHORT.md', 'docs/DIRECT_DEVELOPMENT.md', 'grounded_validation/nli.py',
          'scripts/prepare_nli_models.py']


def pairs(row):
    # Full individual answers and full QA pairs. Do not insert a made-up question into an NLI premise.
    units = [e['answer'] if e['question'] == QUESTION else e['question'] + ' ' + e['answer']
             for e in row['evidence']]
    return [(s, row['text']) for s in dict.fromkeys(['\n'.join(units), *units])]


def register(create):
    check_cohort()
    model = read(ROOT/'direct_study/models.json')['nli']
    require(model == nli.manifest('large') and version('transformers') == '4.57.6', 'NLI environment')
    spec = dict(signal=SIGNAL, model=model, sources=bind(FILES), max_tokens=512, truncation=False,
                description='joint plus each evidence item; raw statement as hypothesis',
                packages={p:version(p) for p in ('torch','transformers','tokenizers','numpy')},
                dtype='float32', cohort=COHORT)
    return stamp(LOCK, spec, create)


def features(raw):
    probs = []
    for t in raw:
        if t['model_forward_executed']:
            d = dict(zip(t['label_names'], t['uncalibrated_class_probabilities']))
            probs.append([d[k] for k in ('entailment', 'contradiction', 'neutral')])
        else:
            probs.append(None)
    valid = [v for v in probs if v is not None]
    neutral = [0., 0., 1.]
    joint = probs[0] or neutral
    parts = [v for v in probs[1:] if v is not None] or valid or [neutral]
    return dict(joint=joint, maximum=list(map(max, zip(*parts))),
                mean=[math.fsum(p)/len(parts) for p in zip(*parts)],
                missing_joint=probs[0] is None, unavailable=not valid,
                deferred=len(probs)-len(valid), calls=len(valid),
                seconds=math.fsum(t['elapsed_seconds'] for t in raw),
                peak_bytes=max(t.get('peak_cuda_allocated_bytes', 0) for t in raw),
                tokens=sum(t['input_token_count'] for t in raw if t['model_forward_executed']))


def collect(stage, tokenizer, backend=None):
    dep, rows = access(stage, SIGNAL)
    folder = BASE/stage/SIGNAL
    common = dict(stage=stage, registration=register(False), **dep)
    if backend:
        put(folder/'session.json', dict(**common, execution=backend.execution))
    session = read(folder/'session.json')
    require(all(session[k] == v for k,v in common.items()) and
            session['execution']['actual_revision'] == nli.manifest('large')['revision']
            and session['execution']['actual_dtype'] == 'torch.float32', 'NLI session')
    health, out = [], {}
    tests = controls()
    for row in [*tests[:-1], *rows, tests[-1]]:
        sid = row['id']
        path = folder/'journal'/(sid + '.json')
        expected = dict(sid=sid, session=object_sha(session), row=object_sha(row))
        inputs = pairs(row)
        if not path.exists():
            require(backend is not None, 'Missing NLI entry')
            path.parent.mkdir(exist_ok=True, parents=True)
            checkpoint(path, dict(**expected, outputs=[backend.predict(*pair) for pair in inputs], utc=now()))
        rec = read(path)
        require(all(rec[k] == v for k,v in expected.items()) and len(inputs) == len(rec['outputs']), 'NLI join')
        for val, pair in zip(rec['outputs'], inputs):
            nli.audit_prediction(val, tokenizer, *pair, nli.EXPECTED_LABELS['large'])
        info = features(rec['outputs'])
        if sid.startswith('CHECK-'):
            health.append(info['joint'])
        else:
            out[sid] = {**info, 'record': sha(path)}
            if backend and (len(out)==1 or len(out)%100==0):
                print(now(), stage, SIGNAL, len(out), '/', len(rows), flush=True)
    require(health[0] == health[2] and all(max(x) == x[j] for j,x in enumerate(health[:2]))
            and {p.stem for p in (folder/'journal').glob('*.json')} ==
            set(out) | {r['id'] for r in tests}, 'Missing NLI rows or failed control')
    require(register(False) == common['registration'], 'NLI settings changed')
    value = dict(session=sha(folder/'session.json'), cases=out, controls=health)
    if backend:
        seal_run(folder, value)
    else:
        require(read(folder/'records.json') == value, 'NLI replay failed')
        stamp(folder/'sealed.json', dict(records=sha(folder/'records.json'), session=sha(folder/'session.json')))
        put(folder/'audit.json', dict(replayed=True, sealed=sha(folder/'sealed.json')))
        print(now(), stage, SIGNAL, 'token and score replay OK', len(rows), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=('open', 'final', 'audit-open', 'audit'))
    mode = parser.parse_args().mode
    register(mode == 'open')
    stages = OPEN if mode in ('open', 'audit-open') else FINAL
    for stage in stages:
        access(stage, SIGNAL)
    todo = [s for s in stages if not (BASE/s/SIGNAL/'sealed.json').exists()]
    if todo and mode in ('open', 'final'):
        live = nli.NliBackend('large')
        for stage in todo:
            collect(stage, live.tokenizer, live)
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(str(nli.snapshot('large')), local_files_only=True, use_fast=True)
    for stage in stages:
        collect(stage, tok)
