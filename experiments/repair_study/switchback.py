"""Score a *simulated* permutation only after the original news system is frozen."""
from argparse import ArgumentParser
from collections import Counter
import numpy as np
from record_study import inputs,reader,signals,baseline
from . import (swap,focus,binding,views,predict,train,merge,
               salience,continuation,links,large)
from .routing import workspace
from .shared import OUT,need,locked,sha,code,keyed,key,read,save,stamp

FILES=('switchback.py','swap.py','binding.py','focus.py','continuation.py','links.py','salience.py',
       'predict.py','train.py','features.py','views.py','large.py','record_study/signals.py')
ROOT=swap.ROOT
EXPECTED='SRRS'


def material():
    with workspace():
        docs,raw=inputs.panel(swap.NAME)
        joined,visible=inputs.panel(swap.JOINT)
    need(docs==joined,'Changed simulated prompt')
    return keyed(docs),dict(base=raw,merged=visible)


def predict_only(make):
    seal=predict.barrier()
    docs,refs=material()
    with workspace():
        matrices,rows,refs['signals']=signals.load(swap.NAME)
        d,refs['baseline']=baseline.collect(swap.NAME)
    estimates,refs['previous']=views.old_head(matrices,rows)
    together,refs['joint']=merge.measure(swap.JOINT)
    tails,refs['tail']=continuation.collect(swap.JOINT)
    need(docs.keys()==d.keys()==keyed(rows).keys()==together.keys()==tails.keys(),'Different coverage')
    rules,with_scale,_,selected=train.chosen()
    if with_scale:
        nine,refs['scale']=large.collect(swap.JOINT)
        modes=large.order()[0]
        large.match(together,nine,modes)
    vectors={s+'_'+k:v for s in 'AC' for k,v in matrices.items()}
    rest={k:[] for k in ['J_lp','J_hidden','links','tail']}
    if with_scale:
        rest.update(N_lp=[],N_hidden=[])
    simplified=[]
    decisions={}
    for r,prior in zip(rows,estimates,strict=True):
        i=r['id']
        packet=docs[i]
        state,lp,pred=salience.joint(packet,together[i],signals.DIM,reader.MODES)
        rest['links'].append(links.evidence(packet['text'],packet['passages']))
        rest['J_hidden'].append(state)
        rest['J_lp'].append(lp)
        rest['tail'].append(salience.token_features(packet,tails[i])[0])
        out={'D':d[i],'X':prior['X'],**{'four_'+k:v for k,v in pred.items()}}
        if with_scale:
            x,y,q=salience.joint(packet,nine[i],4096,modes)
            rest['N_hidden'].append(x)
            rest['N_lp'].append(y)
            out.update({'nine_'+k:v for k,v in q.items()})
        out['table']=binding.check(packet['text'],packet['passages'])['verdict']
        simplified.append(dict(id=i,available=r['available']))
        decisions[i]=out
    del together,tails
    if with_scale:
        del nine
    for k,v in rest.items():
        vectors[k]=np.ascontiguousarray(v,dtype='<f4')
    data,models,settings,big,model=train.frozen()
    need(settings==rules and with_scale==big and vectors.keys()==data.keys(),'Model changed')
    learned=predict.scores(vectors,simplified,data,{'Y':models['Y']},rules)
    for i,r in decisions.items():
        r['Y']=learned[i]['pred']['Y']
        need(all(v in ('S','R','U','I') for v in r.values()),'Invalid result')
    answers=save(ROOT/'system.json',decisions,make)
    return stamp(ROOT/'sealed.json',dict(code=code(*FILES),seal=seal,model=model,selection=selected,
                 proof=refs,answers=answers,design=sha(swap.PROTOCOL),n=len(decisions)),make)


def values():
    state,sig=locked(ROOT/'sealed.json')
    need(state['seal']==predict.barrier() and state['answers']==sha(ROOT/'system.json') and
         state['design']==sha(swap.PROTOCOL),'Changed probe answers')
    refs,origin=swap.read_plan()
    predictions=read(ROOT/'system.json')
    scores,tail=continuation.collect(swap.JOINT)
    need(scores.keys()==predictions.keys()=={i for x in refs for a in x['axes'].values()
                     for i in a['packets']} and state['proof']['tail']==tail,'Different interventions')
    ordered=sorted(refs,key=lambda z:key('numeric presentation',z['id']))
    methods=list(next(iter(predictions.values())))
    prob=[]
    for index,r in enumerate(ordered,1):
        axes={}
        for k in swap.AXES:
            entry=r['axes'][k]
            ids=entry['packets']
            test=focus.contrast(dict(zip(focus.CELLS,[scores[i] for i in ids],strict=True)))
            prob_pair=[test[v]['point'] for v in ('full','removed')]
            pred={m:''.join(predictions[i][m] for i in ids) for m in methods}
            axes[k]=dict(before=entry['before'],log=prob_pair,
                         drift=max(test[v]['drift'] for v in ('empty','full','removed')),pred=pred)
        prob.append(dict(id=index,release=r['release'],period=r['period'],section=r['section'],axes=axes))
    return prob,dict(decision=sig,plan=origin)


def movement(a,b,agree):
    if a==b:
        return 'same'
    if set([a,b])!=set('SR'):
        return 'other'
    return 'right' if a==agree else 'wrong'


def report(rows,method):
    patterns=[x['pred'][method] for x in rows]
    need(all(len(p)==4 and all(a in 'SRUI' for a in p) for p in patterns),'Malformed grid')
    def frequency(i,j):
        counts=Counter(movement(p[i],p[j],EXPECTED[i]) for p in patterns)
        return {k:counts[k] for k in ('same','right','wrong','other')}
    cells=[Counter(p[i] for p in patterns) for i in range(4)]
    support=cells[0]+cells[3]
    oppose=cells[1]+cells[2]
    result=dict(n=len(rows),cells=cells,patterns=Counter(patterns),supported=support['S'],refuted=oppose['R'],
         strict=oppose['S'],missed=len(rows)*2-oppose['R'],fp=support['R'],
         paused=support['U']+oppose['U'],invalid=support['I']+oppose['I'],
         first=sum(p[:2]=='SR' for p in patterns),second=sum(p[2:]=='RS' for p in patterns),
         original=frequency(0,2),changed=frequency(1,3),all=patterns.count(EXPECTED))
    need(result['missed']>=result['strict'] and min(result['first'],result['second'],
       result['original']['right'],result['changed']['right'])>=result['all'],'Bad quadrant totals')
    return result


def probability(rows):
    pairs=[r['log'] for r in rows]
    return dict(n=len(rows),first=focus.describe([a for a,b in pairs]),
                second=focus.describe([b for a,b in pairs]),
                difference=focus.describe([round(a-b,9) for a,b in pairs]),
                both=sum(a>0>b for a,b in pairs),max_drift=max(r['drift'] for r in rows))


def reduce_values(rows):
    methods=list(rows[0]['pred'])
    need(all(list(r['pred'])==methods for r in rows),'Missing method')
    return dict(n=len(rows),methods={k:report(rows,k) for k in methods},logprob=probability(rows))


def summarize(cases,axis):
    group=[r['axes'][axis] for r in cases]
    all_months=sorted({r['release'] for r in cases})
    need(len(group)==114 and len(all_months)==19,'Missing test')
    months={}
    for k in all_months:
        part=[r['axes'][axis] for r in cases if r['release']==k]
        need(len(part)==6,'Incomplete month')
        months[k]=dict(all={m:sum(r['pred'][m]==EXPECTED for r in part) for m in part[0]['pred']},
                       delta=focus.avg([a['log'][0]-a['log'][1] for a in part]),
                       both=sum(r['log'][0]>0>r['log'][1] for r in part))
    return dict(full=reduce_values(group),before=reduce_values([r for r in group if r['before']]),
            after=reduce_values([r for r in group if not r['before']]),months=months,
            by_month=focus.describe([r['delta'] for r in months.values()]))


def analyze(make):
    raw,links_ref=values()
    outcome={k:summarize(raw,k) for k in swap.AXES}
    out=save(OUT/'swap.json',dict(items=raw,summary=outcome),make)
    return stamp(ROOT/'outcome.json',dict(code=code(*FILES),parents=links_ref,summary=out),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('task',choices=('predict','result'))
    p.add_argument('mode',choices=('create','verify'))
    a=p.parse_args()
    print((predict_only if a.task=='predict' else analyze)(a.mode=='create'))
