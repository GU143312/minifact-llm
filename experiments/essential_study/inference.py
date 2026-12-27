"""Batched deterministic generation with per-batch checkpoints. No answers are loaded."""
import argparse
import time
from importlib.metadata import version
from next_eval.common import checkpoint,now
from direct_study.reader import launch,spec_for,EXPECTED_STATE,state
from retrieval_study.judge import running
from .core import (RUN,inputs,digest_code,bind,stamp,object_sha,sha,read,require,
                   persist,opaque,unique)
from .prompts import (decode,reconcile,messages,corpus,extract_rows,CONTROL,C_FACTS)


LIMITS={'extract':184,'flat':12,'guided':64}
FAMILY='q35_4'
MODEL=dict(family=FAMILY,checkpoint=spec_for(FAMILY))
METHODS=('extract','flat','guided')


def plan():
    files=digest_code('inference.py','prompts.py')
    files.update(bind(['retrieval_study/judge.py','direct_study/reader.py','direct_study/fetch.py',
                       'runtime_sdpa_math.py']))
    return dict(checkpoint=MODEL,files=files,seed=42,cache=True,sample=False,limits=LIMITS,
                thinking=False,eos=[248044,248046],precision='bf16',padding='left',attention='sdpa_math')


def texts(name):
    if name!='legacy60':
        return inputs(name)
    base=RUN/'data'
    require(sha(base/'legacy60.json')==read(base/'legacy60.lock.json')['input'],'Sentence drift')
    return read(base/'legacy60.json')


def prompts(name,task,source):
    docs=texts(name)
    parent=None
    facts={}
    if task=='extract':
        docs=corpus(docs)
    elif task=='guided':
        folder=RUN/'generated'/source/'extract'
        parent=sha(folder/'sealed.json')
        facts=unique(load_results(source,'extract'))
        require(all(opaque(d['text']) in facts for d in docs),'No matching extraction')
    pairs=[(r['id'],messages(task,r,facts.get(opaque(r['text'])))) for r in docs]
    controls=[(r['id'],messages(task,r,x)) for r,x in zip(CONTROL,C_FACTS,strict=True)]
    require(all(not any(s in b for s in ('<|im_start|>','<|im_end|>','<|endoftext|>'))
                for _,b in pairs),'Chat marker in statement')
    return docs,facts,pairs,controls,parent


def encode(tok,pairs):
    out=[]
    for k,msg in pairs:
        s=tok.apply_chat_template([dict(role='user',content=msg)],tokenize=False,
                                  add_generation_prompt=True,enable_thinking=False)
        ids=tok.encode(s,add_special_tokens=False)
        require(0<len(ids)<6500,'Prompt too long. No truncation allowed.')
        out.append((k,ids))
    return out


def batches(data,task):
    ordered=sorted(data,key=lambda r:(len(r[1]),r[0]))
    batch=[]
    for k,ids in ordered:
        n=len(ids)
        limit=12 if task=='extract' else 10
        if batch and (len(batch)>=limit or n*(len(batch)+1)>5400 or n*n*(len(batch)+1)>3600000):
            yield batch
            batch=[]
        batch.append((k,ids))
    if batch:
        yield batch


def generate(live,task,jobs):
    engine,_,torch=live
    tok=engine.tokenizer
    model=engine.model
    batch=tok.pad([{'input_ids':v,'attention_mask':[1]*len(v)} for _,v in jobs],
                  return_tensors='pt',padding=True).to('cuda')
    eos=model.generation_config.eos_token_id
    eos={eos} if isinstance(eos,int) else set(eos)
    eos.add(tok.eos_token_id)  # this local text-only snapshot defaults to endoftext, not im_end
    require(eos=={248044,248046},'Unexpected end token')
    torch.cuda.reset_peak_memory_stats()
    torch.cuda.synchronize()
    t0=time.perf_counter()
    with torch.inference_mode():
        ids=model.generate(**batch,do_sample=False,max_new_tokens=LIMITS[task],
                           use_cache=True,pad_token_id=tok.pad_token_id,eos_token_id=sorted(eos))
    torch.cuda.synchronize()
    duration=time.perf_counter()-t0
    values=[]
    for (k,_),t in zip(jobs,ids[:,batch.input_ids.shape[1]:].tolist(),strict=True):
        stop=next((i for i,v in enumerate(t) if v in eos),len(t))
        raw=tok.decode(t[:stop],skip_special_tokens=False,clean_up_tokenization_spaces=False)
        values.append(dict(id=k,raw=raw,tokens=t[:stop+1],finished=stop<len(t)))
    require(state(engine,torch)==EXPECTED_STATE,'Precision drift')
    return dict(outputs=values,seconds=duration,peak=torch.cuda.max_memory_allocated(),utc=now())


def parse(task,docs,facts,raw):
    output=[]
    for obj in docs:
        item=raw[obj['id']]
        done=item['finished']
        if task=='extract':
            reading=extract_rows(obj['text'],item['raw'],done)
        else:
            part=facts[opaque(obj['text'])] if task=='guided' else None
            n=max(1,len(part['facts'])) if part else 0
            reading=decode(item['raw'],n,len(obj['evidence']),done)
            if part:
                reading['guard']=reconcile(reading,part['clean'])
        output.append(dict(id=obj['id'],finished=done,**reading))
    return output


def load_results(name,task):
    folder=RUN/'generated'/name/task
    file=folder/'output.json'
    meta=read(folder/'sealed.json')
    require(sha(file)==meta['output'] and sha(folder/'session.json')==meta['session']
            and read(folder/'session.json')['plan']==plan(),'Generation drift')
    return read(file)


def process(name,task,source,live=None):
    docs,facts,pairs,controls,parent=prompts(name,task,source)
    folder=RUN/'generated'/name/task
    file=folder/'session.json'
    spec=dict(name=name,task=task,plan=plan(),inputs=object_sha(docs),parent=parent,
              prompts=object_sha(pairs),control=object_sha(controls))
    if live:
        engine,execution,torch=live
        tok=engine.tokenizer
        tok.padding_side='left'
        rows=encode(tok,pairs)
        canary=encode(tok,controls)
        work=[canary,*batches(rows,task),canary]
        pkgs={k:version(k) for k in ('torch','transformers','tokenizers','accelerate')}
        require(state(engine,torch)==EXPECTED_STATE and pkgs['transformers']=='5.27.1','Bad runtime')
        batches_meta=[dict(ids=[k for k,v in jobs],encoded=object_sha(jobs),
                           lengths=[len(v) for k,v in jobs]) for jobs in work]
        stamp(file,dict(**spec,packages=pkgs,execution=execution,batches=batches_meta),True)
    cfg=read(file)
    require(all(cfg[k]==v for k,v in spec.items()),'Registration drift')
    folder_raw=folder/'journal'
    if live:
        folder_raw.mkdir(parents=True,exist_ok=True)
    results=[]
    journal=[]
    secs=0.
    size=len(cfg['batches'])
    seal=folder/'sealed.json'
    for i,meta in enumerate(cfg['batches']):
        path=folder_raw/f'{i:05d}.json'
        base=dict(run=object_sha(cfg),index=i,expected=meta)
        if not path.exists():
            require(live is not None and not seal.exists(),'Missing generation journal')
            checkpoint(path,dict(**base,**generate(live,task,work[i])))
            print(now(),name,task,i+1,'/',size,flush=True)
        rec=read(path)
        require(all(rec[k]==v for k,v in base.items())
                and [r['id'] for r in rec['outputs']]==meta['ids'],'Swapped batch')
        require(all(len(r['tokens'])<=LIMITS[task] and (r['finished'] or len(r['tokens'])==LIMITS[task])
                    for r in rec['outputs']),'Invalid token length')
        if live:
            for value in rec['outputs']:
                t=value['tokens']
                end=len(t)-int(value['finished'])
                require(tok.decode(t[:end],skip_special_tokens=False,clean_up_tokenization_spaces=False)
                        ==value['raw'],'Token and output mismatch')
        journal.append(sha(path))
        if i==0:
            check=rec['outputs']
        elif i==size-1:
            require(check==rec['outputs'],'Control changed on repeat')
        else:
            results.extend(rec['outputs'])
            secs+=rec['seconds']
    raw=unique(results)
    require(set(raw)==set(unique(docs)) and len(list(folder_raw.glob('*.json')))==size,'Bad run coverage')
    rows=parse(task,docs,facts,raw)
    out=persist(folder/'output.json',rows,bool(live))
    key=stamp(seal,dict(output=out,session=sha(file),journal=object_sha(journal),seconds=secs,
                   controls=object_sha(check),n=len(results)),bool(live))
    print(name,task,key,len(rows),sum(x['finished'] for x in rows),
          sum(x.get('clean',x.get('valid')) for x in rows),round(secs,1),flush=True)
    return key


def main():
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['run','replay'])
    cli.add_argument('name')
    cli.add_argument('tasks',choices=METHODS,nargs='+')
    cli.add_argument('--source')
    args=cli.parse_args()
    parent=args.source or args.name
    if args.action=='run':
        with running(),launch(MODEL) as live:
            for task in args.tasks:
                process(args.name,task,parent,live)
    else:
        for task in args.tasks:
            process(args.name,task,parent)


if __name__=='__main__':
    main()
