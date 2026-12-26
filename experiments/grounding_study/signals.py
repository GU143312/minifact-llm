"""Verify the old readers and recover their hidden-state blocks in original packet order."""
from dataclasses import dataclass
import numpy as np

from alignment_study import roles
from direct_study.learner import predict
from direct_study.predict import BUNDLE
from .core import (BASE,VERDICT,bind,location,documents,sha,require,read,keyed,
                   object_sha)

ARCHIVE=BASE/'evidence_20261214/quantities/caution'
C_LOCK='b93c854b88414cc2520be4a665c32f073cd6843b61e4dbe4b1a41d3c724b079a'
C_ANS='28c6ee3ff01b4da5df6f9e4f4a38b71a02a3fd567571dffea5bb5a1dfee71990'
A_LOCK='abb1d3f629ffad25dfae8169f4b23a8ec99a852579683989b0fbb4ffb7ee5ce2'
A_FIT='a5c8260d6c60af6fe2212128e8d98f02f134fe8108b23cebe0994476e5da2cc3'
D_FIT='2bd605500150c7c8dda433e499c19cba7d2702a0ae3c44bf939c9460b019e62f'


def anchors():
    grid=roles.DIR/'choice.json'
    head=roles.DIR/'heads.json'
    require(sha(BUNDLE)==D_FIT and sha(grid)==A_LOCK and sha(head)==A_FIT,'Reference model changed')
    source=read(grid)
    cut=source['selected']['adapt']
    require(source['readout']==A_FIT and cut['low']==cut['high']==0,'Unexpected A0 boundary')
    return read(head)['adapt']


def signed(value):
    return 'S' if value>0 else 'R'


def nli(row):
    # Joint NLI signal. High neutral due to length deferral is tracked separately.
    a,b=row[4:6]
    values=[float(a),float(b),max(0.,1.-float(a)-float(b))]
    best=max(values)
    return 'SRU'[values.index(best)] if values.count(best)==1 else 'U'


@dataclass
class Bank:
    rows:list
    blocks:dict
    decisions:list
    digest:str

    def __post_init__(self):
        self.pos={r['id']:i for i,r in enumerate(self.rows)}
        require(len(self.pos)==len(self.rows)==len(self.decisions) and
            [r['id'] for r in self.rows]==[r['id'] for r in self.decisions] and
            list(self.blocks)==['scores','Q4','R4'] and
            all(v.shape[0]==len(self.pos) for v in self.blocks.values()),'Reader order changed')
        self.a=predict(self.blocks,anchors())

    def baseline(self):
        out={}
        for i,d in enumerate(self.decisions):
            out[d['id']]=dict(D=VERDICT[d['baseline']],C=VERDICT[d['experimental']],
                A=signed(self.a[i]),N=nli(self.blocks['scores'][i]))
        return out

    def take(self,keys):
        use=[self.pos[key] for key in keys]
        return {k:np.asarray(v[use],dtype='float64') for k,v in self.blocks.items()}


def read_bank(name):
    with location(name) as m:
        from .core import metadata
        docs=documents(name)
        fp=bind(['grounding_study/core.py','grounding_study/measure.py','retrieval_study/judge.py'])
        m.register(name,docs,dict(plan=metadata(name)[1],code=fp))
        return Bank(*m.reconstruct(name))


def contrast(full,absent,empty):
    require(list(full)==list(absent)==list(empty) and
            all(v.ndim==2 and v.shape==absent[k].shape==empty[k].shape for k,v in full.items()),
            'Mismatched comparison tensors')
    return {k:v-.5*(absent[k]+empty[k]) for k,v in full.items()}


def prior_bank():
    from evidence_study import measure
    require(sha(ARCHIVE/'DC.lock.json')==C_LOCK and sha(ARCHIVE/'answers.json')==C_ANS,
            'Prior comparison records changed')
    orig=measure.RUN,measure.ALLOWED
    try:
        measure.RUN,measure.ALLOWED=ARCHIVE.parent,('caution',)
        p=Bank(*measure.reconstruct('caution'))
    finally:
        measure.RUN,measure.ALLOWED=orig
    lab=keyed(read(ARCHIVE/'answers.json'))
    require(p.digest==C_LOCK and len(lab)==len(p.pos)==1342 and
            all(lab[x['id']]['digest']==object_sha(x) for x in p.rows),'Prior record mismatch')
    return p,[lab[x['id']] for x in p.rows]
