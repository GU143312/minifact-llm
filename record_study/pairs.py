"""Frozen relevance and textual inference on claim / single passage pairs."""
from argparse import ArgumentParser
from contextlib import contextmanager
import math
import os
import time
from importlib.metadata import version
from .core import RUN, code, ident, key, keyed, locked, need, now, read, save, sha, stamp
from .models import DIGEST, snapshot
from .passages import spans
from .inputs import OUTPUT, SPLITS
from grounding_study.worker import local_core
from retrieval_study.judge import running

BLOCK = 12
LABELS = dict(bge={0:'LABEL_0'}, xnli={0:'entailment', 1:'neutral', 2:'contradiction'})
PAIR_CODE = ['pairs.py','models.py','passages.py','inputs.py','grounding_study/worker.py',
             'retrieval_study/judge.py']
EXAMPLES = [('虚构的红桥于2021年开放。',q) for q in
            ('红桥2021年正式开放。','红桥2021年尚未建成，2024年才首次开放。','青桥位于城区。')]


def id_for(a,b):
    return ident('single',a,b)


def build(name):
    records, sig = spans(name)
    samples = [(x['text'],s['text']) for x in records for s in x['passages']]
    return samples, sig


def rows(samples):
    inputs = {}
    for a,b in samples:
        need(isinstance(a,str) and a.strip() and isinstance(b,str) and b.strip(), 'Empty text pair')
        t = dict(id=id_for(a,b), claim=a, text=b)
        need(inputs.setdefault(t['id'],t)==t,'Identifier collision')
    need(inputs and not any(id_for(a,b) in inputs for a,b in EXAMPLES),'Bad control')
    return sorted(inputs.values(),key=lambda v:(len(v['claim'])+len(v['text']),v['id']))


def groups(items):
    anchor = rows_for_test()
    yield 'first',anchor
    for start in range(0,len(items),BLOCK):
        yield '%06d'%start,items[start:start+BLOCK]
    yield 'last',anchor


def rows_for_test():
    return [dict(id=id_for(a,b),claim=a,text=b) for a,b in EXAMPLES]


def versions():
    return {k:version(k) for k in ('torch','transformers','numpy','tokenizers','safetensors')}


@contextmanager
def open_model(kind):
    path = snapshot(kind)
    os.environ['CUBLAS_WORKSPACE_CONFIG'] = ':4096:8'
    import torch
    from transformers import AutoTokenizer, AutoModelForSequenceClassification
    torch.use_deterministic_algorithms(True)
    torch.manual_seed(42)
    torch.backends.cuda.matmul.allow_tf32 = False
    torch.backends.cudnn.allow_tf32 = False
    tok = AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
    dtype = torch.float16 if kind=='bge' else torch.float32
    model = AutoModelForSequenceClassification.from_pretrained(path,dtype=dtype,
            local_files_only=True,use_safetensors=True,trust_remote_code=False).eval().to('cuda:0')
    need(model.config.id2label==LABELS[kind] and not model.training,'Unexpected head')
    try:
        with torch.inference_mode():
            yield tok, model, torch
    finally:
        del model


def run_batch(live, batch, kind):
    tok,model,torch = live
    left = [r['claim'] for r in batch]
    right = [r['text'] for r in batch]
    # Reranker takes query then passage. NLI takes premise before hypothesis.
    pairs = (left,right) if kind=='bge' else (right,left)
    doc = tok(*pairs,padding=True,return_tensors='pt',truncation=False)
    n = doc['input_ids'].shape[1]
    if n>512:
        # Only shorten the passage, never the claim. Number of affected batches is exposed.
        doc = tok(*pairs,padding=True,return_tensors='pt',max_length=512,
                  truncation='only_second' if kind=='bge' else 'only_first')
    counts = doc['attention_mask'].sum(dim=1).tolist()
    out = model(**doc.to('cuda:0')).logits.float().cpu().tolist()
    return [dict(id=q['id'],logits=l,tokens=k) for q,l,k in zip(batch,out,counts,strict=True)],n


def specification(name, kind, items, upstream, create):
    path = OUTPUT/name/kind
    need(kind in LABELS, 'Unknown classifier')
    settings = dict(model=DIGEST,version=versions(),n=len(items),upstream=upstream,
                    code=code(*PAIR_CODE),ordered=key(items),batch=BLOCK,stage=kind)
    return path,stamp(path/'plan.json',settings,create)


def compute(name,kind,samples,upstream):
    items = rows(samples)
    path, sig = specification(name,kind,items,upstream,True)
    with running(),local_core(),open_model(kind) as live:
        for num,(k,batch) in enumerate(groups(items)):
            dest = path/'parts'/(k+'.json')
            if dest.exists():
                if k=='first':
                    need(read(dest)['data']==run_batch(live,batch,kind)[0], 'Resumption drift')
                continue
            need(not (path/'end.json').exists(),'Missing sealed part')
            t0 = time.perf_counter()
            v,n = run_batch(live,batch,kind)
            dt = time.perf_counter()-t0
            check = k in ('first','last') or num%250==47
            if check:
                need(run_batch(live,batch,kind)==(v,n),'Repeat mismatch')
            save(dest,dict(plan=sig,batch=key(batch),utc=now(),seconds=dt,check=check,
                           length=n,data=v),True)
            if num%150==0 or k=='last':
                print(now(),name,kind,k,len(items),'seconds',round(dt,3),flush=True)
    return replay(name,kind,samples,upstream,True)[1]


def replay(name,kind,samples,upstream,create=False):
    items = rows(samples)
    path,sig = specification(name,kind,items,upstream,False)
    previous = read(path/'plan.json')['utc']
    out, hashes, times, clipped = [], [], [], []
    for num,(k,batch) in enumerate(groups(items)):
        p = path/'parts'/(k+'.json')
        v = read(p)
        need(v['plan']==sig and v['batch']==key(batch) and v['utc']>=previous and
             v['check']==(k in ('first','last') or num%250==47) and v['seconds']>0,
             'Batch, precision or time drift')
        previous = v['utc']
        for q,a in zip(batch,v['data'],strict=True):
            need(a['id']==q['id'] and 0<a['tokens']<=512 and len(a['logits'])==len(LABELS[kind])
                 and all(math.isfinite(z) for z in a['logits']), 'Incomplete pair score')
        if k=='first':
            anchors = v['data']
        elif k=='last':
            need(v['data']==anchors,'Changed control')
        else:
            times.append(v['seconds'])
            out.extend(v['data'])
            clipped.append(v['length']>512)
        hashes.append(sha(p))
    need(len(hashes)==len(list((path/'parts').glob('*.json'))) and len(out)==len(items),
         'Unexpected batch files')
    digest = stamp(path/'end.json',dict(plan=sig,files=key(hashes),n=len(items),
                   seconds=math.fsum(times),overlength_batches=sum(clipped)),create)
    return keyed(out), digest


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('name',choices=SPLITS)
    parser.add_argument('kind',choices=tuple(LABELS))
    parser.add_argument('mode',choices=('run','verify'))
    opts = parser.parse_args()
    a,b = build(opts.name)
    print(compute(opts.name,opts.kind,a,b) if opts.mode=='run'
          else replay(opts.name,opts.kind,a,b)[1])
