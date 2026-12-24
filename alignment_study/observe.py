"""Frozen and adapted segment-level inference, separate from annotations or calibration."""
from argparse import ArgumentParser
from pathlib import Path
import time

from direct_study.boundary import bind, stamp
from retrieval_study.judge import running
from .local import SPECS, batch, engine
from .segments import WORK, PRE, load
from .shared import ROOT, read, require, check, sha, object_sha
from .trainer import index, check_run, restore

LOGS = WORK / 'readings'
FILES = ['alignment_study/' + p + '.py' for p in
         ('shared', 'local', 'segments', 'trainer', 'observe')]
BATCH = 4
MODELS = ['frozen'] + [m + str(n) for m in ('joint', 'plain') for n in range(1, SPECS['epochs'] + 1)]


def summarize(part, scores, tags):
    candidates = []
    if tags is not None:
        for kind in (0, 2):
            probs = [r[kind] for r in tags]
            i = max(range(len(probs)), key=probs.__getitem__)
            a, b = i, i
            # Show the highest token and a contiguous context above half of its peak probability.
            while a and probs[a - 1] >= .5 * probs[i]:
                a -= 1
            while b + 1 < len(probs) and probs[b + 1] >= .5 * probs[i]:
                b += 1
            candidates.append(dict(top=part['offsets'][i], score=probs[i],
                                   span=[part['offsets'][a][0], part['offsets'][b][1]]))
    return dict(interval=[part['lo'], part['hi']], p=scores, tokens=candidates)


def evaluate(model, torch, docs, with_tags):
    results = [dict(id=item['id'], predictions=[]) for item in docs]
    parts = [(i, part) for i, item in enumerate(docs) for part in item['parts']]
    model.eval()
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    with torch.inference_mode():
        for start in range(0, len(parts), BATCH):
            subset = parts[start:start + BATCH]
            ids, mask = batch(torch, [p for _, p in subset])
            with torch.autocast('cuda', dtype=torch.bfloat16):
                scores, tokens = model(ids, mask)
            probs = scores.float().softmax(-1).cpu().tolist()
            local = tokens.float().softmax(-1).cpu() if with_tags else None
            for k, (i, part) in enumerate(subset):
                require(abs(sum(probs[k]) - 1) < 1e-5, 'Invalid segment reading')
                tags = local[k, part['start']:len(part['ids'])-1].tolist() if with_tags else None
                if tags is not None:
                    require(len(tags) == len(part['offsets']) and all(abs(sum(t) - 1) < 1e-5 for t in tags),
                            'Invalid token reading')
                results[i]['predictions'].append(summarize(part, probs[k], tags))
            if not (start + BATCH) % 1000:
                print(start + BATCH, '/', len(parts), flush=True)
    return results, dict(seconds=time.perf_counter()-started, peak_bytes=torch.cuda.max_memory_allocated(),
                         statements=len(results), segments=len(parts))


def marker(name, phase, runtime=None):
    require(name in MODELS, 'Unregistered candidate')
    signature = 'pretrained' if name == 'frozen' else check_run(name[:-1], int(name[-1]))
    if phase != 'news_dev':
        file = WORK / 'choice.json'
        require(file.exists() and name in read(file)['run'] and read(file)['sources'] == bind(read(file)['sources']),
                'Freeze the candidate before running held-out or external packets')
        selection = sha(file)
    else:
        selection = None
    return dict(files=bind(FILES), model=name, phase=phase, trained=signature,
                plan=selection, batch_size=BATCH, segments=sha(PRE / phase / 'index.json'))


def verify(phase, name):
    root = LOGS / phase / name
    spec = read(root / 'lock.json')
    require(spec['protocol'] == marker(name, phase) and
            spec['predictions'] == sha(root / 'results.json'), 'Invalid predictions')
    return read(root / 'results.json')


def run(phase, names):
    docs = load(phase)
    model, torch, runtime = engine()
    for name in names:
        dest = LOGS / phase / name
        if (dest / 'lock.json').exists():
            verify(phase, name)
            print('verified', phase, name, flush=True)
            continue
        plan = marker(name, phase)
        if name != 'frozen':
            restore(model, index(name[:-1]) / name[-1] / 'model.safetensors')
        else:
            require(names[0] == name, 'Frozen reference must use original weights')
        values, stats = evaluate(model, torch, docs, name.startswith('joint'))
        digest = check(dest / 'results.json', values, True)
        print(phase, name, stamp(dest / 'lock.json', dict(protocol=plan, runtime=runtime, predictions=digest,
                                                           cost=stats), True), stats, flush=True)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('phase')
    cli.add_argument('models', nargs='+', choices=MODELS)
    args = cli.parse_args()
    with running():
        run(args.phase, args.models)
