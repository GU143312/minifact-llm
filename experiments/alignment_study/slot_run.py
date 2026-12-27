"""Read the original and the new numeric questions before joining results to any keys."""
import argparse
import math

from direct_study.boundary import bind, stamp
from direct_study.reader import encode, launch, spec_for, state, EXPECTED_STATE
from next_eval.common import now
from retrieval_study.judge import running
from . import interpret, slot_reader
from .shared import RUN, PREP, order, inputs, object_sha, check, require, read, sha
from .catalog import catalog

DIR = RUN / 'slots'
LOCKED = interpret.CODE + ['alignment_study/slot_reader.py', 'alignment_study/slot_run.py',
                           'docs/ALIGNMENT_SLOTS.md']
MODEL = 'q35_4'
TESTS = [
    ('In 2021, Grand Lake reported 528 live births.', 'A'),
    ('Grand Lake recorded 39 deaths among minors in 2023.', 'X'),
    ('In 2020, the death rate for Grand Lake was 7.1 per thousand inhabitants.', 'D'),
    ('Grand Lake recorded 16 more live births in 2023 than in 2020.', 'I'),
    ('Compared with 2021, Grand Lake had 50 more deaths in 2023.', 'L'),
]
PROBES = [text for text, _ in TESTS]
DIRECTORY = {'CHECK': 'Grand Lake'}


def protocol(create=False):
    return stamp(DIR / 'design.json', dict(sources=bind(LOCKED), original=sha(PREP / 'wording.lock.json'),
                                          model=spec_for(MODEL)['revision']), create)


def instances():
    a, b = [{d['text'] for d in inputs(phase)} for phase in ('wording_test', 'slots_test')]
    require(len(a) == 864 and len(b) == 432 and not a & b and not set(PROBES) & (a | b), 'Reused prompt')
    return [(q, 'control') for q in PROBES] + [
        (q, 'new' if q in b else 'old') for q in sorted(a | b, key=lambda q: order('slot', q))
    ] + [(PROBES[0], 'control')]


def readings(text, cohort):
    names = DIRECTORY if cohort == 'control' else catalog().names
    prompts = slot_reader.questions(text, names)
    if cohort != 'old':
        prompts.append((interpret.question(text), interpret.SYMBOLS))
    return prompts


def compute(stream, token):
    folder = DIR / 'journal'
    remaining = [i for i in range(len(stream)) if not (folder / f'{i:04d}.json').exists()]
    if not remaining:
        return
    require(not (DIR / 'predictions.lock.json').exists(), 'Cannot change a forecast')
    with running(), launch(dict(family=MODEL, checkpoint=spec_for(MODEL))) as (engine, _, torch):
        tok = engine.tokenizer
        require(state(engine, torch) == EXPECTED_STATE, 'Configuration mismatch')
        ids = {k: tok.encode(k, add_special_tokens=False) for k in interpret.SYMBOLS}
        require(all(len(v) == 1 for v in ids.values()) and
                len(set(i[0] for i in ids.values())) == len(ids), 'Bad action ids')
        initial = [i for i in range(len(PROBES)) if i not in remaining]
        for i in initial + remaining:
            text, cohort = stream[i]
            scores, duration, peak = [], 0., 0
            file = folder / f'{i:04d}.json'
            for msg, symbols in readings(text, cohort):
                values, seconds, memory = interpret.action_logits(
                    engine, torch, encode(tok, msg, MODEL), [ids[k][0] for k in symbols])
                scores.append(values)
                duration += seconds
                peak = max(peak, memory)
            if i in initial:
                require(read(file)['scores'] == scores, 'Control changed')
                continue
            check(file, dict(token=token, target=object_sha(stream[i]), scores=scores, seconds=duration,
                             peak=peak, utc=now()), True)
            if i == 4 or (i-4) % 50 == 0 or i+1 == len(stream):
                print(now(), 'slots', i+1, '/', len(stream), flush=True)


def forecast(create=False):
    stream = instances()
    old_lock = DIR / 'inputs.json'
    token = stamp(old_lock, dict(protocol=protocol(), items=object_sha(stream),
                                  sample=sha(PREP / 'slots.lock.json')), create)
    if create:
        compute(stream, token)
    results, controls, hashes, seconds = {}, [], [], []
    folder = DIR / 'journal'
    require(len(list(folder.glob('*.json'))) == len(stream), 'Unexpected measurement count')
    calls = 0
    ties = 0
    for i, (text, cohort) in enumerate(stream):
        file = folder / f'{i:04d}.json'
        r = read(file)
        s = r['scores']
        reference = readings(text, cohort)
        require(r['token'] == token and r['target'] == object_sha(stream[i]) and 0 < r['seconds'] < 1800 and
                len(s) == len(reference) and all(
                    len(v) == len(letters) and all(math.isfinite(x) and x <= 1e-5 for x in v)
                    and 0 < math.fsum(math.exp(x) for x in v) <= 1.00005
                    for v, (_, letters) in zip(s, reference, strict=True)), 'Bad slot reading')
        hashes.append(sha(file))
        names = DIRECTORY if cohort == 'control' else catalog().names
        row = slot_reader.convert(text, s[:6], names, s[6] if len(s) == 7 else None)
        if cohort == 'control':
            controls.append((s, {m: x['choice'] for m, x in row.items()}))
        else:
            results[object_sha(text)] = row
            seconds.append(r['seconds'])
            calls += len(s)
            ties += any(slot_reader.resolve(s[k:k+2], 'split') is None for k in (0, 2, 4))
    require(controls[0] == controls[-1] and len(results) == 1296, 'Mixed control or unexpected size')
    saved = check(DIR / 'predictions.json', results, create)
    return stamp(DIR / 'predictions.lock.json',
                 dict(protocol=token, digest=object_sha(hashes), predictions=saved,
                      controls=[y for _, y in controls], targets=[x for _, x in TESTS],
                      n=len(results), ties=ties, calls=calls, seconds=math.fsum(seconds)), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('mode', choices=['design', 'forecast'])
    cli.add_argument('--create', action='store_true')
    args = cli.parse_args()
    print(args.mode, (forecast if args.mode == 'forecast' else protocol)(args.create))
