"""Same underlying news clause in ten conditions. Stratify by intervention and original release."""
from argparse import ArgumentParser
from collections import Counter
import math
from . import predict,numeric,binding,views
from .shared import OUT,RUN,need,stamp,save,code,ident,key,keyed

KINDS=numeric.KINDS
PAIRS=dict(convert='original',magnitude='original',unit='original',year='original',period='original',
           entity='original',delete_false='magnitude',delete_true='original',wrong_year='original')


def cases():
    barrier=predict.barrier()
    learned,net=predict.locked_answers(views.NUMBER)
    reference,ref=numeric.references()
    table,t=binding.load()
    seen=set()
    results=[]
    need(len(reference)==114 and learned.keys()==table.keys(),'Different numeric tests')
    for j,r in enumerate(sorted(reference,key=lambda v:key('numeric presentation',v['id'])),1):
        vals={}
        for row in r['answers']:
            pid=row['packet']
            need(pid not in seen,'Duplicate controlled input')
            seen.add(pid)
            methods=learned[pid]['pred']
            predictions={'D':methods['aligned']['D'],'X':methods['aligned']['X'],
                         **{k:v for k,v in methods['joint'].items() if k not in ('direct','match')},
                         **{'four_'+k:v for k,v in methods['joint'].items() if k in ('direct','match')},
                         **{'nine_'+k:v for k,v in methods.get('nine',{}).items()},
                         'table':table[pid]['verdict']}
            vals[row['kind']]=dict(truth=row['truth'],pred=predictions,parsed=table[pid]['parsed'])
        need(list(vals)==list(KINDS),'Controlled arms differ')
        results.append(dict(id=j,period=r['period'],section=r['section'],release=r['file'],cases=vals))
    need(seen==set(learned),'Unmatched inputs')
    return results,dict(barrier=barrier,net=net,reference=ref,extraction=t)


def counts(items,method):
    def pred(row,tag):
        return row['cases'][tag]['pred'][method]
    def ok(row,tag):
        return pred(row,tag)==row['cases'][tag]['truth']
    outcomes={}
    for k in KINDS:
        tab=Counter(r['cases'][k]['truth']+pred(r,k) for r in items)
        correct=sum(ok(r,k) for r in items)
        entry=dict(correct=correct,n=len(items),table=dict(sorted(tab.items())))
        if k in PAIRS:
            src=PAIRS[k]
            before=[r for r in items if ok(r,src)]
            entry.update(prerequisite=src,prior_correct=len(before),both=sum(ok(r,k) for r in before),
                         transition=Counter(pred(r,src)+pred(r,k) for r in items))
        outcomes[k]=entry
    def passed(keys):
        return sum(all(ok(r,k) for k in keys) for r in items)
    return dict(conditions=outcomes,n=len(items),all=passed(KINDS),five_changes=passed(KINDS[2:7]),
                stable=passed(KINDS[:2]),stops=passed(KINDS[7:]),
                magnitude_and_pause=passed(('original','magnitude','delete_false')),
                support_and_pause=passed(('original','convert','delete_true','wrong_year')))


def result(rows):
    need(len({r['id'] for r in rows})==len(rows)==114 and
         Counter(Counter(r['release'] for r in rows).values())=={6:19},'Expected six clauses per release')
    arms=list(rows[0]['cases']['original']['pred'])
    need(all(list(t['pred'])==arms and t['truth'] in ('S','R','U') and
             all(v in ('S','R','U','I') for v in t['pred'].values()) for r in rows
             for t in r['cases'].values()),'Missing numeric decision')
    all_methods={m:counts(rows,m) for m in arms}
    slices={}
    for label in ('month','total','2025','2026'):
        part=[r for r in rows if r['period']==label or r['release'].split('-')[0]==label]
        slices[label]={m:{k:v['correct'] for k,v in counts(part,m)['conditions'].items()}
                      for m in ('D','X','Y','table')}
        slices[label]['n']=len(part)
    return dict(n=len(rows),releases=len({r['release'] for r in rows}),
                parsed=sum(t['parsed'] for r in rows for t in r['cases'].values()),
                methods=all_methods,groups=slices)


def run(make):
    data,refs=cases()
    scores=result(data)
    table=save(OUT/'numbers.json',dict(table=scores,items=data),make)
    return stamp(RUN/'outcomes/numbers.json',dict(code=code('numbers.py','numeric.py','binding.py',
                 'predict.py'),source=refs,table=table),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
