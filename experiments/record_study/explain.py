"""Post-result investigation of disagreement. Benchmark explanations never enter a predictor."""
from argparse import ArgumentParser
from collections import Counter
from . import cohort, pool, whole
from .audit import rows, cite
from .census import locator
from .core import DATA,DATA_HASH,OUT,RUN,code,ident,key,keyed,locked,need,read,save,sha,stamp,visit
from .hide import hide

AREA=RUN/'explanation'
PLAN=OUT/'EXPLANATION_PLAN.md'
FILES=('explain.py','cohort.py','pool.py','whole.py','hide.py','audit.py','census.py')
MODES=('plan','excerpt','reason')


def purpose(record,t):
    if not record['missing']:
        return None
    verdict=record['context']['verdict']
    if verdict!='U' and verdict!=t:
        return 'opposite'
    if t=='R' and record['context']['category']=='N':
        return 'number'
    if t=='R' and 'R' in (verdict,record['pieces']['verdict']):
        need(verdict=='R','Check overlap')
        return 'counter'
    return None


def prepare(create):
    need(sha(DATA)==DATA_HASH,'Release changed')
    previous,p=locked(RUN/'exports/pool.json')
    parent,g=locked(RUN/'exports/scope.json')
    need(sha(OUT/'pool.json')==previous['records'] and sha(OUT/'grounds.json')==parent['records']
         and previous['inputs']['scope']==g,'Wrong source ledgers')
    all_rows=read(DATA)
    cases=read(OUT/'pool.json')
    initial=read(OUT/'grounds.json')
    results=[]
    for n in whole.ORDER:
        refs=keyed(cohort.get(n,True)[0])
        aliases={number[0]:uid for uid,number in locator(refs).items()}
        labels=keyed(initial[n])
        for panel in cases[n]:
            j=panel['id']
            uid=aliases[j]
            ref=refs[uid]
            why=purpose(panel,ref['truth'])
            if not why:
                continue
            r=all_rows[ref['source']]
            doc=r['evidence']
            claim=r['claim'].strip()
            need(ident('claim',claim)==uid and ref['doc']==doc['target_idx']
                and doc['text']==ref['excerpt'] and cohort.TRI[r['label']]==ref['truth']==labels[j]['truth']
                and labels[j]['part']=='balanced' and r['explanation'].strip(),'Origin mismatch')
            results.append(dict(order=key('origin review',uid),split=n,index=j,role=why,
                truth=ref['truth'],source=ref['source'],text=hide(claim),snippet=hide(ref['excerpt']),
                explanation=hide(r['explanation']),doc=ref['doc'],start=ref['start'],end=ref['end']))
    need(Counter(t['role'] for t in results)==dict(opposite=35,number=23,counter=11),'Review size')
    original={i:s for i,_,s,_ in visit({t['doc'] for t in results})}
    pages=[]
    route=[]
    for i,row in enumerate(sorted(results,key=lambda t:t['order']),1):
        j='H%02d'%i
        e=all_rows[row['source']]['evidence']['text']
        need(original[row['doc']][row['start']:row['end']]==e and len(row['snippet'])==len(e),
             'Reference excerpt changed')
        pages.append(dict(id=j,text=row['text'],passages=[row['snippet']]))
        route.append(dict(id=j,**{k:v for k,v in row.items() if k not in ('order','text','snippet')}))
    receipt=dict(code=code(*FILES),rules=sha(PLAN),prior=p,origin=DATA_HASH,
          route=save(AREA/'route.json',route,create),blind=save(AREA/'blind.json',pages,create))
    return stamp(AREA/'plan.json',receipt,create)


def deck(kind='blind'):
    info,d=locked(AREA/'plan.json')
    path=AREA/(kind+'.json')
    need(info['rules']==sha(PLAN) and sha(path)==info[kind],'Changed review plan')
    return keyed(read(path)),d


def readback(name):
    need(name in MODES[1:],'Unknown round')
    info,d=locked(AREA/(name+'.lock.json'))
    path=AREA/(name+'.json')
    prev='plan.json' if name=='excerpt' else 'excerpt.lock.json'
    need(sha(path)==info['notes'] and info['previous']==sha(AREA/prev),'Changed upstream review')
    return read(path),d


def rationale(route,prior,fields):
    label,topic,quotes,note=fields
    need(label in ('S','R','U','X') and len(topic)==1 and topic in 'LQATNVPCK','Invalid reason code')
    if label in ('U','X'):
        need(topic=='Q','Unclear explanation')
    elif route['truth']!=label:
        need(topic=='L','Opposite explanation')
    else:
        need(topic not in 'LQ' and (topic!='K' or prior['verdict']==label),'Inconsistent reason code')
    anchors=[] if quotes=='-' else [cite([route['explanation']],x) for x in quotes.split('~')]
    need((anchors or label=='X') and all('＊' not in a['quote'] for a in anchors)
         and len(note)>=4 and hide(note)==note,'Need reason and anchor')
    return dict(id=route['id'],direction=label,issue=topic,citations=anchors,reason=note)


def capture(name,create):
    pages,up=deck()
    raw=rows(AREA/(name+'_notes'))
    need(raw.keys()==pages.keys(),'Incomplete review')
    if name=='excerpt':
        data={j:whole.entry(pages[j],cols) for j,cols in raw.items()}
    else:
        prior,up=readback('excerpt')
        route=deck('route')[0]
        data={j:rationale(route[j],prior[j],cols) for j,cols in raw.items()}
    receipt=dict(previous=up,notes=save(AREA/(name+'.json'),data,create),n=len(data),
                 anchors=sum(len(t['citations']) for t in data.values()))
    return stamp(AREA/(name+'.lock.json'),receipt,create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('step',choices=MODES)
    cli.add_argument('action',choices=('create','verify'))
    args=cli.parse_args()
    make=args.action=='create'
    print(prepare(make) if args.step=='plan' else capture(args.step,make))
