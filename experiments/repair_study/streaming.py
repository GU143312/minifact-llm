"""Read the frozen language-only checkpoint on a small GPU.

Layers are constructed on meta, then assigned all original tensors by exact name.
The resident subset is shared across requests. All other layers are released in turn.
Only the requested token rows are transferred for the embedding. The last projection
uses the full vocabulary, with no padding of sequences or sharing of hidden states.
"""
import base64
from contextlib import ExitStack,contextmanager
import os
import random
import time
from types import SimpleNamespace
from direct_study.reader import EXPECTED_STATE,state,source,spec_for
from direct_study.readings import encode,label_ids,TOKENS,validate_features
from runtime_sdpa_math import precision_context
from .shared import need,read,key
from . import weights

PREFIX='model.language_model.'
KEEP=7
VOCAB=32768
SMALL='q35_4'
LARGE='q35_9'


def base(family):
    need(family in (SMALL,LARGE),'Unexpected family')
    if family==LARGE:
        return weights.DIR
    return source(dict(family=family,checkpoint=spec_for(family)),verify=True)


def mapping(paths):
    parts={}
    for p in paths:
        if p.startswith(PREFIX+'layers.'):
            a,tail=p[len(PREFIX+'layers.'):].split('.',1)
            parts.setdefault(int(a),{})[tail]=p
    return parts


class Reader:
    def __init__(self,root,family,stack,torch,keep):
        from transformers import AutoConfig,AutoTokenizer
        from transformers.models.qwen3_5 import modeling_qwen3_5 as model
        from safetensors import safe_open
        self.torch=torch
        self.model=model
        self.family=family
        self.tokenizer=AutoTokenizer.from_pretrained(str(root),use_fast=True,local_files_only=True)
        self.cfg=cfg=AutoConfig.from_pretrained(str(root),local_files_only=True).text_config
        cfg._attn_implementation='sdpa'
        self.meta=dict(label_ids=label_ids(self.tokenizer),hidden_size=cfg.hidden_size)
        need(self.meta['hidden_size']==(4096 if family==LARGE else 2560),'Hidden size')
        indexed=read(root/'model.safetensors.index.json')['weight_map']
        self.index={k:v for k,v in indexed.items() if k.startswith(PREFIX) or k=='lm_head.weight'}
        self.buffers={k:stack.enter_context(safe_open(str(root/k),framework='pt',device='cpu'))
                      for k in sorted(set(self.index.values()))}
        self.names=mapping(self.index)
        need(sorted(self.names)==list(range(cfg.num_hidden_layers)) and 0<=keep<cfg.num_hidden_layers,
             'Changed layers')
        keys={'lm_head.weight'} if family==LARGE else set()
        need(set(self.index)==keys|{PREFIX+'norm.weight',PREFIX+'embed_tokens.weight'}|
             set(w for values in self.names.values() for w in values.values()),'Unknown parameters')
        self.emb=self.tensor(PREFIX+'embed_tokens.weight')
        self.head=self.tensor('lm_head.weight') if keys else self.emb
        need(list(self.head.shape)==[cfg.vocab_size,cfg.hidden_size] and self.head.shape==self.emb.shape
             and self.head.dtype==self.emb.dtype==torch.bfloat16,'Embedding geometry')
        self.rotary=model.Qwen3_5TextRotaryEmbedding(cfg).to('cuda:0')
        with torch.device('meta'):
            self.norm=model.Qwen3_5RMSNorm(cfg.hidden_size,eps=cfg.rms_norm_eps)
        self.norm.load_state_dict(dict(weight=self.device(PREFIX+'norm.weight')),strict=True,assign=True)
        self.norm.eval()
        self.present=[self.layer(i) for i in range(keep)]
        self.assert_state()

    def assert_state(self):
        engine=SimpleNamespace(model=SimpleNamespace(config=self.cfg))
        need(state(engine,self.torch)==EXPECTED_STATE,'Changed precision')

    def tensor(self,name):
        return self.buffers[self.index[name]].get_tensor(name)

    def device(self,name):
        return self.tensor(name).to(device='cuda:0',dtype=self.torch.bfloat16)

    def layer(self,i):
        with self.torch.device('meta'):
            layer=self.model.Qwen3_5DecoderLayer(self.cfg,layer_idx=i)
        params={k:self.device(full) for k,full in self.names[i].items()}
        layer.load_state_dict(params,assign=True,strict=True)
        need(all(p.is_cuda and p.dtype==self.torch.bfloat16 for p in layer.parameters()),'Invalid assignment')
        return layer.eval()

    def initial(self,seq):
        t=self.torch
        indices=t.tensor(seq,dtype=t.long)
        h=self.emb.index_select(0,indices).unsqueeze(0).to('cuda:0')
        pos=t.arange(len(seq),device=h.device).view(1,1,-1).expand(4,1,-1)
        p=pos[0]
        params=dict(config=self.cfg,inputs_embeds=h,
                    attention_mask=t.ones((1,len(seq)),dtype=t.long,device=h.device),
                    cache=None,position_ids=p)
        masks={'full_attention':self.model.create_causal_mask(**params),
               'linear_attention':self.model.create_recurrent_attention_mask(**params)}
        return [h,self.rotary(h,pos[1:]),p,masks]

    def projection(self,items):
        t=self.torch
        outs=[[] for _ in items]
        for start in range(0,self.head.shape[0],VOCAB):
            w=self.head[start:start+VOCAB].to('cuda:0')
            for (h,*_),ls in zip(items,outs,strict=True):
                ls.append(t.nn.functional.linear(h,w)[0,-1])
            del w
        results=[]
        for (h,*_),ls in zip(items,outs,strict=True):
            full=t.log_softmax(t.cat(ls).float(),dim=-1)
            need(full.numel()==self.cfg.vocab_size and t.isfinite(full).all().item(),'Bad vocabulary')
            lp=dict(zip(TOKENS,full[list(self.meta['label_ids'].values())].cpu().tolist(),strict=True))
            top=full.argmax().item()
            raw=h[0,-1].float().cpu().numpy().astype('<f4',copy=False).tobytes()
            results.append(dict(lp=lp,top_id=top,top_lp=full[top].item(),
                           hidden_f32=base64.b64encode(raw).decode('ascii')))
        return results

    def forward(self,sequences):
        t=self.torch
        need(sequences and all(0<len(v)<8192 for v in sequences),'Missing or long sequence')
        t.cuda.synchronize()
        t.cuda.reset_peak_memory_stats()
        start=time.perf_counter()
        items=[self.initial(seq) for seq in sequences]
        for i,kind in enumerate(self.cfg.layer_types):
            layer=self.present[i] if i<len(self.present) else self.layer(i)
            for item in items:
                h,embedding,pos,masks=item
                item[0]=layer(h,position_embeddings=embedding,position_ids=pos,
                       attention_mask=masks[kind],cache=None,use_cache=False)
            del layer
        for item in items:
            item[0]=self.model.slice_logits_to_keep(self.norm(item[0]),1)
        results=self.projection(items)
        t.cuda.synchronize()
        elapsed=time.perf_counter()-start
        peak=t.cuda.max_memory_allocated()
        for value in results:
            validate_features(dict(value,seconds=elapsed,peak_bytes=peak),self.meta)
        self.assert_state()
        return results,dict(peak=peak,seconds=elapsed)

    def messages(self,msgs):
        sequences=[encode(self.tokenizer,m,self.family) for m in msgs]
        out,stats=self.forward(sequences)
        return [dict(**r,n=len(s),prompt=key(s)) for r,s in zip(out,sequences,strict=True)],stats


@contextmanager
def session(family,keep=KEEP):
    os.environ['CUBLAS_WORKSPACE_CONFIG']=':4096:8'
    import torch
    random.seed(42)
    torch.manual_seed(42)
    torch.cuda.manual_seed_all(42)
    torch.use_deterministic_algorithms(True)
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    with ExitStack() as stack,torch.inference_mode(),precision_context():
        root=base(family)
        engine=Reader(root,family,stack,torch,keep)
        yield engine
        engine.assert_state()
