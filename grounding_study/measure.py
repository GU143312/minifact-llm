"""Reuse the two unchanged reference systems. This module never reads outcomes."""
import argparse
from retrieval_study.judge import running
from .core import RUN,location,metadata,documents,require,sha,read,bind,keyed,object_sha


def execute(name,action):
    docs=documents(name)
    plan=metadata(name)[1]
    fingerprint=bind(['grounding_study/core.py','grounding_study/measure.py','retrieval_study/judge.py'])
    with location(name) as m, running():
        spec=dict(plan=plan,code=fingerprint)
        receipt=m.register(name,docs,spec,action=='prepare')
        if action in ('prepare','check'):
            return dict(seal=receipt,packets=len(docs))
        if action in m.SIGNALS:
            _,first=m.run(name,action,True)
            require(first==m.run(name,action,False)[1],'Inconsistent measurement')
            return first
        require(action in ('seal','verify'),'Unknown measurement')
        return m.reconstruct(name,action=='seal')[-1]


def read_dc(name):
    root=RUN/'dc'/name
    lock=read(root/'DC.lock.json')
    data=read(root/'DC.json')
    require(lock['cases']==object_sha(data) and sha(root/'input.lock.json')==lock['stage'] and
            read(root/'inputs.json')==documents(name),'Inconsistent D/C lock')
    return keyed(data)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('name')
    ap.add_argument('operation',choices=['prepare','check','baseline','NLI','newer','seal','verify'])
    args=ap.parse_args()
    print(execute(args.name,args.operation),flush=True)
