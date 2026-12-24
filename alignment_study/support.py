"""Evidence support from a pinned, offline MiniCheck FT5. Labels, sibling summaries and IDs stay out."""
import argparse
from functools import lru_cache
import math
import os
import time

from direct_study.boundary import bind, stamp
from direct_study.common import HOME
from next_eval.common import now
from retrieval_study.judge import running
from .edits import PHASE, WORD
from .segments import PRE, load
from .shared import (F, T, U, PREP, RUN, SEED, inputs, key, object_sha, require, sha, check, read)

DEST = RUN/'support'
PHASES = (PHASE, 'news_test', 'news_reserve', 'focus_test', 'claims_test')
SOURCE = 'lytang/MiniCheck-Flan-T5-Large'
REVISION = '96eafd01cee2d16cf81aaa2fb226b14f422a37b3'
SNAPSHOT = HOME/'hf-cache'/('models--'+SOURCE.replace('/', '--'))/'snapshots'/REVISION
DIGESTS = {
    'added_tokens.json': '4b1c1345a66fdd00264819c5adfc3142debfbd3b03767a04f95a39ac2277ca21',
    'config.json': 'd8e91aa8739d845d2572fa8db9cb6523d06208c14fedb8f7623f49283a305653',
    'generation_config.json': '3c4ec6a75c47200afbecd413ee6719007f701821d07b6c11a6c30237d3f9c854',
    'special_tokens_map.json': '47389dd56434a0d7d32f736ba34e895b331461980af760e955b62d5c39912626',
    'spiece.model': 'd60acb128cf7b7f2536e8f38a5b18a05535c9e14c7a355904270e15b0945ea86',
    'tokenizer.json': 'ece24e1e7d9b5a26f4e68a9519b6ea1451474811b52a9da419c9145f1f458fc0',
    'tokenizer_config.json': '284a01dc7b81f159449b96cd0d8814f6da64bbdb59833fe3b8398ea36a860550',
    'pytorch_model.bin': '41291881e13c6235ed47149cec903bee9493e45d9d7325587a9fa2e266c526c0'}
MAX_TOKENS = 2048
CODES = (3, 209)
LIMITS = ((512, 8), (1024, 4), (1536, 2), (2048, 1))
FILES = ['alignment_study/'+p+'.py' for p in ('shared','edits','segments','support','select','observe')] + [
    'docs/ALIGNMENT_SUPPORT.md', 'retrieval_study/judge.py']
CONTROLS = ('Rome is the capital of Italy.', 'Paris is the capital of Italy.', 'Rome has two million people.')


def decide(support, scores, separate=True):
    """A low support score alone never establishes a contradiction."""
    require(support and len(support) == len(scores), 'Need the same sentence on each channel')
    flag = conflict_found = False
    for value, (conflict, match, unknown) in zip(support, scores):
        require(0 <= value <= 1 and min(conflict, match, unknown) >= 0 and
                abs(conflict+match+unknown-1) < 1e-5, 'Out-of-range scores')
        if value < .5:
            flag = True
            if conflict >= .15 and (not separate or conflict >= unknown):
                conflict_found = True
    return F if conflict_found else U if flag else T


def leave_out(text):
    for m in WORD.finditer(text):
        left, right = text[:m.start()], text[m.end():]
        if left.endswith(' ') and right.startswith(' '):
            right = right[1:]
        yield (left + right).strip()


@lru_cache(maxsize=1)
def tokenizer():
    from transformers import AutoTokenizer
    for n, digest in DIGESTS.items():
        require(sha(SNAPSHOT/n) == digest, 'MiniCheck file mismatch: '+n)
    tok = AutoTokenizer.from_pretrained(SNAPSHOT, local_files_only=True, trust_remote_code=False, use_fast=True)
    require(tok.is_fast and tok.eos_token == '</s>' and tok.pad_token_id == 0 and
            (tok.encode('0')[0], tok.encode('1')[0]) == CODES, 'Unexpected MiniCheck vocabulary')
    return tok


def windows(paragraphs, fits):
    """Use every passage verbatim. Only oversized passages need word-based splitting."""
    if fits(' '.join(paragraphs)):
        return [' '.join(paragraphs)]
    windows, current = [], []
    for p in paragraphs:
        if current and not fits(' '.join(current+[p])):
            windows.append(' '.join(current))
            current = []
        if fits(p):
            current.append(p)
        else:
            for word in p.split():
                if current and not fits(' '.join(current+[word])):
                    windows.append(' '.join(current))
                    current = []
                require(fits(word), 'Single token group cannot fit')
                current.append(word)
    if current:
        windows.append(' '.join(current))
    require(' '.join(' '.join(windows).split()) == ' '.join(' '.join(paragraphs).split()),
            'Evidence missing at window boundary')
    return windows


def batches(sequences):
    n = sorted(range(len(sequences)), key=lambda k: (len(sequences[k]), k))
    cursor = 0
    for limit, batch in LIMITS:
        start = cursor
        while cursor < len(n) and len(sequences[n[cursor]]) <= limit:
            cursor += 1
        for i in range(start, cursor, batch):
            yield n[i:min(i+batch, cursor)]
    require(cursor == len(n), 'Sequence exceeds registered budget')


def layout(phase, tok):
    require(phase in PHASES, 'Unsupported input')
    probes = set()
    if phase == PHASE:
        probes = {x['doc'] for x in key(PHASE)['rows'] if x['probe']}
    docs = inputs(phase)
    segments = {r['id']:r['parts'] for r in load(phase)}
    require(set(segments) == {r['id'] for r in docs} and probes <= segments.keys(), 'Segment mismatch')
    sequence, positions, keys = [], {}, []

    @lru_cache(maxsize=1024)
    def encode(a, b):
        require('</s>' not in a and '</s>' not in b and a.strip() and b.strip(), 'Bad text delimiter')
        tokens = tok.encode('predict: '+a+'</s>'+b, add_special_tokens=True, verbose=False)
        require(tokens.count(1) == 2 and tokens[-1] == 1, 'Unexpected FT5 separator')
        return tokens

    def register(ref, claim):
        tokens = encode(ref, claim)
        require(len(tokens) <= MAX_TOKENS, 'Prohibited clipping')
        key = object_sha(tokens)
        if key not in positions:
            positions[key] = len(sequence)
            sequence.append(tokens)
        i = positions[key]
        require(sequence[i] == tokens, 'Repeated index points at different input')
        return i

    for d in docs:
        ident, text = d['id'], d['text']
        passages = [p['answer'] for p in d['evidence']]
        pieces = [text[x['lo']:x['hi']] for x in segments[ident]]
        targets = [text] + pieces
        # Leave room for a possible subword boundary change after removal.
        refs = windows(passages, lambda a: len(encode(a, text)) <= MAX_TOKENS-16)
        if any(len(encode(a, b)) > MAX_TOKENS for b in pieces for a in refs):
            refs = windows(passages, lambda a: all(len(encode(a, b)) <= MAX_TOKENS-16 for b in targets))
        if ident in probes:
            targets.extend(leave_out(text))
        locs = [[register(a, b) for a in refs] for b in targets]
        keys.append(dict(id=ident, whole=locs[0], parts=locs[1:1+len(pieces)], delete=locs[1+len(pieces):]))
    control = [encode(CONTROLS[0], s) for s in CONTROLS]
    return sequence, keys, list(batches(sequence)), control


def plan(phase, work, create=False):
    tokens, positions, batches, controls = work
    folder = DEST/phase
    fingerprint = dict(code=bind(FILES), model=SOURCE, revision=REVISION, files=DIGESTS,
        segments=sha(PRE/phase/'index.json'), cohort=sha(PREP/(phase.split('_')[0]+'.lock.json')),
        selection=sha(RUN/'localizer/choice.json'), controls=object_sha(controls), tokens=object_sha(tokens),
        mapping=object_sha(positions), batches=object_sha(batches), packet_count=len(positions),
        unique=len(tokens), partial=sum(len(x['whole'])>1 for x in positions),
        spans=sum(len(x['parts']) for x in positions), probes=sum(bool(x['delete']) for x in positions),
        drops=sum(len(x['delete']) for x in positions), longest=max(map(len,tokens)), chunks=len(batches))
    return stamp(folder/'plan.json', fingerprint, create)


def engine():
    os.environ['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
    import torch
    import transformers
    from transformers import T5ForConditionalGeneration
    tokenizer()
    require(torch.cuda.is_available() and torch.cuda.is_bf16_supported(), 'CUDA BF16 required')
    torch.manual_seed(SEED)
    torch.cuda.manual_seed_all(SEED)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    model, meta = T5ForConditionalGeneration.from_pretrained(SNAPSHOT, weights_only=True, local_files_only=True,
             dtype=torch.bfloat16, attn_implementation='eager', output_loading_info=True)
    n = sum(x.numel() for x in model.parameters())
    require(n == 783150080 and not any(meta.values()) and model.config.decoder_start_token_id == 0,
            'MiniCheck loading mismatch')
    model.eval().to('cuda')
    return model, torch, dict(torch=str(torch.__version__), transformers=transformers.__version__,
         device=torch.cuda.get_device_name(), cuda=torch.version.cuda, dtype='bfloat16', params=n)


def logits(torch, model, tokens):
    size = max(map(len, tokens))
    ids = torch.tensor([x+[0]*(size-len(x)) for x in tokens], dtype=torch.long, device='cuda')
    mask = torch.tensor([[1]*len(x)+[0]*(size-len(x)) for x in tokens], device='cuda')
    first = torch.zeros((len(tokens), 1), dtype=torch.long, device='cuda')
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    start = time.perf_counter()
    with torch.inference_mode():
        z = model(input_ids=ids, attention_mask=mask, decoder_input_ids=first, use_cache=False).logits[:,0]
        score = z[:,list(CODES)].float().cpu().tolist()
    return dict(scores=score, seconds=time.perf_counter()-start, peak=torch.cuda.max_memory_allocated())


def delta(z):
    require(len(z) == 2 and all(math.isfinite(x) and abs(x) < 1000 for x in z), 'Invalid first-step logits')
    return z[1] - z[0]


def probability(value):
    return 1/(1+math.exp(-min(700,max(-700,value))))


def decode(indices, margins):
    def best(xs):
        require(xs, 'No source window')
        return max(margins[j] for j in xs)
    whole = best(indices['whole'])
    scores = [probability(best(j)) for j in indices['parts']]
    differences = [best(x) - whole for x in indices['delete']]
    return dict(id=indices['id'], whole=probability(whole), support=scores, changes=differences)


def score(phase, work, backend=None, create=False):
    seq, keys, batches, controls = work
    folder = DEST/phase
    journal = folder/'journal'
    spec = plan(phase, work)
    if create and not (folder/'lock.json').is_file():
        model, torch, runtime = backend
        expected = logits(torch, model, controls)['scores']
        require([delta(x)>0 for x in expected] == [True, False, False], 'Control classes drift')
        stamp(folder/'runtime.json', dict(runtime=runtime, control=expected, protocol=spec), True)
        for i, positions in enumerate(batches):
            file = journal/f'{i:05d}.json'
            if file.exists():
                continue
            z = logits(torch, model, [seq[j] for j in positions])
            check(file, dict(positions=positions, plan=spec, utc=now(), **z), True)
            if i % 200 == 0:
                print(phase, i, '/', len(batches), now(), flush=True)
        tail = logits(torch, model, controls)['scores']
        require(expected == tail, 'Last control differs from first')
        check(folder/'control.json', tail, True)
    state = read(folder/'runtime.json')
    require(spec==state['protocol'] and state['control']==read(folder/'control.json') and
            [delta(x)>0 for x in state['control']]==[True,False,False], 'Missing controls')
    require(len(list(journal.glob('*.json')))==len(batches), 'Unexpected batches')
    margins = [None]*len(seq)
    receipts = []
    seconds = 0.
    peak = 0
    for i, positions in enumerate(batches):
        file = journal/f'{i:05d}.json'
        record = read(file)
        require(record['positions']==positions and record['plan']==spec and record['utc']>=state['utc'] and
                len(record['scores'])==len(positions) and 0<record['seconds']<3600 and record['peak']>0,
                'Incompatible batch')
        for k,z in zip(positions,record['scores']):
            require(margins[k] is None, 'Duplicated input')
            margins[k]=delta(z)
        receipts.append(sha(file))
        seconds+=record['seconds']
        peak=max(peak,record['peak'])
    require(None not in margins, 'Missing logits')
    values = [decode(k, margins) for k in keys]
    fresh = create and not (folder/'lock.json').exists()
    results = check(folder/'results.json', values, fresh)
    return stamp(folder/'lock.json',dict(plan=spec, runtime=sha(folder/'runtime.json'),
             control=object_sha(state['control']), measurements=object_sha(receipts),
             seconds=seconds,peak_bytes=peak,results=results),fresh)


def measurements(phase):
    folder = DEST/phase
    lock = read(folder/'lock.json')
    protocol = read(folder/'plan.json')
    require(lock['plan']==sha(folder/'plan.json') and lock['results']==sha(folder/'results.json')
            and protocol['code']==bind(FILES), 'Changed support measurement')
    return {r['id']:r for r in read(folder/'results.json')}


def execute(action, phases=PHASES):
    backend = None
    for phase in phases:
        work = layout(phase,tokenizer())
        if action == 'prepare':
            plan(phase, work, True)
            data = read(DEST/phase/'plan.json')
            print(phase, {k:data[k] for k in ('unique','partial','spans','probes','drops','longest','chunks')},
                  flush=True)
        else:
            if action == 'measure' and backend is None:
                backend=engine()
            print(phase,score(phase,work,backend,action=='measure'), flush=True)
        del work


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action',choices=['prepare','measure','verify'])
    cli.add_argument('--phase',choices=PHASES)
    args = cli.parse_args()
    with running():
        execute(args.action, [args.phase] if args.phase else PHASES)
