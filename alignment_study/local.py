"""Paired NLI adaptation for claim-level conflict and region-level localization."""
from collections import Counter
from importlib.metadata import version
import os
import random
import time

from grounded_validation.nli import snapshot, manifest
from .segments import load, VERSIONS
from .shared import F, T, U, SEED, require, key, order

CLASS = (F, T, U)  # Keep the public checkpoint's native label order.
SPECS = dict(seed=SEED, micro=2, accumulation=8, epochs=4, rate=1.5e-5,
             head_rate=1e-4, wd=.01, warmup=.08, negative_stride=4,
             sentence_weights=[2., 1., 1.5], token_weights=[9., 1., 7.], token_ratio=.65,
             precision='FP32 parameters and AdamW, bfloat16 autocast', max_length=512, clip=1.)


def seed(torch, n):
    random.seed(n)
    torch.manual_seed(n)
    torch.cuda.manual_seed_all(n)


def engine():
    os.environ['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
    import torch
    from transformers import AutoModelForSequenceClassification
    from scripts.prepare_nli_models import verify
    spec = manifest('base')
    require(spec['revision'] == VERSIONS['base'], 'Unexpected NLI revision')
    verify(snapshot('base'), spec)
    require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(), 'CUDA BF16 required')
    torch.cuda.set_device(0)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    seed(torch, SEED)
    clf = AutoModelForSequenceClassification.from_pretrained(str(snapshot('base')),
        dtype=torch.float32, local_files_only=True, trust_remote_code=False, attn_implementation='eager')
    require([clf.config.id2label[i].lower() for i in range(3)] ==
            ['contradiction', 'entailment', 'neutral'], 'Unexpected label order')

    class Verifier(torch.nn.Module):
        def __init__(self, net):
            super().__init__()
            self.net = net
            self.net.deberta.embeddings.requires_grad_(False)
            self.tag = torch.nn.Sequential(torch.nn.Dropout(.1), torch.nn.Linear(net.config.hidden_size, 3))

        def forward(self, ids, mask):
            hidden = self.net.deberta(input_ids=ids, attention_mask=mask, return_dict=True).last_hidden_state
            pooled = self.net.dropout(self.net.pooler(hidden))
            return self.net.classifier(pooled), self.tag(hidden)

    model = Verifier(clf).to('cuda')
    record = dict(versions={k: version(k) for k in ('torch', 'transformers', 'tokenizers', 'safetensors')},
                  cuda=torch.version.cuda, device=torch.cuda.get_device_name(), revision=spec['revision'],
                  architecture=clf.config.model_type, pretrained=spec['repo_id'],
                  trained_params=sum(p.numel() for p in model.parameters() if p.requires_grad),
                  total=sum(p.numel() for p in model.parameters()))
    return model, torch, record


def intersect(lo, hi, spans):
    codes = {s['kind'] for s in spans if max(lo, s['lo']) < min(hi, s['hi'])}
    return 0 if F in codes else 2 if U in codes else 1


def labeled():
    """Only called for fit. A repeated input must have the same training targets."""
    gold = {}
    for row in key('news_fit')['rows']:
        spans = row['spans']
        require(gold.setdefault(row['doc'], spans) == spans, 'Conflicting supervision')
    examples = []
    for item in load('news_fit'):
        spans = gold[item['id']]
        for j, part in enumerate(item['parts']):
            label = intersect(part['lo'], part['hi'], spans)
            token = [intersect(a, b, spans) for a, b in part['offsets']]
            examples.append(dict(id=item['id'], part=j, data=part, y=label, tags=token))
    return examples


def sample(examples, epoch):
    # Cycle through supported segments instead of training on a large set of near-identical negatives.
    size = SPECS['negative_stride']
    rows = [e for e in examples if e['y'] != 1 or
            (int(order('sample', e['id'], e['part'])[:8], 16) + epoch) % size == 0]
    random.Random(SEED + epoch).shuffle(rows)
    return rows


def batch(torch, parts):
    w = ((max(len(p['ids']) for p in parts) + 7) // 8) * 8
    require(0 < w <= 512, 'Unexpected model width')
    ids = torch.tensor([x['ids'] + [0] * (w - len(x['ids'])) for x in parts],
                       dtype=torch.long, device='cuda')
    return ids, ids.ne(0).long()


def optimize(model, torch, lr):
    groups = []
    for tags in [False, True]:
        for use_decay in [False, True]:
            params = [p for k, p in model.named_parameters() if p.requires_grad and
                      (k.startswith('tag.') == tags) and (use_decay == (p.ndim > 1))]
            if params:
                groups.append(dict(params=params, origin=SPECS['head_rate'] if tags else lr,
                                   weight_decay=SPECS['wd'] if use_decay else 0.))
    return torch.optim.AdamW(groups, lr=lr, foreach=False, fused=True)


def objective(model, torch, rows, multitask):
    import torch.nn.functional as nn
    ids, mask = batch(torch, [e['data'] for e in rows])
    with torch.autocast('cuda', dtype=torch.bfloat16):
        scores, logits = model(ids, mask)
    y = torch.tensor([e['y'] for e in rows], device='cuda')
    weights = torch.tensor(SPECS['sentence_weights'], device='cuda')
    loss = nn.cross_entropy(scores.float(), y, weight=weights, reduction='sum') / len(rows)
    if not multitask:
        return loss
    tag = torch.tensor([[-100] * e['data']['start'] + e['tags'] +
                        [-100] * (ids.size(1) - e['data']['start'] - len(e['tags'])) for e in rows], device='cuda')
    active = tag != -100
    weights = torch.tensor(SPECS['token_weights'], device='cuda')
    tagging = nn.cross_entropy(logits.float()[active], tag[active], weight=weights)
    return loss + SPECS['token_ratio'] * tagging


def train_epoch(model, torch, opt, epoch, examples, multitask, step, total, cap=None):
    rows = sample(examples, epoch)
    if cap is not None:
        rows = rows[:cap]
    micro = SPECS['micro']
    chunk = micro * SPECS['accumulation']
    seed(torch, SEED + epoch)
    torch.cuda.reset_peak_memory_stats()
    model.train()
    sums = 0.
    started = time.perf_counter()
    for start in range(0, len(rows), chunk):
        if step < total * SPECS['warmup']:
            factor = (step + 1) / max(1., total * SPECS['warmup'])
        else:
            factor = max(.05, (total - step) / (total * (1. - SPECS['warmup'])))
        for group in opt.param_groups:
            group['lr'] = group['origin'] * factor
        step += 1
        opt.zero_grad(set_to_none=True)
        subset = rows[start:start + chunk]
        losses = []
        for j in range(0, len(subset), micro):
            items = subset[j:j + micro]
            loss = objective(model, torch, items, multitask) * (len(items) / len(subset))
            loss.backward()
            losses.append(loss.detach())
        torch.nn.utils.clip_grad_norm_(model.parameters(), SPECS['clip'], error_if_nonfinite=True)
        opt.step()
        sums += sum(losses).item() * len(subset)
        if not step % 50 or start + chunk >= len(rows):
            print('epoch', epoch, step, '/', total, round(sums / (start + len(subset)), 4),
                  'peak MB', torch.cuda.max_memory_allocated() // 1000000, flush=True)
    elapsed = time.perf_counter() - started
    return step, dict(seconds=elapsed, average_loss=sums / len(rows), count=len(rows),
                      labels=[int(Counter(e['y'] for e in rows)[k]) for k in range(3)],
                      peak_bytes=torch.cuda.max_memory_allocated())
