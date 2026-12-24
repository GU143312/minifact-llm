"""Recover the exact Snopes inputs used in the prior study. No training or new selection."""
import argparse
from collections import Counter

from alignment_study import shared as old
from .core import (RUN,ROOT,OUT,VOTE,digest_code,doc,save_group,sha,read,require,stamp,unique)

GROUP='snopes_history'
PHASE='claims_test'
MANIFEST='b45f5b168b8936eb931ac69ca771e3b59a118ac0e2315357aa5c8c8e5674738a'
CODES=dict(D='D',C='C',A0='adapt',A1='score',A2='verify')


def prior():
    path=old.OUT/'manifest.json'
    require(sha(path)==MANIFEST,'Changes in previous study')
    files=read(path)['files']
    def locked(name):
        file=old.OUT/'decisions'/(name+'.json')
        require(sha(file)==files[file.relative_to(ROOT).as_posix()],'Old decisions changed')
        return read(file)
    rows=locked(PHASE)
    notes=unique(locked('basis'))
    require(len(unique(rows))==881 and len(notes)==244 and
             {r['id'] for r in rows if not r['extra'] and 'review' not in r}==notes.keys(),
             'Wrong review coverage')
    return rows,notes


def records(create=False):
    from .inference import plan
    src=old.inputs(PHASE)
    truths=old.key(PHASE)['rows']
    historic,notes=prior()
    ids=unique(src)
    packets={}
    references=[]
    used=set()
    for i,(ref,public) in enumerate(zip(truths,historic,strict=True),1):
        require(old.order('public',ref['id'])[:16]==public['id'] and ref['label']==public['truth']
                 and ref['group']==public['group'] and ref['extra']==public['extra'],
                 'Old case alignment failed')
        labels={}
        for field,view in [('doc','main'),('swap','changed')]:
            if field not in ref:
                continue
            raw=ids[ref[field]]
            original=ids[ref['doc']]
            require(raw['text']==original['text'] and raw['context']==original['context'] and
                     (field=='doc' or raw['evidence']!=original['evidence']),'Changed statement or missing swap')
            r=doc(raw['text'],raw['evidence'],raw['context'])
            labels[view]=r['id']
            require(r['id'] not in packets and ref[field] not in used,'Duplicate old packet')
            packets[r['id']]=r
            used.add(ref[field])
        require(set(labels)==({'main'} if ref['extra'] else {'main','changed'}),'Swap cohort drift')
        references.append(dict(id=i,cases=labels))
    require(used==ids.keys() and len(used)==1185 and len({r['text'] for r in src})==881,
            'Incomplete regression replay')
    require(Counter((t['extra'],VOTE[t['truth']]) for t in historic)==
            {(False,'S'):152,(False,'R'):152,(True,'R'):577},'Prior sample size mismatch')
    data=save_group(GROUP,packets,references,create)
    return stamp(RUN/'data'/(GROUP+'.lock.json'),dict(data=data,prior=MANIFEST,
          inputs=old.sealed(PHASE),study=sha(OUT/'REGRESSION.md'),model=plan(),
          stages=['extract','flat','guided'],rules=CODES,code=digest_code('archive_inputs.py'),
          initial=sha(RUN/'automatic.lock.json'),known=sha(RUN/'generated/news/guided/sealed.json')),create)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('action',choices=['prepare','verify'])
    print(records(parser.parse_args().action=='prepare'))
