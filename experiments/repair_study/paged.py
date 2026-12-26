"""Bound the host working set without changing any decoder or projection operation.

Only an input row cache and one transfer buffer persist. The same Reader.forward
is used unmodified, including its blocking host-to-device copies. In particular,
the scratch tensor must never be returned to a caller that retains a host view.
"""
from argparse import ArgumentParser
from contextlib import contextmanager,ExitStack
from functools import lru_cache
import json
import math
import os
import random
from pathlib import Path
from direct_study.readings import label_ids
from grounding_study.worker import local_core
from retrieval_study.judge import running
from runtime_sdpa_math import precision_context
from .shared import need,code,read,key,stamp,locked
from . import streaming as core,preflight,weights

PREFIX=core.PREFIX
PROOF=preflight.AREA/'paged.json'
CACHE=16384
LIMIT=256*1024*1024
TYPES={'F32':4,'BF16':2}


def header(fp):
    """Validate the byte ranges even though the files are already SHA-checked."""
    size=fp.seek(0,2)
    fp.seek(0)
    n=int.from_bytes(fp.read(8),'little')
    need(0<n<min(size-8,1<<25),'Corrupt header length')
    info=json.loads(fp.read(n))
    out={}
    last=0
    for name,v in sorted(((k,x) for k,x in info.items() if k!='__metadata__'),
                        key=lambda kv:kv[1]['data_offsets'][0]):
        a,b=v['data_offsets']
        z=TYPES[v['dtype']]
        shape=tuple(v['shape'])
        need(all(isinstance(i,int) and i>0 for i in shape) and a==last and
             a+math.prod(shape)*z==b and 8+n+b<=size,'Corrupt offsets')
        out[name]=(fp,8+n+a,shape,v['dtype'])
        last=b
    need(8+n+last==size,'Unexpected data at end of shard')
    return out


def catalogue(root,stack):
    index=read(root/'model.safetensors.index.json')['weight_map']
    parts={k:v for k,v in index.items() if k=='lm_head.weight' or k.startswith(PREFIX)}
    valid={f['name'] for f in weights.specification()['files']}
    table={}
    for name in sorted(set(parts.values())):
        need(Path(name).name==name and name in valid,'Wrong shard')
        info=header(stack.enter_context((root/name).open('rb',buffering=0)))
        for k in [i for i,v in parts.items() if v==name]:
            table[k]=info[k]
    names=core.mapping(parts)
    need(set(table)=={'lm_head.weight',PREFIX+'norm.weight',PREFIX+'embed_tokens.weight'}|
         {w for mapping in names.values() for w in mapping.values()},'Unknown parameters')
    return names,table


class Rows:
    def __init__(self,spec,reader):
        fp,offset,self.shape,tag=spec
        self.reader=reader
        self.torch=t=reader.torch
        self.dtype=t.bfloat16
        need(tag=='BF16' and len(self.shape)==2,'Bad projection')
        self.stride=self.shape[1]*2
        self.fp,self.offset=fp,offset

        @lru_cache(maxsize=CACHE)
        def raw(i):
            need(0<=i<self.shape[0],'Invalid token')
            fp.seek(offset+i*self.stride)
            b=fp.read(self.stride)
            need(len(b)==self.stride,'Short input row')
            return b
        self.raw=raw

    def index_select(self,dim,idx):
        need(dim==0 and idx.ndim==1 and idx.numel()>0,'Invalid gather')
        data=bytearray().join(self.raw(i) for i in idx.tolist())
        return self.torch.frombuffer(data,dtype=self.dtype).reshape(-1,self.shape[1])

    def __getitem__(self,selection):
        a,b,step=selection.indices(self.shape[0])
        need(step==1 and a<b,'Unexpected chunk')
        return self.reader.buffer(self.fp,self.offset+a*self.stride,(b-a,self.shape[1]),'BF16')


class Engine(core.Reader):
    def __init__(self,root,stack,torch):
        from transformers import AutoConfig,AutoTokenizer
        from transformers.models.qwen3_5 import modeling_qwen3_5 as model
        self.family=core.LARGE
        self.torch,self.model=torch,model
        self.tokenizer=AutoTokenizer.from_pretrained(str(root),use_fast=True,local_files_only=True)
        self.cfg=cfg=AutoConfig.from_pretrained(str(root),local_files_only=True).text_config
        cfg._attn_implementation='sdpa'
        self.meta=dict(label_ids=label_ids(self.tokenizer),hidden_size=cfg.hidden_size)
        self.names,self.spec=catalogue(root,stack)
        need(sorted(self.names)==list(range(cfg.num_hidden_layers)) and
             0<core.KEEP<cfg.num_hidden_layers,'Changed layers')
        self.scratch=torch.empty(LIMIT,dtype=torch.uint8,pin_memory=True)
        self.emb=Rows(self.spec[PREFIX+'embed_tokens.weight'],self)
        self.head=Rows(self.spec['lm_head.weight'],self)
        need(self.emb.shape==self.head.shape==(cfg.vocab_size,cfg.hidden_size) and
             cfg.hidden_size==4096,'Embedding geometry')
        self.rotary=model.Qwen3_5TextRotaryEmbedding(cfg).to('cuda:0')
        with torch.device('meta'):
            self.norm=model.Qwen3_5RMSNorm(cfg.hidden_size,eps=cfg.rms_norm_eps)
        self.norm.load_state_dict(dict(weight=self.device(PREFIX+'norm.weight')),strict=True,assign=True)
        self.norm.eval()
        self.present=[self.layer(i) for i in range(core.KEEP)]
        self.assert_state()

    def buffer(self,fp,offset,shape,tag):
        n=math.prod(shape)*TYPES[tag]
        need(0<n<=LIMIT,'Unexpected tensor size')
        x=self.scratch[:n]
        fp.seek(offset)
        need(fp.readinto(memoryview(x.numpy()))==n,'Short tensor')
        return x.view(self.torch.float32 if tag=='F32' else self.torch.bfloat16).view(shape)

    def tensor(self,name):
        return self.buffer(*self.spec[name])


@contextmanager
def session():
    os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
    import torch
    random.seed(42)
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    with ExitStack() as stack,torch.inference_mode(),precision_context():
        engine=Engine(core.base(core.LARGE),stack,torch)
        yield engine
        engine.assert_state()
        engine.emb.raw.cache_clear()
        engine.emb=engine.head=None


def design():
    plan,ref=preflight.certificate(core.LARGE)
    return dict(code=code('paged.py',*preflight.FILES),baseline=ref,readings=plan['readings'],
                n=plan['n'],checks=plan['checked'],limit=LIMIT,cache=CACHE),plan


def verify():
    info,ref=locked(PROOF)
    spec,v=design()
    need(all(info[k]==value for k,value in spec.items()) and
         info['peak_rss']>0 and info['grouped']['seconds']>0 and info['reverse']['seconds']>0
         and info['single_seconds']>0 and info['versions']==v['versions'],'Host reader drift')
    return ref


def test():
    import psutil
    spec,v=design()
    need(weights.snapshot()==v['weights'],'Weight drift')
    ask=preflight.setup()[0]
    with running(),local_core(),session() as engine:
        need(engine.meta==v['metadata'] and engine.torch.cuda.get_device_name(0)==v['gpu']
             and preflight.env()==v['versions'],'Changed environment')
        y,t=engine.messages(ask)
        need(len(y)==spec['n'] and key(y)==spec['readings'],'Grouped result changed')
        print('grouped',t,flush=True)
        single=0.
        for j in spec['checks']:
            one,q=engine.messages(ask[j:j+1])
            need(one==y[j:j+1],'Individual result changed')
            single+=q['seconds']
        z,u=engine.messages(ask[::-1])
        need(z[::-1]==y,'Reordering changed result')
        mem=psutil.Process().memory_info()
        peak=getattr(mem,'peak_wset',mem.rss)
        print('reverse',u,'working MiB',peak//2**20,flush=True)
    stamp(PROOF,dict(**spec,grouped=t,reverse=u,single_seconds=single,
          peak_rss=peak,versions=preflight.env()),True)
    return verify()


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('large','verify'))
    cli.add_argument('op',choices=('test',))
    print(test() if cli.parse_args().mode=='large' else verify())
