"""Train the top four blocks of a private encoder copy. Never change the base snapshot."""
from argparse import ArgumentParser
from collections import Counter
import math
import os
import time
from .core import (RUN, OUT, code, key, keyed, locked, need, now, read, save, sha, stamp)
from .cohort import get
from .inputs import panel, links, packet
from .lexicon import grams
from .models import DIGEST, snapshot
from .pairs import versions, LABELS
from .reader import ANCHORS
from grounding_study.worker import local_core
from retrieval_study.judge import running

FOLDER=RUN/'learning'
FINAL=FOLDER/'top.safetensors'
ORDER='SUR'
SETTINGS=dict(seed=42,lr=2e-5,clip=1.,decay=.01,epochs=3,warm=27,steps=270,
              batch=4,accumulate=4,swaps=160,train_from=8,fp='fp32')
PROGRAMS=['transfer.py','inputs.py','cohort.py','lexicon.py','models.py','pairs.py','reader.py',
          'grounding_study/worker.py','retrieval_study/judge.py']


def learning_data():
    labels,sample=get('fit',True)
    ref=keyed(labels)
    inputs,sig=panel('fit')
    routes,sig2=links('fit')
    need(sig==sig2 and keyed(routes).keys()==ref.keys(),'Broken fit links')
    data=keyed(inputs)
    selected={r['id']:data[r['views']['aligned']] for r in routes}
    records=[(p,ref[q]['truth']) for q,p in selected.items()]
    need(Counter(y for p,y in records)==dict(S=520,R=520,U=240),'Fit class counts')
    # No labels, source locators or metadata in the choice of a donor.
    candidates=sorted(selected,key=lambda i:key('give',i))
    tokens={j:grams(' '.join(selected[j]['passages'])) for j in candidates}
    used=set()
    swaps=[]
    for i in sorted(selected,key=lambda i:key('ask',i)):
        a=selected[i]['text']
        words=grams(a)
        for j in candidates:
            texts=selected[j]['passages']
            k=key(texts)
            if (i!=j and k not in used and not any(len(w)==3 or not w.isdigit()
                                                   for w in words & tokens[j])):
                swaps.append((packet(a,texts),'U'))
                used.add(k)
                break
        if len(swaps)==SETTINGS['swaps']:
            break
    records+=swaps
    need(len(keyed(p for p,y in records))==1440,'Wrong training size')
    return records,dict(sample=sample,materials=sig)


def plan(create):
    records,bound=learning_data()
    spec=dict(code=code(*PROGRAMS),design=sha(OUT/'TRANSFER.md'),model=DIGEST,versions=versions(),
              inputs=bound,order=ORDER,rows=key(records),n=len(records),settings=SETTINGS)
    return records,stamp(FOLDER/'plan.json',spec,create)


def schedule(step):
    w,m=SETTINGS['warm'],SETTINGS['steps']
    need(1<=step<=m,'Outside schedule')
    return SETTINGS['lr']*min(step/w,(m-step+1)/(m-w+1))


def lengths(sizes,budget):
    need(all(s>0 for s in sizes) and budget>=len(sizes),'Cannot cover every passage')
    if not sizes:
        return []
    caps=[0]*len(sizes)
    order=sorted(range(len(sizes)),key=lambda i:(sizes[i],-i))
    for j,i in enumerate(order):
        caps[i]=min(sizes[i],budget//(len(order)-j))
        budget-=caps[i]
    return caps


def pack(tok,r):
    data=tok([r['text'],*r['passages']],add_special_tokens=False,truncation=False)['input_ids']
    q,*parts=data
    sizes=list(map(len,parts))
    available=512-tok.num_special_tokens_to_add(pair=True)-max(0,len(parts)-1)-len(q)
    keep=lengths(sizes,available)
    a=[]
    for j,(seq,n) in enumerate(zip(parts,keep,strict=True)):
        if j:
            a.append(tok.sep_token_id)
        a.extend(seq[:n])
    ids=tok.build_inputs_with_special_tokens(a,q)
    need(q and len(ids)<=512 and ids[-1-len(q):-1]==q,'Missing claim or tokenizer drift')
    return dict(id=r['id'],ids=ids,lengths=sizes,kept=keep)


def tensor(torch,tok,group):
    mx=max(len(x['ids']) for x in group)
    seq=[x['ids']+[tok.pad_token_id]*(mx-len(x['ids'])) for x in group]
    mask=[[1]*len(x['ids'])+[0]*(mx-len(x['ids'])) for x in group]
    return {k:torch.tensor(v,dtype=torch.long,device='cuda') for k,v in
            [('input_ids',seq),('attention_mask',mask)]}


def trainable(name):
    prefix='deberta.encoder.layer.'
    return (name.startswith(('pooler.','classifier.')) or
            (name.startswith(prefix) and int(name[len(prefix):].split('.')[0])>=SETTINGS['train_from']))


def network():
    os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
    import torch
    from transformers import AutoModelForSequenceClassification,AutoTokenizer
    torch.manual_seed(SETTINGS['seed'])
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    path=snapshot('xnli')
    tok=AutoTokenizer.from_pretrained(path,local_files_only=True,trust_remote_code=False)
    model=AutoModelForSequenceClassification.from_pretrained(path,dtype=torch.float32,
            local_files_only=True,trust_remote_code=False,use_safetensors=True).eval().to('cuda')
    need(model.config.id2label==LABELS['xnli'] and len(model.deberta.encoder.layer)==12,'Head drift')
    for k,p in model.named_parameters():
        p.requires_grad_(trainable(k))
    return torch,tok,model


def logits(torch,tok,model,rows):
    need(not model.training,'Expected evaluation mode')
    with torch.inference_mode():
        values=model(**tensor(torch,tok,rows)).logits.float().cpu().tolist()
    need(len(values)==len(rows) and all(len(a)==3 and all(map(math.isfinite,a)) for a in values),
         'Loss of examples or non-finite reading')
    return values


def audit():
    x,digest=locked(FOLDER/'end.json')
    p,sig=locked(FOLDER/'plan.json')
    need(x['plan']==sig and p['settings']==SETTINGS and p['design']==sha(OUT/'TRANSFER.md')
         and p['versions']==versions() and p['model']==DIGEST and sha(FINAL)==x['parameters'],
         'Wrong learned parameters')
    history=read(FOLDER/'history.json')
    need(key(history)==x['training'] and len(history)==SETTINGS['steps']
         and all(h['step']==j and h['lr']==schedule(j) and h['norm']>=0 and h['loss']>=0
                 for j,h in enumerate(history,1)), 'Invalid history')
    return x,digest


def reload(torch,tok,model):
    from safetensors.torch import load_file
    x,digest=audit()
    params=load_file(str(FINAL),device='cpu')
    need(set(params)=={k for k,p in model.named_parameters() if trainable(k)},'Layer mismatch')
    ref=[pack(tok,p) for p in ANCHORS]
    need(x['before']==logits(torch,tok,model,ref),'Different starting outputs')
    model.load_state_dict(params,strict=False)
    need(x['after']==logits(torch,tok,model,ref),'Failed to reload learned outputs')
    return digest

def train_impl():
    records,sig=plan(True)
    if (FOLDER/'end.json').exists():
        return audit()[1]
    torch,tok,model=network()
    refs=[pack(tok,p) for p in ANCHORS]
    before=logits(torch,tok,model,refs)
    inputs=[dict(**pack(tok,r),target=ORDER.index(y)) for r,y in records]
    params=[p for p in model.parameters() if p.requires_grad]
    count=sum(p.numel() for p in params)
    need(25_000_000<count<32_000_000,'Incorrect blocks')
    opt=torch.optim.AdamW(params,lr=SETTINGS['lr'],weight_decay=SETTINGS['decay'],foreach=False)
    B,A=SETTINGS['batch'],SETTINGS['accumulate']
    model.train()
    torch.manual_seed(SETTINGS['seed'])
    begin=now()
    t0=time.perf_counter()
    history=[]
    for epoch in range(SETTINGS['epochs']):
        seq=sorted(inputs,key=lambda p:key('update',epoch,p['id']))
        for i in range(0,len(seq),A*B):
            step=len(history)+1
            rate=schedule(step)
            for group in opt.param_groups:
                group['lr']=rate
            opt.zero_grad(set_to_none=True)
            costs=[]
            for j in range(i,i+A*B,B):
                part=seq[j:j+B]
                targets=torch.tensor([s['target'] for s in part],device='cuda')
                y=model(**tensor(torch,tok,part)).logits
                loss=torch.nn.functional.cross_entropy(y,targets)/A
                loss.backward()
                costs.append(loss.detach())
            norm=torch.nn.utils.clip_grad_norm_(params,SETTINGS['clip'],error_if_nonfinite=True)
            opt.step()
            value=sum(costs).item()
            need(math.isfinite(value),'Nonfinite training')
            history.append(dict(step=step,epoch=epoch+1,loss=value,lr=rate,norm=norm.item(),
                               batch=key([x['id'] for x in seq[i:i+A*B]])))
            if step%15==0 or step==1:
                print(now(),'updates',step,'loss',round(value,3),'s',int(time.perf_counter()-t0),
                      'MiB',torch.cuda.max_memory_allocated()//2**20,flush=True)
    elapsed=time.perf_counter()-t0
    model.eval()
    after=logits(torch,tok,model,refs)
    need(before!=after and len(history)==SETTINGS['steps'],'Interrupted transfer')
    from safetensors.torch import save_file,load_file
    state={k:p.detach().cpu().contiguous() for k,p in model.named_parameters() if p.requires_grad}
    if not FINAL.exists():
        temp=FINAL.with_suffix('.part')
        save_file(state,str(temp))
        temp.rename(FINAL)
    check=load_file(str(FINAL))
    need(set(state)==set(check) and all(torch.equal(state[k],check[k]) for k in state),
         'Different parameter file already exists')
    save(FOLDER/'history.json',history,True)
    info=dict(plan=sig,parameters=sha(FINAL),training=key(history),subset=count,total=sum(
              p.numel() for p in model.parameters()),n=len(inputs),begin=begin,seconds=elapsed,
              peak=torch.cuda.max_memory_allocated(),before=before,after=after,
              truncated=sum(s['lengths']!=s['kept'] for s in inputs),tokens=key(inputs))
    stamp(FOLDER/'end.json',info,True)
    return audit()[1]


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('train','verify','reload'))
    args=cli.parse_args()
    if args.action=='verify':
        need(plan(False)[1]==audit()[0]['plan'],'Inputs changed')
        print(audit()[1])
    else:
        with running(),local_core():
            print(train_impl() if args.action=='train' else reload(*network()))
