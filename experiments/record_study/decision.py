"""Choose once on development, then seal both sets of unlabelled decisions."""
from argparse import ArgumentParser
from itertools import product
from collections import Counter
import math
from .core import RUN,OUT,code,key,keyed,locked,need,read,save,sha,stamp
from .cohort import get
from .inputs import links
from .select import MODES
from . import baseline,joint,heads

HERE=RUN/'decisions'
HELD=('recent','earlier')
EVALUATORS=('Q','G','F','J','M')
RAW=('D','L','K','B','T')
REFERENCE=('literal','aligned')
LIMITS=(14,21,35,14,21)
RISKS=('strict','missed','fp','extra_strict','extra_missed')
FILES=['decision.py','baseline.py','heads.py','joint.py','signals.py','inputs.py',
       'reader.py','transfer.py','cohort.py','select.py']


def programs():
    return dict(code=code(*FILES),goals=sha(OUT/'GOALS.md'),rules=sha(OUT/'CHOICE.md'))


def grid():
    return [dict(model=m,t=a,neutral=n,gap=b) for m,a,n,b in
            product(EVALUATORS,(.50,.60,.70,.80),(.40,.60),(0.,.04))]


def normalized(z):
    s,u,r=z
    mx=max(s,r)
    top=math.exp(s-mx)/(math.exp(s-mx)+math.exp(r-mx))
    m=max(z)
    return [round(top,7),round(math.exp(u-m)/sum(math.exp(x-m) for x in z),7)]


def label(z):
    return 'SUR'[max(range(3),key=z.__getitem__)]


def decide(scores,t,neutral,gap):
    s,u=scores
    need(0<=s<=1 and 0<=u<=1,'Bad range')
    if u>=neutral or abs(s-t)+1.e-12<gap:
        return 'U'
    return 'S' if s>=t else 'R'


def vote(entry,config):
    if not entry['available']:
        return 'U'
    return decide(entry['scores'][config['model']],config['t'],config['neutral'],config['gap'])


def readings(name):
    instruments,proof=heads.apply(name,False)
    direct,d=baseline.collect(name)
    both,j=joint.collect(name)
    routes,p=links(name)
    need(instruments.keys()==direct.keys()==both.keys(),'Different contexts')
    data={}
    for pid,value in instruments.items():
        obs=both[pid]
        meta=value['info']
        q=value['scores']
        q['J']=normalized(obs['trained'])
        q['M']=[round(.70*x+.30*y,7) for x,y in zip(q['F'],q['J'],strict=True)]
        data[pid]=dict(id=pid,scores=q,available=meta['available'],
              native=dict(D=direct[pid],L=meta['direct'],K=meta['match'],
                          B=label(obs['untuned']),T=label(obs['trained'])))
        need(tuple(q)==EVALUATORS,'Unexpected model set')
    by={x['id']:{m:data[j] for m,j in x['views'].items()} for x in routes}
    return by,dict(panel=p,baseline=d,both=j,**proof)


def bare(name):
    models,sig=heads.apply('empty_'+name,True)
    routes,link=links('empty_'+name)
    out={}
    for q in routes:
        v=models[q['views']['none']]
        m=v['info']
        out[q['id']]=dict(L0=m['direct'],K0=m['match'],Q0=decide(v['scores']['Q'],.5,.4,0.))
    return out,dict(panel=link,**sig)


def native_or_select(entry,choice):
    verdict=dict(entry['native'])
    for title in EVALUATORS:
        verdict[title]=vote(entry,dict(choice,model=title))
    verdict['X']=verdict[choice['model']]
    need(all(y in ('S','R','U','I') for y in verdict.values()),'Missing decision')
    return dict(packet=entry['id'],verdict=verdict,available=entry['available'],scores=entry['scores'])


def count(ref,answers):
    need(ref.keys()==answers.keys(),'Unpaired decisions')
    out=Counter((q['part'],q['truth'],answers[i]) for i,q in ref.items())
    s=out['balanced','S','S']
    r=out['balanced','R','R']
    n=sum(1 for q in ref.values() if q['part']=='balanced' and q['truth']=='R')
    extra=sum(1 for q in ref.values() if q['part']=='risk' and q['truth']=='R')
    return dict(correct=s+r,true_correct=s,false_correct=r,
                strict=out['balanced','R','S'],missed=n-r,fp=out['balanced','S','R'],
                extra_strict=out['risk','R','S'],extra_missed=extra-out['risk','R','R'],
                unknown_kept=out['unknown','U','U'],unknown_s=out['unknown','U','S'],
                unknown_r=out['unknown','U','R'],unknown_i=out['unknown','U','I'])


def ranking(stats,caps,index):
    excess=[max(0,stats[k]-caps[k]) for k in RISKS]
    return [max(excess),sum(excess),-stats['correct'],-stats['unknown_kept'],
            stats['strict']+stats['extra_strict'],index]


def choose(create):
    data,parents=readings('cal')
    prior,empty_proof=bare('cal')
    hidden,sig=get('cal',True)
    ref=keyed(hidden)
    need(len(data)==len(ref)==520 and all(tuple(t)==MODES for t in data.values()),'Dev scope')
    def original(m,title):
        return count(ref,{k:r[m]['native'][title] for k,r in data.items()})
    base={m:{s:original(m,s) for s in RAW} for m in MODES}
    limits={k:min(z,*(base[m]['D'][k] for m in REFERENCE)) for k,z in zip(RISKS,LIMITS,strict=True)}
    scores=[]
    for j,cfg in enumerate(grid()):
        stats=count(ref,{k:vote(t['aligned'],cfg) for k,t in data.items()})
        scores.append(dict(index=j,settings=cfg,counts=stats,key=ranking(stats,limits,j)))
    best=min(scores,key=lambda s:s['key'])
    highest=min(scores,key=lambda s:(-s['counts']['correct'],s['key']))
    checks={k:count(ref,{i:r[k] for i,r in prior.items()}) for k in ('L0','K0','Q0')}
    report=dict(winner=best,highest=highest,eligible=sum(q['key'][0]==0 for q in scores),
                caps=limits,raw=base,statement=checks,configurations=scores)
    dev=save(HERE/'calibrations.json',report,create)
    config=dict(**programs(),parents=parents,prior=empty_proof,sample=sig,readings=key(data),
                report=dev,winner=best['settings'],dev_risks_pass=not best['key'][0])
    return stamp(HERE/'selected.json',config,create)


def chosen():
    spec,proof=locked(HERE/'selected.json')
    need(all(spec[k]==v for k,v in programs().items()) and
         sha(HERE/'calibrations.json')==spec['report'] and spec['winner'] in grid(),'Choice drift')
    need(read(HERE/'calibrations.json')['winner']['settings']==spec['winner'],'Not the winner')
    return spec['winner'],proof


def seal(name,create):
    winner,choice=chosen()
    data,proof=readings(name)
    items={i:{m:native_or_select(t,winner) for m,t in variants.items()}
           for i,variants in data.items()}
    sources=dict(readings=proof)
    if name in (*HELD,'cal'):
        prior,extra=bare(name)
        need(prior.keys()==items.keys() and all(tuple(v)==MODES for v in items.values()),
             'Missing primary input')
        sources['bare']=extra
        for i,p in prior.items():
            items[i]['statement']=dict(verdict=p)
    d=HERE/name
    digest=save(d/'blind.json',items,create)
    info=dict(**programs(),winner=choice,panel=name,parents=sources,decisions=digest,n=len(items))
    return stamp(d/'lock.json',info,create)


def blind(name):
    d=HERE/name
    info,sig=locked(d/'lock.json')
    need(info['panel']==name and info['winner']==chosen()[1] and
         sha(d/'blind.json')==info['decisions'],'Wrong blind verdicts')
    a=read(d/'blind.json')
    need(len(a)==info['n'],'Lost rows')
    return a,sig


def barrier(create=False):
    deps={}
    for name in HELD:
        rows,sig=blind(name)
        deps[name]=sig
        need(len(rows)==720 and set(rows)==set(keyed(get(name)[0])),'Incomplete time test')
        need(read(HERE/'selected.json')['utc']<read(HERE/name/'lock.json')['utc'],'Premature lock')
    return stamp(HERE/'both.json',dict(**programs(),panels=deps,choice=chosen()[1]),create)


def evaluated(name):
    need(name in HELD,'Not a time test')
    both=barrier()
    rows,results=blind(name)
    answers,sample=get(name,True)
    ref=keyed(answers)
    need(rows.keys()==ref.keys(),'External answer mismatch')
    return rows,ref,dict(both=both,blind=results,reference=sample)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('target')
    cli.add_argument('action',choices=('create','verify'))
    opts=cli.parse_args()
    a=opts.action=='create'
    print(choose(a) if opts.target=='choose' else barrier(a) if opts.target=='both'
          else seal(opts.target,a))
