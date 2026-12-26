"""Apply the frozen comparison to observed packets. Do not load the source verdict key."""
import argparse
from .core import RUN,require,save,stamp,labels,read,sha,keyed
from .candidate import (DIR,READERS,TRIALS,NEWS_VIEWS,controls,news,readings,variants)
from .signals import read_bank

EXAMS=('article','search','numeric','speech','cross_test')


def observe(group,models):
    primary=read_bank(group)
    observed={k:dict(id=k,reference=v) for k,v in primary.baseline().items()}
    provenance={group:primary.digest}
    def add(p):
        for v in readings(models,p):
            require(observed[v['id']] in (v,dict(id=v['id'],reference=v['reference'])),
                    'Same packet paired with different controls')
            observed[v['id']]=v
    if group in ('fit','cal','article','search'):
        # This panel contains only locator keys. The gold key is in a separate pool.
        index=labels(group)
        require(all(set(x)=={'id','cases','donor','focus','lex'} for x in index),
                'Unexpected news metadata')
        for k in NEWS_VIEWS:
            add(news(primary,index,k))
    else:
        name=group+'_controls'
        index=labels(name)
        require(all(set(x)=={'id','cases'} for x in index),'Unexpected control metadata')
        other=read_bank(name)
        provenance[name]=other.digest
        add(controls(primary,other,index))
        require(all('signal' in r for r in observed.values()),'Missing paired readings')
    return list(observed.values()),provenance


def frozen():
    from .selection import register
    registration=register(False)
    result=read(DIR/'selected.json')
    require(result['plan']==registration and result['fit']==sha(DIR/'fit.json')
            and read(DIR/'fit.json')['model']==sha(DIR/'models.json') and
            result['grid']==sha(DIR/'grid.json') and result['choice']==read(DIR/'grid.json')[0],
            'Selected system changed')
    return read(DIR/'models.json'),result['choice']['config'],sha(DIR/'selected.json')


def predict_all(name,write):
    require(name in EXAMS,'Unregistered evaluation')
    models,cfg,declared=frozen()
    rows,source=observe(name,models)
    records=[]
    for r in rows:
        if 'signal' in r:
            outcome=variants(r,cfg)
            require(tuple(outcome)==READERS+TRIALS,'Missing decisions')
            records.append(dict(id=r['id'],answer=outcome,signal=r['signal'],linked=r['linked']))
        else:
            records.append(dict(id=r['id'],answer=r['reference']))
    digest=save(RUN/'predictions'/(name+'.json'),records,write)
    return stamp(RUN/'predictions'/(name+'.lock.json'),dict(model=declared,
        files=source,packets=len(records),decisions=digest,
        with_x=sum('X' in r['answer'] for r in records)),write)


def predictions(name):
    file=RUN/'predictions'/(name+'.json')
    path=file.with_suffix('.lock.json')
    cert=read(path)
    require(cert['model']==sha(DIR/'selected.json') and cert['decisions']==sha(file)
            and all(v==sha(RUN/'dc'/k/'DC.lock.json') for k,v in cert['files'].items()),
            'Inference receipt invalid')
    rows=keyed(read(file))
    require(len(rows)==cert['packets'] and sum('X' in r['answer'] for r in rows.values())==cert['with_x'],
            'Incomplete results')
    return rows,sha(path)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('seal','verify'))
    cli.add_argument('groups',nargs='+',choices=EXAMS)
    args=cli.parse_args()
    for name in args.groups:
        print(name,predict_all(name,args.verb=='seal'),flush=True)
