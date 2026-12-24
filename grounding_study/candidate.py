"""A shared readout, trained only on historical examples and the designated fitting split."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from math import isfinite
import numpy as np

from direct_study.learner import train, predict
from direct_study.overlap import terms
from .core import (labels, keyed, require, T, F, U, EMPTY,
                   RUN, stamp, save, object_sha, metadata)
from .views import ABSENT
from .signals import read_bank, prior_bank, contrast, signed
from . import pools

DIR=RUN/'method'
GATES=('off','joint','uncertain','learned')
CUTS=(-.12,-.06,0.,.06,.12)
BANDS=(0.,.06)
READERS=('D','C','A','N')
TRIALS=('X','raw','no_edit','no_news','no_gate','no_band','equal','article','edits','passage','statement')
NEWS_VIEWS=('lex','focus','sham')


@dataclass
class Triples:
    bank:object
    ctrl:object
    ids:list
    masked:list
    bare:list

    def arrays(self):
        require(len(self.ids)==len(self.masked)==len(self.bare)>0,'Unaligned controls')
        for a,b,c in zip(self.ids,self.masked,self.bare,strict=True):
            full=self.bank.rows[self.bank.pos[a]]
            m=self.ctrl.rows[self.ctrl.pos[b]]
            blank=self.ctrl.rows[self.ctrl.pos[c]]
            require(full['text']==blank['text'] and m['text']==ABSENT and
                    m['evidence']==full['evidence'] and [e['answer'] for e in blank['evidence']]==[EMPTY]
                    and full['context']==m['context']==blank['context'],'Incorrect ablation pair')
        x=self.bank.take(self.ids)
        m=self.ctrl.take(self.masked)
        b=self.ctrl.take(self.bare)
        return x,m,b,contrast(x,m,b)


def news(bank,index,view):
    require(view in NEWS_VIEWS,'Missing ablation')
    rows=keyed(index)
    def mask(r):
        if view=='sham':
            return rows[r['donor']]['cases']['masked']
        return r['cases']['lex_masked' if view=='lex' else 'masked']
    return Triples(bank,bank,[r['cases'][view] for r in index],
                   [mask(r) for r in index],[r['cases']['bare'] for r in index])


def controls(bank,other,index):
    require(set(keyed(index))==set(bank.pos),'Control cases changed')
    return Triples(bank,other,[r['id'] for r in index],
                   [r['cases']['masked'] for r in index],[r['cases']['bare'] for r in index])


def estimate(blocks,goal):
    require(set(goal)=={T,F},'Need both labels')
    return train(blocks,['one']*len(goal),goal)


def learn(past,y,triples,goal):
    groups=defaultdict(list)
    for r in y:
        groups[r['event']].append(r['truth'])
    require(Counter(tuple(sorted(v)) for v in groups.values())=={
        tuple(sorted((F,T))):571,tuple(sorted((U,T))):100},'Old pairs changed')
    keep=[r for r in y if F in groups[r['event']]]
    edits=estimate(past.take([r['id'] for r in keep]),[r['truth'] for r in keep])
    lack=estimate(dict(scores=past.take([r['id'] for r in y])['scores']),
                  [T if r['truth']==U else F for r in y])
    x,m,b,h=triples.arrays()
    require(Counter(goal)=={T:96,F:96},'Unexpected fitting split')
    return dict(edits=edits,lack=lack,article=estimate(x,goal),delta=estimate(h,goal),
                passage=estimate(m,goal),statement=estimate(b,goal))


def fit(registration,write):
    prior,y=prior_bank()
    bank=read_bank('fit')
    index=labels('fit')
    ref=keyed(pools.get('fit',True))
    require(set(ref)==set(keyed(index)) and all(r['panel']=='balanced' for r in ref.values()),
            'Wrong input to fit')
    targets=[{'S':T,'R':F}[ref[r['id']]['truth']] for r in index]
    models=learn(prior,y,news(bank,index,'focus'),targets)
    digest=save(DIR/'models.json',models,write)
    return models,stamp(DIR/'fit.json',dict(plan=registration,old=prior.digest,bank=bank.digest,
        files=[pools.plan('fit')[1],metadata('fit')[1]],model=digest,
        rows=object_sha([[r['id'],v] for r,v in zip(index,targets,strict=True)])),write)


def readings(models,triples):
    x,m,b,h=triples.arrays()
    bank=triples.bank
    base=bank.baseline()
    values={k:predict(blocks,models[k]) for k,blocks in (
        ('edits',x),('article',x),('delta',h),('passage',m),
        ('statement',b),('lack',dict(scores=x['scores'])))}
    scores=[]
    for i,pid in enumerate(triples.ids):
        j=bank.pos[pid]
        source=bank.rows[j]
        st=terms(source['text'])
        ev=terms(' '.join(r['answer'] for r in source['evidence']))
        pair=x['scores'][i]
        z={k:float(v[i]) for k,v in values.items()}
        z.update(c=float(bank.decisions[j]['score']),a=float(bank.a[j]),
                 neutral=float(max(0.,1.-pair[4]-pair[5])))
        require(all(isfinite(v) for v in z.values()),'Nonfinite reading')
        scores.append(dict(id=pid,reference=base[pid],signal=z,linked=bool(st & ev)))
    return scores


def components(s):
    h=s['signal']
    a,c,d,e=h['a'],h['c'],h['delta'],h['edits']
    return dict(X=(a+c+d+e)/4,raw=(a+c+h['article']+e)/4,
                no_edit=(a+c+d)/3,no_news=(a+c+e)/3)


def blocked(row,gate):
    require(gate in GATES,'Unknown gate')
    v=row['signal']
    if not row['linked']:
        return True
    if gate=='joint':
        return v['lack']>0 and v['neutral']>=.5
    if gate=='uncertain':
        return v['neutral']>=.7 and row['reference']['D']=='U'
    return gate=='learned' and v['lack']>0


def decide_z(value,stop,cut,band):
    if stop:
        return 'U'
    return 'R' if value<=cut-band else ('S' if value>cut+band else 'U')


def choose(row,cfg):
    return decide_z(components(row)['X'],blocked(row,cfg['gate']),cfg['cut'],cfg['band'])


def variants(row,cfg):
    scores=components(row)
    cut,band=cfg['cut'],cfg['band']
    stop=blocked(row,cfg['gate'])
    result={k:decide_z(z,stop,cut,band) for k,z in scores.items()}
    result['no_gate']=decide_z(scores['X'],False,cut,band)
    result['no_band']=decide_z(scores['X'],stop,cut,0.)
    result['equal']=signed(scores['X'])
    result.update({k:signed(row['signal'][k]) for k in ('article','edits','passage','statement')})
    require(tuple(result)==TRIALS,'Method list changed')
    return dict(row['reference'],**result)
