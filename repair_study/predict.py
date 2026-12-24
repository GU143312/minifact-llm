"""Create a complete prediction table without access to the two new answer files."""
from argparse import ArgumentParser
import gc
from . import kernel as k,train,features,views,sample
from .shared import GROUPS,RUN,OUT,code,sha,keyed,need,stamp,read,save,locked

HERE=RUN/'predictions'
STAGES=GROUPS+(views.NUMBER,)
FILES=('predict.py','train.py','kernel.py','features.py','views.py','sample.py')


def scores(data,rows,base,coefs,rule):
    grams=k.parts(data,base)
    decisions={r['id']:dict(pred={},scores={}) for r in rows}
    for name,model in coefs.items():
        v=k.score(k.combine(grams,model['weights']),model['values'])
        side={'refit_A':'A','refit_C':'C'}.get(name)
        available=[(r[side] if side else r)['available'] for r in rows]
        pred=k.predict(v,available,rule)
        for r,answer,p in zip(rows,pred.tolist(),v.tolist(),strict=True):
            decisions[r['id']]['pred'][name]=answer
            decisions[r['id']]['scores'][name]=p
    return decisions


def align(rows,methods,compared):
    need(set(methods)=={'A'} or set(methods)=={'A','L','C','J'},'Unexpected controls')
    need(methods['A'].keys()==keyed(rows).keys()==compared.keys(),'Missing predictions')
    out={}
    for r in rows:
        i=r['id']
        pred={}
        for tag,g in [('A','aligned'),('L','literal'),('C','expanded')]:
            if tag not in methods:
                continue
            m=methods[tag][i]
            if tag in r:
                need(all(m[k]==r[tag][k] for k in ('direct','match','available')),'Different base readers')
            pred[g]={'D':m['D'],'X':m['X'],'direct':m['direct'],'match':m['match']}
        panel=pred['joint']={**r['J'],**compared[i]['pred']}
        if 'J' in methods:
            panel['D']=methods['J'][i]['D']
        if 'N' in r:
            pred['nine']=r['N']
        out[i]=dict(pred=pred,qa=r['qa'],scores=compared[i]['scores'],available=r['available'])
    return out


def source_check(name,values):
    if name in GROUPS:
        rows,proof=sample.get(name)
        need(set(values)==keyed(rows).keys() and len(values)==720,'Incorrect fresh ids')
    else:
        rows,proof=views.select(views.NUMBER,'A')
        need(set(values)==rows.keys() and len(values)==1140,'Missing numeric packet')
    orders={tuple((g,tuple(d)) for g,d in x['pred'].items()) for x in values.values()}
    need(len(orders)==1 and all(y in ('S','R','U','I') for x in values.values()
         for d in x['pred'].values() for y in d.values()),'Missing arm, invalid prediction')
    return proof


def seal(name,make):
    need(name in STAGES,'Only the new test materials')
    baseline,previous=views.lookup(name)
    base,coeff,rule,big,proof=train.frozen()
    data,rows,ref=features.load(name,'J',big)
    refs=dict(J=ref,baseline=previous)
    options=scores(data,rows,base,coeff,rule)
    out=align(rows,baseline,options)
    if name in GROUPS:
        keyed_rows=keyed(rows)
        for side in ('a','c'):
            del data
            gc.collect()
            data,items,refs[side]=features.load(name,side,big)
            opts=scores(data,items,base,{'Y':coeff['Y']},rule)
            need(opts.keys()==out.keys(),'Missing side')
            for row in items:
                i=row['id']
                need(row['A']==row['C']==keyed_rows[i][side.upper()],'Different duplicate inputs')
                tag='original' if side=='a' else 'supplement'
                out[i]['pred'][tag]={'Y':opts[i]['pred']['Y']}
                out[i]['scores'][tag]=opts[i]['scores']['Y']
    source=source_check(name,out)
    f=HERE/name
    log=save(f/'locked.json',out,make)
    return stamp(f/'plan.json',dict(code=code(*FILES),scope=name,inputs=refs,model=proof,
                 goal=sha(OUT/'GOALS.md'),candidate=rule,source=source,n=len(out),log=log),make)


def locked_answers(name):
    d=HERE/name
    info,proof=locked(d/'plan.json')
    model,origin=locked(train.AREA/'trained.json')
    need(info['model']==origin and info['scope']==name and info['goal']==sha(OUT/'GOALS.md')
         and info['candidate']==model['spec'] and sha(d/'locked.json')==info['log']
         and read(train.AREA/'trained.json')['utc']<read(d/'plan.json')['utc'],'Answer seal mismatch')
    out=read(d/'locked.json')
    need(info['source']==source_check(name,out) and info['n']==len(out),'Changed scope')
    return out,proof


def barrier(make=False):
    info,model=locked(train.AREA/'trained.json')
    rule,_,_,selected=train.chosen()
    need(info['plan']==selected and info['spec']==rule and
         info['coefficients']==sha(train.AREA/'heads.json'),'Model change')
    inputs={}
    for n in STAGES:
        _,inputs[n]=locked_answers(n)
    proof=stamp(HERE/'sealed.json',dict(code=code(*FILES),model=model,parts=inputs,rule=rule),make)
    need(all(read(HERE/n/'plan.json')['utc']<=read(HERE/'sealed.json')['utc'] for n in STAGES),
         'Unexpected prediction order')
    return proof


def evaluate(name):
    from . import blind
    need(name in GROUPS,'Separate the official table challenge')
    all_locked=barrier()
    observations,notes=blind.readings()
    system,panel=locked_answers(name)
    truth,ref=sample.get(name,True)
    answers=keyed(truth)
    need(system.keys()==answers.keys() and len(set(system)&set(observations))==200,'Incomplete evaluation')
    return system,answers,observations,dict(seal=all_locked,input=panel,sample=ref,notes=notes)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('target',choices=(*STAGES,'seal'))
    p.add_argument('action',choices=('create','verify'))
    a=p.parse_args()
    print(barrier(a.action=='create') if a.target=='seal' else seal(a.target,a.action=='create'))
