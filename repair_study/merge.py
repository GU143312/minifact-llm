"""Render the union of visible passages; no labels or reference locations."""
from argparse import ArgumentParser
from contextlib import contextmanager
from record_study import inputs,reader
from . import material
from .routing import workspace
from .shared import (OUT,TRAIN,GROUPS,need,keyed)

DESIGN=OUT/'READER.md'
PROMPTS={
 'direct':reader.PRE+'先核对支持这个说法必须成立的各件事，尤其是主体、发生时间和范围。'
   '同一对象的金额可以换算，但人次和人数、当月和累计、百分比和百分点不能互换。'
   '全部关键条件有依据选 TRUE，有明确相反事实选 FALSE，仍有缺口选 UNKNOWN。',
 'match':reader.PRE+'寻找一处足以推翻原句的事实。先看材料是否与原句对应同一事件和参照期，'
   '区别计划和实际、引用和事实。不同时间或统计范围可以同时成立。'
   '确有冲突才选 FALSE，整句有依据选 TRUE，仅缺信息或不确定选 UNKNOWN。'}
UNION='both_'


def merge(sources):
    need(1<=len(sources)<=4 and all(type(x) is str and x.strip() for x in sources),'Bad source list')
    parts=list(dict.fromkeys(sources))
    kept=[s for s in parts if not any(s!=t and s in t for t in parts)]
    need(kept and all(any(x in y for y in kept) for x in sources),'Lost material')
    return kept


def build(name,make):
    log,ref=material.rows(name)
    with workspace():
        packets,up=inputs.panel('expanded_'+name)
        routes,link=inputs.links('expanded_'+name)
        need(ref==up==link,'Unmatched origins')
        lookup=keyed(packets)
        combined=[]
        for r in routes:
            uid=r['id']
            c=lookup[r['views']['updated']]
            prior=[p['text'] for group in ('A','C') for p in log[uid][group]]
            need(c['passages']==prior[2:],'Different supplements')
            packet=inputs.packet(c['text'],merge(prior))
            combined.append((uid,dict(joint=packet)))
        return inputs.write_panel(UNION+name,combined,dict(added=up),['repair_study/merge.py'],make)


@contextmanager
def questions():
    before=reader.PROMPTS
    try:
        reader.PROMPTS=PROMPTS
        yield
    finally:
        reader.PROMPTS=before


def measure(title,make=False):
    need(title in [UNION+k for k in TRAIN+GROUPS] or title.startswith('probe_'),'Unknown challenge')
    with workspace(),questions():
        if make:
            return reader.produce(title)
        return reader.collect(title)


def attach(title,original,make):
    with workspace():
        raw,sig=inputs.panel(original)
        paths,p=inputs.links(original)
        lookup=keyed(raw)
        need(sig==p,'Missing input group')
        result=[]
        for r in paths:
            result.append((r['id'],{k:inputs.packet(lookup[v]['text'],merge(lookup[v]['passages']))
                                     for k,v in r['views'].items()}))
        return inputs.write_panel(title,result,dict(experiment=sig),['repair_study/merge.py'],make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('name')
    p.add_argument('step',choices=('material','probe','prompt'))
    p.add_argument('action',choices=('create','verify'))
    a=p.parse_args()
    make=a.action=='create'
    if a.step=='material':
        need(a.name in TRAIN+GROUPS,'Unknown group')
        print(build(a.name,make))
    elif a.step=='probe':
        need(a.name.isidentifier(),'Unknown trial')
        print(attach('probe_'+a.name,a.name,make))
    else:
        s=measure(a.name,make)
        print(s if make else s[1])
