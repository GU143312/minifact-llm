"""Same singleton BF16 operations, scheduling prompts layer by layer to reuse resident weights.

Never changes a checkpoint or the on-disk reference implementation. An opt-in
execution adapter for this experiment only. The standard serial reader is the
reference, including every log-probability and byte of the observed hidden state.
"""
import argparse
import base64
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
import sys
import time

from direct_study.predict import current_head, encode, label_ids, margins, measure, prompt, validate_features
from direct_study.readings import controls, TOKENS
from direct_study.common import put, HOME
from next_eval.common import now
from retrieval_study.judge import running
from .core import RUN, OUT, location, documents, order, sha, require, read, object_sha, stamp, bind

HERE=RUN/'layers'
N=6
CADENCE=200
SIG='newer'
KEYS=('Q4','R4')
DEV=('matched','fit','cal','cross_dev')
FILES=['grounding_study/layerwise.py','grounding_study/measure.py','grounding_study/core.py',
       'direct_study/reader.py','direct_study/readings.py','direct_study/features.py',
       'direct_study/predict.py','evidence_study/measure.py','runtime_sdpa_math.py']
TARGETS=('search','cross_test','cross_test_controls','numeric','numeric_controls',
         'speech','speech_controls','legacy','legacy_controls','answer_removal','answer_removal_controls',
         'repair','repair_controls','units','units_controls','matched_controls','position_controls',
         'guided','guided_controls','atomic','atomic_controls','ledger','ledger_controls')


def dependencies():
    lib=Path(sys.prefix)/'Lib/site-packages/accelerate/hooks.py'
    hf=HOME/'dependencies/direct-transformers5/transformers/models/qwen3_5/modeling_qwen3_5.py'
    return dict(accelerate=sha(lib),transformers=sha(hf))


def register(write):
    file=HERE/'plan.json'
    if write and not file.exists():
        require(all(not (RUN/'dc'/k/SIG/'journal').exists() for k in TARGETS),'Measurement underway')
    return stamp(file,dict(code=bind(FILES),source=dependencies(),n=N,check=CADENCE,
         eligible=list(TARGETS),method=sha(RUN/'method/selected.json'),
         protocol=sha(OUT/'EXECUTION.md')),write)


@contextmanager
def stay(block):
    """Use the original move-to-GPU / release hooks once per layer per group."""
    loaded=[]
    try:
        for sub in block.modules():
            h=getattr(sub,'_hf_hook',None)
            if getattr(h,'offload',False):
                require(not h.io_same_device,'This hook holds a device-specific output')
                h.pre_forward(sub)
                h.offload=False
                loaded.append((sub,h))
        yield len(loaded)
    finally:
        for mod,h in reversed(loaded):
            h.offload=True
            h.post_forward(mod,None)


def forward(engine,torch,sequences,meta):
    """No padding, concatenation, mixed attention, KV cache, or cross-sample state."""
    from transformers.models.qwen3_5 import modeling_qwen3_5 as q
    model=engine.model
    layers=model.model
    cfg=layers.config
    require(type(model).__name__=='Qwen3_5ForCausalLM' and not model.training,'Unexpected reader')
    require(len(layers.layers)==cfg.num_hidden_layers and len(sequences)<=2*N,'Unexpected grouping')
    with torch.inference_mode():
        torch.cuda.synchronize()
        torch.cuda.reset_peak_memory_stats()
        begin=time.perf_counter()
        items=[]
        for seq in sequences:
            ids=torch.tensor([seq],dtype=torch.long,device='cuda:0')
            h=layers.embed_tokens(ids)
            length=h.shape[1]
            pos=torch.arange(length,device=h.device).view(1,1,-1).expand(4,1,-1)
            p=pos[0]
            kw=dict(config=cfg,inputs_embeds=h,attention_mask=torch.ones_like(ids),
                    cache=None,position_ids=p)
            masks={'full_attention':q.create_causal_mask(**kw),
                   'linear_attention':q.create_recurrent_attention_mask(**kw)}
            items.append([h,layers.rotary_emb(h,pos[1:]),p,masks])
        loaded=0
        for index,layer in enumerate(layers.layers):
            with stay(layer) as count:
                loaded+=count
                for item in items:
                    h,emb,pos,masks=item
                    item[0]=layer(h,position_embeddings=emb,
                            attention_mask=masks[cfg.layer_types[index]],
                            position_ids=pos,cache=None,use_cache=False)
        require(loaded>0,'No CPU-offloaded layer detected')
        with stay(layers.norm):
            for item in items:
                item[0]=q.slice_logits_to_keep(layers.norm(item[0]),1)
        results=[]
        with stay(model.lm_head):
            for h,_,_,_ in items:
                require(list(h.shape)==[1,1,meta['hidden_size']],'Classification position drift')
                vector=h[0,-1].float().cpu().numpy().astype('<f4',copy=False).tobytes()
                full=torch.log_softmax(model.lm_head(h)[0,-1].float(),dim=-1)
                require(torch.isfinite(full).all().item(),'Nonfinite vocabulary')
                lp=dict(zip(TOKENS,full[list(meta['label_ids'].values())].cpu().tolist(),strict=True))
                top=full.argmax().item()
                results.append(dict(lp=lp,top_id=top,top_lp=full[top].item(),
                       hidden_f32=base64.b64encode(vector).decode('ascii')))
        torch.cuda.synchronize()
        duration=time.perf_counter()-begin
        peak=torch.cuda.max_memory_allocated()
        for v in results:
            validate_features(dict(v,seconds=duration,peak_bytes=peak),meta)
        return results,peak


@contextmanager
def session():
    from direct_study.reader import launch,MODELS,spec_for,state,EXPECTED_STATE
    head=current_head()
    require(all(version(p)==v for p,v in head['versions']['Q4'].items()),'Version mismatch')
    spec=dict(family=MODELS['Q4'],checkpoint=spec_for(MODELS['Q4']))
    with launch(spec) as (engine,ex,torch):
        require(state(engine,torch)==EXPECTED_STATE and spec['family']==MODELS['R4'],'Precision drift')
        meta=dict(label_ids=label_ids(engine.tokenizer),hidden_size=engine.model.config.hidden_size)
        yield engine,torch,meta,spec['family'],object_sha(ex)
        require(state(engine,torch)==EXPECTED_STATE,'Postflight precision changed')


def tokens(live,row):
    engine,_,_,family,_=live
    return [encode(engine.tokenizer,prompt(row,key),family) for key in KEYS]


def read_group(live,rows):
    engine,torch,meta,_,_=live
    start=time.perf_counter()
    inputs=[z for row in rows for z in tokens(live,row)]
    observed,peak=forward(engine,torch,inputs,meta)
    require(len(observed)==2*len(rows),'Unpaired input')
    entries=[]
    for j,r in enumerate(rows):
        out={'id':r['id']}
        for i,k in enumerate(KEYS):
            obs=observed[2*j+i]
            out[k]=dict(scores=margins(obs['lp']),vector=obs['hidden_f32'])
        entries.append(out)
    return entries,observed,dict(duration=time.perf_counter()-start,peak=peak,
                                 tokens=[len(i) for i in inputs])


def exact(reference,observed):
    return all(reference[k]==observed[k] for k in ('lp','top_id','top_lp','hidden_f32'))


def check_one(live,row,observed):
    engine,torch,meta,_,_=live
    start=time.perf_counter()
    require(len(observed)==2,'Two prompts required')
    for seq,value in zip(tokens(live,row),observed,strict=True):
        ref=measure(engine,torch,seq,meta)
        validate_features(ref,meta)
        require(exact(ref,value),'Mismatch with the serial forward')
    return time.perf_counter()-start


def pilot_inputs():
    chosen=[]
    for name in DEV:
        folder=RUN/'dc'/name/SIG
        lock=read(folder/'lock.json')
        require(lock['stage']==sha(folder.parent/'input.lock.json'),'Different pilot inputs')
        docs=documents(name)
        indices=sorted(range(len(docs)),key=lambda j:order('layer-test',docs[j]['id']))[:12]
        for i in indices:
            entry=read(folder/'journal'/f'{i+2:06d}.json')
            row=docs[i]
            require(entry['input']==object_sha(row) and entry['value']['id']==row['id'],
                    'Incompatible pilot source')
            chosen.append((row,entry['value']))
    require(len({r['id'] for r,_ in chosen})==48,'Need 48 distinct pilot inputs')
    return chosen


def pilot():
    inputs=pilot_inputs()
    start=register(False)
    require(not (HERE/'pilot.json').exists(),'The comparison is already sealed')
    groups=[]
    with session() as live:
        for i in range(0,len(inputs),N):
            rows,expected=zip(*inputs[i:i+N],strict=True)
            entries,full,timing=read_group(live,rows)
            require(entries==list(expected),'Mismatch with the existing development measurements')
            elapsed=check_one(live,rows[0],full[:2])
            groups.append(dict(i=i,hash=object_sha(entries),reference_time=elapsed,**timing))
            print('Exact',i+len(rows),len(inputs),round(timing['duration']/len(rows),3),
                round(elapsed,3),timing['peak'],flush=True)
        device=live[-1]
    print(stamp(HERE/'pilot.json',dict(start=start,device=device,
         entries=object_sha([v for _,v in inputs]),n=48,groups=groups),True))


def admitted():
    f=HERE/'pilot.json'
    d=read(f)
    expected=[v for _,v in pilot_inputs()]
    require(d['start']==register(False) and d['n']==48 and d['entries']==object_sha(expected)
            and [v['i'] for v in d['groups']]==list(range(0,len(expected),N)) and
            all(t['hash']==object_sha(expected[t['i']:t['i']+N]) for t in d['groups']),
            'Pilot could not be reproduced')
    return sha(f),d['device']


def examples(rows):
    """Check both sentinels, last control, longest input and scattered items in the same run."""
    indices={0,1,len(rows)-1}
    seq=range(2,len(rows)-1)
    indices.add(max(seq,key=lambda j:len(rows[j]['text'])+sum(len(p['answer']) for p in rows[j]['evidence'])))
    for first in range(2,len(rows)-1,CADENCE):
        i=min(range(first,min(len(rows)-1,first+CADENCE)),key=lambda j:order('spot',rows[j]['id']))
        indices.add(i)
    return sorted(indices)


def setup(name,create):
    require(name in TARGETS,'Not a prospective phase')
    root=HERE/name
    live=RUN/'dc'/name/SIG
    original=live/'journal'
    rows=documents(name)
    tests=controls()
    docs=[*tests[:2],*rows,tests[-1]]
    with location(name) as m:
        data,stage=m.open_rows(name)
    require(data==rows and (live.parent/'NLI/lock.json').is_file(),'Unexpected input or stage')
    approval,device=admitted()
    reg=root/'request.json'
    if create and not reg.exists():
        require(not original.exists() and not (live/'lock.json').exists(),'Reader already started')
    request=stamp(reg,dict(stage=stage,pilot=approval,rows=len(docs),spots=examples(docs),
                         name=name,signal=SIG),create)
    return docs,root,request,device


def execute(name):
    docs,root,reg,device=setup(name,True)
    checks=examples(docs)
    with session() as live:
        require(live[-1]==device,'Hardware mapping changed')
        for i in range(0,len(docs),N):
            rows=docs[i:i+N]
            p=root/'chunks'/f'{i:06d}.json'
            if p.exists():
                info=read(p)
                require(info['request']==reg and info['inputs']==object_sha(rows),'Checkpoint drift')
                if i and not set(checks).intersection(range(i,i+len(rows))):
                    continue
            entries,values,timing=read_group(live,rows)
            ref={}
            for j,row in enumerate(rows):
                if i+j in checks:
                    ref[str(i+j)]=check_one(live,row,values[2*j:2*j+2])
            if p.exists():
                require(entries==info['values'],'Restart changed a control')
                continue
            put(p,dict(request=reg,inputs=object_sha(rows),index=i,values=entries,spot=ref,
                       observed=object_sha(values),utc=now(),**timing))
            count=i+len(entries)
            if not i or count%(N*20)==0 or count==len(docs):
                print(now(),name,count,'/',len(docs),round(timing['duration']/len(rows),4),flush=True)
    verify_chunks(name,True)


def check_groups(docs,root,reg):
    checked=[]
    groups=[]
    times=0.
    refs=0.
    final=[]
    for i in range(0,len(docs),N):
        p=root/'chunks'/f'{i:06d}.json'
        g=read(p)
        rows=docs[i:i+N]
        require(g['index']==i and g['request']==reg and g['inputs']==object_sha(rows)
             and g['duration']>0 and g['peak']>0 and len(g['tokens'])==2*len(rows)
             and all(0<j<8192 for j in g['tokens']) and len(g['observed'])==64,'Corrupt group')
        checked.extend(int(v) for v in g['spot'])
        require(all(i<=int(j)<i+len(rows) and v>0 for j,v in g['spot'].items()),'Control bounds')
        times+=g['duration']
        refs+=sum(g['spot'].values())
        sig=sha(p)
        groups.append(sig)
        for r,out in zip(rows,g['values'],strict=True):
            require(r['id']==out['id'] and set(out)=={'id',*KEYS},'Row IDs changed')
            final.append(dict(input=object_sha(r),value=out,utc=g['utc'],
                          execution='layerwise-single',chunk=sig,seconds=g['duration']/len(rows)))
    require(len(groups)==len(list((root/'chunks').glob('*.json'))) and
        sorted(checked)==examples(docs) and len(final)==len(docs),'Unexpected coverage')
    return final,dict(rows=len(final),checked=len(checked),groups=len(groups),digest=object_sha(groups),
                     request=reg,seconds=times,reference_seconds=refs)


def verify_chunks(name,write=False):
    docs,root,reg,_=setup(name,False)
    final,summary=check_groups(docs,root,reg)
    with location(name) as m:
        width=len(current_head()['model']['normalization']['Q4']['mean'])
        for rec in final:
            m.validate(SIG,rec['value'],width)
        m.stable(SIG,[r['value'] for r in final])
    digest=stamp(root/'reviewed.json',summary,write)
    return final,summary,digest


def publish_local(name,write):
    """Write only a fully validated panel into its fresh local measurement journal."""
    records,summary,digest=verify_chunks(name)
    folder=RUN/'dc'/name/SIG
    stage=sha(folder.parent/'input.lock.json')
    ok=write and not (folder/'lock.json').exists()
    for i,r in enumerate(records):
        value=dict(stage=stage,signal=SIG,**r)
        p=folder/'journal'/f'{i:06d}.json'
        if ok:
            put(p,value)
        else:
            require(read(p)==value,'Layerwise journal changed')
    with location(name) as m:
        _,lock=m.run(name,SIG,ok)
        if ok:
            require(m.run(name,SIG,False)[1]==lock,'Cannot replay singleton records')
    stamp(HERE/name/'sealed.json',dict(measured=lock,reviewed=digest),write)
    print(name,summary['rows'],summary['checked'],summary['digest'],flush=True)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('op',choices=('plan','check','pilot','admitted','run','verify','finish'))
    cli.add_argument('name',nargs='?',choices=TARGETS)
    args=cli.parse_args()
    action=args.op
    require(bool(args.name)==(action in ('run','verify','finish')),'Incorrect arguments')
    if action in ('plan','check'):
        print(register(action=='plan'))
    elif action=='admitted':
        print(admitted()[0])
    elif action=='pilot':
        with running():
            pilot()
    else:
        if action=='run':
            with running():
                execute(args.name)
        publish_local(args.name,action!='verify')
