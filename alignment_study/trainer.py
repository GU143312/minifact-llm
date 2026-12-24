"""Reproducible per-epoch checkpoints for public-fit supervision only."""
import argparse
from collections import Counter
import math
from pathlib import Path

from direct_study.boundary import bind, stamp
from retrieval_study.judge import running
from .local import engine, labeled, sample, optimize, train_epoch, SPECS, batch
from .segments import PRE, WORK
from .shared import check, read, PREP, require, sha, object_sha

FILES = ['alignment_study/' + f + '.py' for f in ('trainer', 'local', 'segments', 'shared')] + [
    'docs/ALIGNMENT_TRAIN.md']
TYPES = ('joint', 'plain')


def weights(model):
    return {k: p.detach().cpu().contiguous() for k, p in model.named_parameters() if p.requires_grad}


def restore(model, path):
    from safetensors.torch import load_file
    expect = {k for k, p in model.named_parameters() if p.requires_grad}
    state = load_file(str(path), device='cpu')
    require(set(state) == expect, 'Wrong trainable keys')
    status = model.load_state_dict(state, strict=False)
    require(not status.unexpected_keys and not set(status.missing_keys) & expect, 'Missing trained parameters')


def save_binary(path, save):
    require(not path.exists(), 'Will not overwrite a checkpoint')
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.part')
    save(temp)
    temp.rename(path)
    return sha(path)


def index(mode):
    return WORK / 'trained' / mode


def one_epoch(root, epoch, prev, payload, create=False):
    folder = root / str(epoch)
    ck = {k: sha(folder / k) for k in ['model.safetensors', 'optimizer.pt', 'statistics.json']}
    return stamp(folder / 'lock.json', dict(epoch=epoch, previous=prev, config=payload, files=ck), create)


def check_run(mode, n):
    require(mode in TYPES and 0 < n <= SPECS['epochs'], 'Bad checkpoint request')
    root = index(mode)
    conf = read(root / 'spec.json')
    require(bind(FILES) == conf['code'] and conf['mode'] == mode and conf['args'] == SPECS
            and conf['cohort'] == sha(PREP / 'news.lock.json')
            and conf['segments'] == sha(PRE / 'news_fit/index.json'), 'Training configuration drift')
    cfg = sha(root / 'spec.json')
    prev = cfg
    for k in range(1, n + 1):
        prev = one_epoch(root, k, prev, cfg)
    return prev


def command(mode, action):
    from safetensors.torch import save_file
    if action == 'verify':
        return check_run(mode, SPECS['epochs'])
    model, torch, runtime = engine()
    examples = labeled()
    opt = optimize(model, torch, SPECS['rate'])
    if action == 'smoke':
        model.eval()
        ids, mask = batch(torch, [e['data'] for e in examples[:2]])
        with torch.inference_mode():
            reference = model.net(input_ids=ids, attention_mask=mask).logits
            values = model(ids, mask)[0]
            require(torch.equal(reference, values), 'Base checkpoint logits changed')
        return runtime, train_epoch(model, torch, opt, 1, examples, mode == 'joint', 0, 20, cap=32)
    root = index(mode)
    require(action == 'train', 'Unknown action')
    batches = SPECS['micro'] * SPECS['accumulation']
    plan = []
    for epoch in range(1, SPECS['epochs'] + 1):
        rows = sample(examples, epoch)
        plan.append(dict(count=len(rows), steps=math.ceil(len(rows) / batches),
                         order=object_sha([(e['id'], e['part']) for e in rows])))
    total = sum(entry['steps'] for entry in plan)
    cfg = stamp(root / 'spec.json', dict(mode=mode, args=SPECS, code=bind(FILES), runtime=runtime,
                                        cohort=sha(PREP / 'news.lock.json'),
                                        segments=sha(PRE / 'news_fit/index.json'), schedule=plan), True)
    prev = cfg
    step = 0
    for i, entry in enumerate(plan, 1):
        path = root / str(i)
        if (path / 'lock.json').exists():
            prev = one_epoch(root, i, prev, cfg)
            restore(model, path / 'model.safetensors')
            opt.load_state_dict(torch.load(path / 'optimizer.pt', weights_only=True, map_location='cpu'))
            step += entry['steps']
            continue
        step, history = train_epoch(model, torch, opt, i, examples, mode == 'joint', step, total)
        require(step == sum(e['steps'] for e in plan[:i]) and entry['count'] == history['count'],
                'Training period changed')
        save_binary(path / 'model.safetensors', lambda file: save_file(weights(model), str(file)))
        save_binary(path / 'optimizer.pt', lambda file: torch.save(opt.state_dict(), file))
        check(path / 'statistics.json', history, True)
        prev = one_epoch(root, i, prev, cfg, True)
        print('saved', mode, i, prev, flush=True)
    return prev


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode', choices=TYPES)
    parser.add_argument('action', choices=['smoke', 'train', 'verify'])
    a = parser.parse_args()
    with running():
        print(command(a.mode, a.action))
