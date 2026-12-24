"""Same-question controls using every single original answer and every one-answer removal."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
from essential_study import core as old
from .core import RUN,OUT,OLD,Panel,require,object_sha,sha,read,save,stamp,labels,keyed,bind,metadata,EMPTY
from .candidate import variants
from .apply import frozen,observe
from .legacy import register
from .views import ABSENT
from .core import packet
from .export import write_value,verified
from .feedback import FEEDBACK,DIR,RISKY

N='answer_removal'
METHODS=('D','C','A','N','X')
FILES=['grounding_study/'+v+'.py' for v in (
    'core','legacy','answer_removal','measure','feedback','candidate','signals','apply','views')]


def subsets(source):
    material=source['evidence']
    require(len(material)>=2,'Need at least two answers')
    result={'all':source}
    for j,x in enumerate(material):
        result['only'+str(j+1)]=dict(source,evidence=[x])
        result['except'+str(j+1)]=dict(source,evidence=material[:j]+material[j+1:])
    return result


def build(write):
    ref={r['before']:r['cases']['main'] for r in labels('legacy') if r['section']=='dev'}
    docs=old.inputs('dev')
    require(set(ref)==set(keyed(docs)) and len(ref)==120,'Earlier sample changed')
    panel=Panel(N)
    ctrl=Panel(N+'_controls')
    for doc in docs:
        size=len(doc['evidence'])
        if size<2:
            continue
        lookup={k:register(panel,v) for k,v in subsets(doc).items()}
        require(lookup['all']==ref[doc['id']],'Packet changed')
        panel.index.append(dict(id=doc['id'],cases=lookup,n=size))
    for pid,v in panel.packets.items():
        bare=register(ctrl,packet(v['text'],[EMPTY],v['context']))
        masked=register(ctrl,dict(v,text=ABSENT))
        ctrl.index.append(dict(id=pid,cases=dict(masked=masked,bare=bare)))
    info=dict(cases=len(panel.index),packets=len(panel.packets),controls=len(ctrl.packets),
              answers=sum(r['n'] for r in panel.index))
    require(info['cases']==54,'Expected 54 multi-answer cases')
    p=panel.commit(['legacy','answer_removal','views'],dict(reference=metadata('legacy')[1],
        original=sha(OLD/'data/dev.lock.json'),feedback=sha(DIR/'inputs.lock.json'),
        design=sha(OUT/'ANSWER_REMOVAL.md'),code=bind(FILES)),info,write)
    c=ctrl.commit(['answer_removal','legacy','views'],dict(parent=p),info,write)
    print(info,p,c,flush=True)


def predict(write):
    models,cfg,choice=frozen()
    rows,files=observe(N,models)
    results={}
    for x in rows:
        chosen=variants(x,cfg)
        results[x['id']]={m:chosen[m] for m in METHODS}
    require(set(results)=={p for u in labels(N) for p in u['cases'].values()},'Missing result')
    payload=save(DIR/'removal.json',results,write)
    return stamp(DIR/'removal.lock.json',dict(selected=choice,models=files,
            panel=metadata(N)[1],files=bind(FILES),payload=payload),write)


def join():
    import os
    from pathlib import Path
    path=Path(os.environ['MINIFACT_REVISED'])
    require(sha(path)==FEEDBACK,'Feedback changed')
    answers=keyed(read(path))
    index=keyed(old.labels('dev'))
    keyed_votes=verified(DIR/'removal.json')
    legacy=verified(RUN/'comparisons/legacy.json')['decisions']
    require(sha(DIR/'inputs.json')==read(DIR/'inputs.lock.json')['rows'],'Feedback import changed')
    info=keyed(read(DIR/'inputs.json'),'key')
    data=[]
    for r in labels(N):
        key=r['id']
        label=info[key]
        z=answers[next(k for k,v in index.items() if v['cases']['main']==key)]
        a,b=[set(z['answers'][j]['evidence']) for j in 'AB']
        pool=set(range(1,r['n']+1))
        both=[i for i in sorted(pool) if f'E{i}' in a&b]
        single=[i for i in sorted(pool) if f'E{i}' in a^b]
        neither=[i for i in sorted(pool) if f'E{i}' not in a|b]
        require(both and len(both+single+neither)==r['n'],'Missing shared answer')
        ref=label['post'][0] if z['agreed'] else None
        votes={k:keyed_votes[pid] for k,pid in r['cases'].items()}
        require(all(votes['all'][m]==legacy[r['cases']['all']][m] for m in METHODS),
                'Repeated original moved')
        data.append(dict(goal=ref,n=r['n'],both=both,single=single,neither=neither,
                  flagged=label['status'] in RISKY,votes=votes))
    return data


def impact(row,m,j):
    v=row['votes']
    old=v['all'][m]
    less=v['except'+str(j)][m]
    one=v['only'+str(j)][m]
    return dict(change=int(less!=old),alone_agrees=int(one==old),stops=int(less=='U'),
                flips=int({old,less}=={'S','R'}),invalid=int(less=='X'))


def average(items):
    require(items,'No observations')
    return {k:sum(Fraction(row[k]) for row in items)/len(items) for k in items[0]}


def means(items):
    return {k:float(v) for k,v in average(items).items()}


def compare(items,m,target):
    if not items:
        return None
    left=[]
    right=[]
    for r in items:
        left.append(average([impact(r,m,j) for j in r['both']]))
        right.append(average([impact(r,m,j) for j in r[target]]))
    diff=[{k:a[k]-b[k] for k in a} for a,b in zip(left,right,strict=True)]
    return dict(n=len(items),both=means(left),control=means(right),diff=means(diff),
                greater=sum(x['change']>0 for x in diff),same=sum(x['change']==0 for x in diff),
                lower=sum(x['change']<0 for x in diff))


def evaluate(rows):
    sides={}
    for group,select in [('agreed',lambda r:r['goal']),('clean',lambda r:r['goal'] and not r['flagged']),
                         ('unresolved',lambda r:not r['goal'])]:
        use=[r for r in rows if select(r)]
        for key,target in [('neither','neither'),('other','other')]:
            samples=[dict(r,other=r['single']+r['neither']) for r in use
                     if r['neither'] or (target=='other' and r['single'])]
            if not samples:
                continue
            info=dict(n=len(samples),both=sum(len(r['both']) for r in samples),
                      controls=sum(len(r[target]) for r in samples))
            if group!='unresolved':
                info['goals']=dict(Counter(r['goal'] for r in samples))
            methods={}
            for m in METHODS:
                result=compare(samples,m,target)
                strict=[r for r in samples if r['goal'] in ('S','R') and r['votes']['all'][m]==r['goal']]
                methods[m]=dict(all=result,initially_right=compare(strict,m,target))
            sides[group+'_'+key]=dict(info=info,methods=methods)
    return sides


def score(write):
    data=join()
    report=evaluate(data)
    require(report['agreed_neither']['info']['n']==14 and report['agreed_other']['info']['n']==30,
            'Changed denominator')
    result=dict(multi=len(data),repeated=len(data),groups=report)
    lock=stamp(DIR/'deletion.lock.json',dict(answers=sha(DIR/'inputs.lock.json'),
              outcomes=sha(DIR/'removal.lock.json'),previous=sha(RUN/'comparisons/legacy.lock.json'),
              payload=object_sha(result),code=bind(FILES)),write)
    write_value(OUT/'answer_removal.json',result,write)
    print('Leave-one-out',[(k,v['all']['diff']['change'])
              for k,v in report['agreed_neither']['methods'].items()])
    return lock


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('task',choices=('freeze','check','predict','replay','seal','verify'))
    k=parser.parse_args().task
    if k in ('freeze','check'):
        build(k=='freeze')
    elif k in ('predict','replay'):
        print(predict(k=='predict'))
    else:
        print(score(k=='seal'))
