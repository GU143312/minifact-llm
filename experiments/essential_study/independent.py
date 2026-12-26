"""Independent three-way classification of original statements and their constituent claims.

This reader only loads inference inputs and claim-only checklists. All evidence must
fit under the same limit for both readings. Target labels are joined elsewhere.
"""
import argparse
import math
import time
from importlib.metadata import version

from direct_study.readings import controls
from grounded_validation import nli
from next_eval.common import checkpoint, now
from retrieval_study.judge import running
from .core import (RUN, ROOT, OUT, QUESTION, sha, bind, digest_code, read, require,
                   unique, inputs, stamp, object_sha, opaque, persist)
from .inference import load_results


NAMES = ('dev', 'followup', 'bridge60', 'reviewed60', 'bridge140', 'masked', 'twins',
         'news', 'news_retrieval', 'enriched', 'science', 'science_retrieval')
SOURCES = dict(followup='dev', bridge60='legacy60', reviewed60='reference_checklist',
               enriched='news', masked='dev')
CLASSES = ('entailment', 'neutral', 'contradiction')
CODES = 'SUR'
CAP = 512
BATCH = 16


def design(create=False):
    model = read(ROOT/'direct_study/models.json')['nli']
    require(model == nli.manifest('large') and version('transformers') == '4.57.6',
            'Different NLI model or runtime')
    code = digest_code('independent.py', 'inference.py')
    code.update(bind(['direct_study/readings.py', 'grounded_validation/nli.py',
                      'scripts/prepare_nli_models.py', 'direct_study/models.json']))
    from .nli_registration import register
    return register(RUN/'independent.lock.json', dict(code=code, model=model, classes=list(CLASSES),
        names=list(NAMES), source=SOURCES, maximum=CAP, batch=BATCH, primary=sha(RUN/'automatic.lock.json'),
        protocol=sha(OUT/'INDEPENDENT.md'), choice=sha(RUN/'choice.lock.json'),
        packages={s: version(s) for s in ('transformers', 'tokenizers', 'torch')},
        dev=sha(RUN/'results/dev.json'), trigger='K did not refute any development statement'), create)


def verdict(logits):
    require(len(logits)==3 and all(math.isfinite(v) for v in logits), 'Invalid logits')
    peak = max(logits)
    mass = [math.exp(x-peak) for x in logits]
    return (CODES[logits.index(peak)] if logits.count(peak)==1 else 'X',
            max(mass[0],mass[2]) / math.fsum(mass))


def reduce_codes(values):
    require(set(values) <= set(CODES+'X'), 'Bad category')
    if not values or 'X' in values:
        return 'X'
    if 'R' in values:
        return 'R'
    return 'S' if set(values)=={'S'} else 'U'


def prepare(docs, extracts):
    keys, plan = {}, {}
    def key(a,b):
        k = opaque([a,b])
        require(keys.setdefault(k, (a,b)) == (a,b), 'Hash collision')
        return k
    for d in docs:
        items = [x['proposition'] for x in extracts[opaque(d['text'])]['facts']]
        units = [e['answer'] if e['question']==QUESTION else e['question']+' '+e['answer']
                 for e in d['evidence']]
        texts = [d['text'], *(items or [d['text']])]
        plan[d['id']] = dict(fallback=not items,
            matrix=[[key(a,b) for b in texts] for a in ['\n'.join(units),*units]])
    return keys,plan


def reduce_packet(r, raw):
    matrix = r['matrix']
    require(len(matrix) >= 2 and len({len(row) for row in matrix})==1
            and len(matrix[0])>=2, 'Incomplete matrix')
    usable = [j for j,row in enumerate(matrix) if all(raw[k] is not None for k in row)]
    use = [0] if 0 in usable else usable
    coded = [[verdict(raw[k])[0] for k in matrix[j]] for j in use]
    per_hypothesis = [reduce_codes([item[i] for item in coded]) for i in range(len(matrix[0]))]
    positions = [j for j in usable if j>0]
    scores = {j:[verdict(raw[k])[1] for k in matrix[j]] for j in positions}
    def best(t):
        return sorted(positions,key=lambda j:(-t(scores[j]),j))[:2]
    return dict(N=per_hypothesis[0], I=reduce_codes(per_hypothesis[1:]),
                components=per_hypothesis[1:], fallback=r['fallback'],
                joint=0 in use, used=use, omitted=len(matrix)-len(usable),
                top_N=best(lambda a:a[0]), top_I=best(lambda a:max(a[1:])))


def encode(tok, spec):
    keys = sorted(spec)
    keep, skipped = [], {}
    for pos in range(0,len(keys),256):
        ids = keys[pos:pos+256]
        pairs = [spec[i] for i in ids]
        val = tok([a for a,b in pairs], [b for a,b in pairs],
                  truncation=False, padding=False, verbose=False)
        for i,k in enumerate(ids):
            item = {c:values[i] for c,values in val.items()}
            n = len(item['input_ids'])
            require(n>2,'Empty pair')
            if n <= CAP:
                keep.append((k,item))
            else:
                skipped[k] = n
    keep.sort(key=lambda p:(len(p[1]['input_ids']),p[0]))
    batches = []
    for k, item in keep:
        n = len(item['input_ids'])
        if (not batches or len(batches[-1])>=BATCH or
                n*(len(batches[-1])+1)>4096 or n*n*(len(batches[-1])+1)>1600000):
            batches.append([])
        batches[-1].append((k,item))
    return batches, skipped


def forward(backend, chunk):
    tok, torch = backend.tokenizer, backend.torch
    torch.cuda.synchronize()
    torch.cuda.reset_peak_memory_stats()
    t0=time.perf_counter()
    packed=tok.pad([d for k,d in chunk], padding=True, return_tensors='pt').to('cuda')
    with torch.inference_mode():
        logits = backend.model(**packed).logits
        require(list(logits.shape) == [len(chunk),3] and torch.isfinite(logits).all().item(),
                'Non-finite or incomplete output')
        rows = logits.cpu().tolist()
    torch.cuda.synchronize()
    return dict(utc=now(), seconds=time.perf_counter()-t0, peak=torch.cuda.max_memory_allocated(),
                scores=rows)


def checks():
    tests = controls()[:2]
    return {str(i):(d['evidence'][0]['question']+' '+d['evidence'][0]['answer'],d['text'])
            for i,d in enumerate(tests)}


def collect(name, tok, backend=None):
    require(name in NAMES and tok.padding_side=='right', 'Unknown group or padding drift')
    source = SOURCES.get(name, name.removesuffix('_retrieval'))
    folder = RUN/'independent_v2'/name
    docs = inputs(name)
    expr = unique(load_results(source,'extract'))
    pairs, plan = prepare(docs,expr)
    samples, omitted = encode(tok,pairs)
    health, missing = encode(tok,checks())
    require(len(health)==1 and not missing,'Control pair tokenization')
    chunks = [*health, *samples, *health]
    stamp_data = dict(design=design(), docs=object_sha(docs), source=source,
                   checklist=sha(RUN/'generated'/source/'extract/sealed.json'),
                   keys=object_sha(pairs), plan=object_sha(plan), skipped=omitted,
                   batches=[object_sha(x) for x in chunks])
    if backend:
        require(tuple(backend.labels) == CLASSES and backend.max_tokens==CAP,'Unsupported head')
        # The backend's default execution record describes its one-at-a-time predict method.
        stamp(folder/'session.json', {**stamp_data,'execution':{**backend.execution,
                           'batch_size':'variable, <=16'}}, True)
    session = read(folder/'session.json')
    require(all(session[k]==v for k,v in stamp_data.items()), 'Different classifier inputs')
    require(session['execution']['actual_dtype']=='torch.float32' and
            session['execution']['actual_revision']==nli.manifest('large')['revision'],
            'Wrong classifier weights')
    init = sha(folder/'session.json')
    prefix = folder/'journal'
    if backend:
        prefix.mkdir(exist_ok=True, parents=True)
    logs, costs, raw = [], [], dict.fromkeys(omitted)
    for i,b in enumerate(chunks):
        p = prefix/f'{i:05d}.json'
        spec = dict(session=init, batch=i, encoded=session['batches'][i])
        if not p.exists():
            require(backend and not (folder/'sealed.json').exists(),'Missing classifier batch')
            checkpoint(p,dict(**spec,**forward(backend,b)))
            if i%250==0:
                print(now(),name,i+1,len(chunks),flush=True)
        val = read(p)
        require(all(val[k]==v for k,v in spec.items()) and len(b)==len(val['scores']),
                'Mismatched classifier batch')
        part = {k:v for (k,_),v in zip(b,val['scores'],strict=True)}
        logs.append(sha(p))
        if i==0:
            guard = part
            require([verdict(guard[str(i)])[0] for i in range(2)]==['S','R'], 'Broken NLI control')
        elif i==len(chunks)-1:
            require(guard==part,'NLI control drift')
        else:
            require(not raw.keys() & part.keys(), 'Repeated reading')
            raw.update(part)
            costs.append(val['seconds'])
    require(set(raw)==set(pairs) and len(list(prefix.glob('*.json')))==len(logs),
            'Missing or extra independent classifier output')
    scores={k:reduce_packet(v,raw) for k,v in plan.items()}
    output=persist(folder/'output.json',scores,bool(backend))
    seal=stamp(folder/'sealed.json',dict(output=output,n=len(docs),pairs=len(raw),
                   deferred=len(omitted),journal=object_sha(logs),session=init,
                   controls=guard,seconds=math.fsum(costs)),bool(backend))
    print(name,len(scores),len(raw),len(omitted),seal,flush=True)
    return scores


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('mode',choices=['freeze','run','verify'])
    cli.add_argument('names',nargs='*')
    args=cli.parse_args()
    if args.mode=='freeze':
        print(design(True))
        return
    design()
    active=args.mode=='run'
    with running():
        if active:
            backend=nli.NliBackend('large')
            tok=backend.tokenizer
        else:
            from transformers import AutoTokenizer
            backend=None
            tok=AutoTokenizer.from_pretrained(str(nli.snapshot('large')), local_files_only=True,
                                             use_fast=True,trust_remote_code=False)
        for name in args.names or NAMES:
            collect(name,tok,backend)


if __name__ == '__main__':
    main()
