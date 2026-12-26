"""Paired decomposition and decision checks on 60 previously reviewed historical samples."""
import argparse
from collections import Counter
from .atom_input import locked, build, PRIOR, VIEWS
from .core import OLD, RUN, OUT, labels, keyed, read, bind, stamp, require, save, sha, VERDICT
from .candidate import variants
from .apply import observe, frozen
from .readthrough import MODELS
from .export import safe, write_value
from .assessment import totals, differences

HERE=RUN/'comparisons'
CODE=['grounding_study/'+v+'.py' for v in
      ('atom_input','atom_eval','apply','candidate','assessment','readthrough')]


def combine(v):
    require(v and set(v)<=set('SRUAX'),'Empty or unrecognized proposition list')
    if 'R' in v:
        return 'R'
    if set(v)=={'S'}:
        return 'S'
    return 'A' if 'A' in v else 'U'


def evaluate(write):
    specs=build(False)
    models,cfg,declared=frozen()
    _,sealed=locked(False)
    p=HERE/'atomic.outputs.json'
    if write and not p.exists():
        require(not (OUT/'atomic.json').exists(),'Late prediction')
    results,records=observe('atomic',models)
    data=[dict(id=r['id'],votes=variants(r,cfg)) for r in results]
    value=save(p,data,write)
    return stamp(p.with_suffix('.lock.json'),dict(payload=value,panels=list(specs),read=sealed,
        model=declared,files=records,code=bind(CODE)),write)


def cases():
    chart=labels('atomic')
    path=HERE/'atomic.outputs.json'
    token=path.with_suffix('.lock.json')
    spec=read(token)
    ratings,mark=locked(False)
    require(spec['payload']==sha(path) and spec['code']==bind(CODE) and mark==spec['read']
            and spec['model']==sha(RUN/'method/selected.json')
            and all(v==sha(RUN/'dc'/k/'DC.lock.json') for k,v in spec['files'].items()),
            'Changed atomic output')
    ballot={u['id']:u['votes'] for u in read(path)}
    require(len(ballot)==172 and set(ratings)==set(ballot),'Unpaired reading')
    prior=OLD/'compare/bridge60/DC.json'
    require(PRIOR['compare/bridge60/DC.json']==sha(prior),'Changed prior results')
    old=keyed(read(prior))
    require(len(old)==60 and set(old)=={v['before'] for v in chart},'Prior group missing')
    number={}
    def slot(k):
        number.setdefault(k,len(number)+1)
        return dict(i=number[k],agent=ratings[k],labels=''.join(ballot[k][m] for m in MODELS))
    output=[]
    for item in chart:
        values=item['cases']
        prev=old[item['before']]
        current=ballot[values['main']]
        require(current['D']==VERDICT[prev['baseline']] and current['C']==VERDICT[prev['experimental']],
                'Historical main decision drift')
        row=dict(truth=item['truth'],intact=item['intact'],main=[slot(values['main'])])
        for key in VIEWS[1:]:
            n=sum(k.startswith(key) for k in values)
            row[key]=[slot(values[key+str(i)]) for i in range(n)]
        output.append(row)
    return output,sha(token)


def evidence(pairs):
    can=[(a,b) for a,b in pairs if a in 'SR']
    missing=[v for y,v in pairs if y=='U']
    return dict(n=len(pairs),agent={k:sum(y==k for y,_ in pairs) for k in 'SRUA'},
          decision=totals([y for y,_ in can],[p for _,p in can]) if can else None,
          retained=missing.count('U'),unsupported=missing.count('S'),unsupported_refute=missing.count('R'))


def panel(rows,reader):
    y=[r['truth'] for r in rows]
    def get(v):
        return v['agent'] if reader=='read' else v['labels'][MODELS.index(reader)]
    def vote(r,k):
        return get(r[k][0]) if k=='main' else combine(''.join(get(v) for v in r[k]))
    def cast(v):
        return 'U' if v=='A' else v
    x={k:[cast(vote(r,k)) for r in rows] for k in VIEWS}
    performance={k:totals(y,col) for k,col in x.items()}
    composition={k:differences(y,x['main'],x[k]) for k in VIEWS[1:]}
    swap=differences(y,x['extracted'],x['reviewed'])
    if reader=='read':
        direct={k:dict(sorted(Counter(vote(r,'main')+vote(r,k) for r in rows).items()))
                for k in VIEWS[1:]}
    else:
        direct={k:evidence([(r['main'][0]['agent'],cast(vote(r,k))) for r in rows]) for k in VIEWS}
    return dict(source=performance,compare=composition,substitution=swap,whole=direct)


def summarize(rows):
    require(len(rows)==60 and Counter(r['truth'] for r in rows)=={'S':30,'R':30},'Atomic sample size')
    nodes={}
    allfacts=[]
    for row in rows:
        require(len(row['reviewed'])==len(row['intact']) and set(row['intact'])<=set('01'),
                'No qualifier map')
        for k in VIEWS:
            for v in row[k]:
                require(v==nodes.setdefault(v['i'],v) and len(v['labels'])==len(MODELS)
                    and set(v['labels'])<=set('SRUX') and v['agent'] in 'SRUA','Inconsistent repeat')
        allfacts.extend(zip(row['reviewed'],row['intact'],strict=True))
    require(set(nodes)==set(range(1,173)) and len(allfacts)==81
            and sum(m=='1' for v,m in allfacts)==48 and
            sum(len(r['extracted']) for r in rows)==126,'Assignment count')
    group={'all':rows,'single':[r for r in rows if len(r['intact'])==1],
           'multi':[r for r in rows if len(r['intact'])>1],
           'incomplete':[r for r in rows if '0' in r['intact']],
           'complete':[r for r in rows if '0' not in r['intact']]}
    require([len(v) for v in group.values()]==[60,45,15,23,37],'Scope mismatch')
    per={k:{m:panel(v,m) for m in (*MODELS,'read')} for k,v in group.items()}
    comparisons={}
    for i,name in enumerate(MODELS):
        comparisons[name]={cond:evidence([(v['agent'],v['labels'][i]) for v,mask in allfacts
                       if mark is None or mask==mark]) for cond,mark in
                       [('all',None),('intact','1'),('incomplete','0')]}
    return dict(groups=per,units=comparisons)

def report(write):
    rows,key=cases()
    stats=summarize(rows)
    output=dict(methods=list(MODELS),rows=rows,**stats)
    safe(output)
    for name,info in stats['groups'].items():
        print(name,{m:[v['source'][k]['correct'] for k in VIEWS] for m,v in info.items()})
    target=OUT/'atomic.json'
    write_value(target,output,write)
    return stamp(HERE/'atomic.lock.json',dict(code=bind(CODE),inputs=key,
                  payload=sha(target)),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('mode',choices=('predict','replay','seal','verify'))
    mode=cli.parse_args().mode
    print(evaluate(mode=='predict') if mode in ('predict','replay') else report(mode=='seal'))
