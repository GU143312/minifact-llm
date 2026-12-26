"""Paired interventions on historical statements. No threshold selection."""
from argparse import ArgumentParser
from collections import Counter

from .core import (BASE,RUN,VERDICT,read,sha,keyed,object_sha,require,labels,save,
                   stamp,bind,metadata)
from .candidate import READERS
from .assessment import totals,compare,differences
from .signals import read_bank
from .measure import read_dc

PRIOR=BASE/'direct_20261214/final/independent.predictions.json'
OLD_SHA='a4497c26e4f825951c06227eff3ac146825963c94082ac6ca9acf1228c7827c9'
CHECKS=('more:plus','two:plus','sham:plus','plus:review','two:review','two:more')
FACTORIAL=('plus:first','foreign_last:foreign_first','plus:foreign_last','first:foreign_first',
           'review:one','review:second','review:foreign_first','review:foreign_last')
FILES=['grounding_study/'+v+'.py' for v in ('core','measure','intervention','assessment','signals')]


def original(index):
    require(sha(PRIOR)==OLD_SHA,'Historical predictions changed')
    prev=keyed(read(PRIOR)['rows'])
    dc=read_dc('matched')
    matched=[(dc[r['cases']['review']],prev[r['origin']]) for r in index]
    changes={b:sum(x[a]!=y[b] for x,y in matched)
             for a,b in [('baseline','D'),('experimental','candidate'),('score','score')]}
    require(len(matched)==256 and changes['D']==changes['candidate']==0,
            'Old decisions not recovered')
    return dict(cases=len(matched),changes=changes,
                max_score_gap=max(abs(x['score']-y['score']) for x,y in matched))


def interference(goal,out):
    hits=Counter()
    losses=Counter()
    for i,y in enumerate(goal):
        good={k:v[i]==y for k,v in out.items()}
        if good['review']:
            hits['review']+=1
            if not good['plus']:
                hits['lost']+=1
                losses[out['review'][i]+out['plus'][i]]+=1
                hits['either_alone']+=int(not good['one'] or not good['second'])
                hits['both_alone']+=int(not good['one'] and not good['second'])
                hits['joint_only']+=int(good['one'] and good['second'])
                hits['recovered_by_order']+=int(good['first'])
                hits['recovered_by_foreign']+=int(good['foreign_last'])
        elif good['plus']:
            hits['fixed']+=1
    return dict(losses=dict(sorted(losses.items())),**dict(hits))


def assess(index,reader,values,position):
    y=[r['truth'] for r in index]
    groups=[r['group'] for r in index]
    require(Counter(y)=={'S':128,'R':128} and Counter(Counter(groups).values())=={2:128},
            'Unexpected matched population')
    seq={k:[r[k][reader] for r in values] for k in values[0]}
    overall={k:totals(y,v) for k,v in seq.items()}
    detail={}
    for pair in (FACTORIAL if position else CHECKS):
        a,b=pair.split(':')
        detail[pair]=compare(y,seq[a],seq[b],groups)
    result=dict(overall=overall,effect=detail)
    if position:
        result['lost']=interference(y,seq)
        m=overall
        same=m['first']['correct']-m['plus']['correct']
        foreign=m['foreign_first']['correct']-m['foreign_last']['correct']
        result['position']=dict(same=same,foreign=foreign,interaction=same-foreign)
    else:
        by_id=keyed(index)
        result['donor']=totals([by_id[r['foil']]['truth'] for r in index],seq['sham'])
        result['strata']={}
        for key in ('numeric','reported'):
            for val in (True,False):
                use=[i for i,r in enumerate(index) if r[key]==val]
                if not use:
                    continue
                result['strata'][key+'_'+str(val)]={
                    k:totals([y[i] for i in use],[seq[k][i] for i in use])
                    for k in ('more','plus','review')}
    return result


def replay(name):
    path=RUN/'comparisons'/(name+'.json')
    lock=path.with_suffix('.lock.json')
    spec=read(lock)
    require(spec['code']==bind(FILES) and spec['payload']==sha(path) and
            all(v==sha(RUN/'dc'/k/'DC.lock.json') for k,v in spec['dc'].items()),
            'Intervention result changed')
    return read(path),sha(lock)


def build(name,write):
    position=name=='position'
    index=labels('matched')
    old=original(index)
    bank=read_bank(name)
    out=bank.baseline()
    source={name:bank.digest}
    if position:
        prior,fp=replay('matched')
        source['matched']=sha(RUN/'dc/matched/DC.lock.json')
        seen=keyed(prior['rows'])
        cases=keyed(labels('position'))
        require(all((r['truth'],r['group'])==(cases[r['id']]['truth'],cases[r['id']]['group'])
                    for r in index),'Order comparison mismatch')
    rows=[]
    for r in index:
        key=r['id']
        experiment=cases[key] if position else r
        earlier=seen[key]['votes'] if position else {}
        rows.append(dict(id=key,votes={**earlier,**{k:out[v] for k,v in experiment['cases'].items()}}))
    summary={s:assess(index,s,[r['votes'] for r in rows],position) for s in READERS}
    path=RUN/'comparisons'/(name+'.json')
    data=save(path,dict(old=old,rows=rows,summary=summary),write)
    print('Replay differences',old,flush=True)
    for k,r in summary.items():
        print(k,{v:m['correct'] for v,m in r['overall'].items()},flush=True)
        if position:
            print(r['lost'])
        else:
            diff=r['effect']['more:plus']
            print(diff['correct'],diff['pair']['accuracy'])
    return stamp(path.with_suffix('.lock.json'),dict(payload=data,dc=source,old=OLD_SHA,
        previous=fp if position else None,plan=metadata(name)[1],code=bind(FILES)),write)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('verb',choices=('seal','verify'))
    cli.add_argument('panel',choices=('matched','position'))
    arg=cli.parse_args()
    print(build(arg.panel,arg.verb=='seal'),flush=True)
