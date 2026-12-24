"""A verified evidence error and a companion, exact-integer fiscal-year contrast."""
import argparse
from collections import Counter
import re

from .core import (RUN,OUT,documents,labels,metadata,keyed,bind,save,sha,stamp,read,
                   require,uid,Panel,packet,EMPTY)
from .candidate import variants
from .apply import observe,frozen
from .readthrough import MODELS
from .views import ABSENT
from .legacy import register
from .atom_input import locked
from .export import safe,write_value

HIST='0bb6fb8f93a00f417b9f'
OLD=('given','digit','unit','fixed','removed')
SETS=('plain','integer','scaled','outside')
UNITS=1_000_000
TOWNS=('Ashmere Hollow','Brindle Bluff','Cane Landing','Driftford Heath','Elmwick Bay','Fern Glade',
       'Gannet Field','Hopton Dell','Ivyhaven Quay','Juniper Shelf','Kingfirth Plateau','Larkpool Haven')
PATH=RUN/'comparisons'
CODE=['grounding_study/'+x+'.py' for x in ('ledger','legacy','core','atom_input','apply','candidate')]


def prior(main):
    data=keyed(documents('atomic'))
    question=labels('atomic')[21]
    require(question['id']==HIST and question['truth']=='S','Statement mismatch')
    for k,pid in question['cases'].items():
        raw=data[pid]
        notes=raw['evidence']
        require(len(notes)==3 and [n['answer'] for n in notes[1:]]==['R423 Billion.','R44 Million.']
                and '2016/17' in notes[1]['question'] and '2017/18' in notes[2]['question'],
                'Unexpected accounting entries')
        cases={}
        amounts=('R423 Billion.','R23 Billion.','R423 Million.','R23 Million.',None)
        for name,value in zip(OLD,amounts,strict=True):
            extra=[dict(notes[1],answer=value)] if value else []
            entry=dict(raw,evidence=[notes[0]]+extra+[notes[2]])
            cases[name]=register(main,entry)
        require(cases['given']==pid and len(set(cases.values()))==len(OLD),'Wrong substitution')
        main.index.append(dict(id=uid('archive',k),cases=cases,part=k))


def facts(j):
    town=TOWNS[j]
    end=58+4*j
    a=end-11-j
    b=end-5 if j%2==0 else end+5
    return town,2007+j,(a,b),end


def make(j,index):
    town,year,amounts,end=facts(j)
    start=amounts[index]
    direction='increased' if end>start else 'decreased'
    text=(f"In {town}, recorded irregular expenditure {direction} by R{abs(end-start)} million "
          f"from R{start} million in {year} to R{end} million in {year+1}.")
    def qa(y,cash):
        return dict(question=f"What irregular expenditure did {town} record in {y}?",answer=cash)
    variants={}
    for kind in SETS:
        for i,n in enumerate(amounts):
            v=('R'+format(n*UNITS,',')+'.' if kind=='integer' else
               f"R{n} Billion." if kind=='scaled' else f"R{n} Million.")
            before=qa(year-1 if kind=='outside' else year,v)
            after=qa(year+1,f"R{end} Million.")
            y='U' if kind=='outside' else 'S' if kind!='scaled' and i==index else 'R'
            variants[kind+str(i)]=(dict(text=text,context={},evidence=[before,after]),y)
    return variants


def parse(entry):
    match=re.fullmatch(r"In (.+), recorded irregular expenditure (increased|decreased) by "
              r"R(\d+) million from R(\d+) million in (\d{4}) to R(\d+) million in (\d{4})\.",
              entry['text'])
    require(bool(match),'Incomplete financial assertion')
    city,change,d,a,y,b,z=match.groups()
    signed=int(d)*(1 if change=='increased' else -1)
    require(int(z)==int(y)+1 and int(b)-int(a)==signed!=0,'Bad amount or period direction')
    doc={}
    for row in entry['evidence']:
        q=re.fullmatch(r'What irregular expenditure did (.+) record in (\d{4})\?',row['question'])
        amount=re.fullmatch(r'R([1-9]\d*(?:,\d{3})*)(?: (Million|Billion))?\.',row['answer'])
        require(q and amount and q[1]==city and q[2] not in doc,'Wrong audit data')
        v=int(amount[1].replace(',',''))
        doc[q[2]]=v*{None:1,'Million':10**6,'Billion':10**9}[amount[2]]
    required={y:int(a)*10**6,z:int(b)*10**6}
    if any(k in doc and doc[k]!=v for k,v in required.items()):
        return 'R'
    return 'S' if set(required)<=set(doc) else 'U'


def build(write):
    _,sealed=locked(False)
    main,ctrl=Panel('ledger'),Panel('ledger_controls')
    prior(main)
    for j in range(12):
        for i in range(2):
            cases={}
            truth={}
            for k,(entry,y) in make(j,i).items():
                require(parse(entry)==y,'Arithmetic disagrees')
                cases[k]=register(main,entry)
                truth[k]=y
            require(Counter(truth.values())==dict(R=4,S=2,U=2),'Unexpected classes')
            main.index.append(dict(id=uid('town',j,i),group=j,index=i,cases=cases,truth=truth))
    for k,v in main.packets.items():
        a=register(ctrl,packet(v['text'],[EMPTY],v['context']))
        b=register(ctrl,dict(v,text=ABSENT))
        ctrl.index.append(dict(id=k,cases=dict(masked=b,bare=a)))
    info=dict(full=len(main.packets),control=len(ctrl.packets),items=len(main.index))
    require(info==dict(full=217,control=130,items=29),'Unexpected packet count '+str(info))
    deps=dict(input=sealed,primary=metadata('atomic')[1],protocol=sha(OUT/'LEDGER.md'),
              choice=sha(RUN/'method/selected.json'),code=bind(CODE))
    t=main.commit(['ledger'],deps,info,write)
    u=ctrl.commit(['ledger'],dict(parent=t),info,write)
    print(info,flush=True)
    return t,u

def predict(write):
    contract=build(False)
    models,cfg,selected=frozen()
    rows,records=observe('ledger',models)
    table={}
    for r in rows:
        v=variants(r,cfg)
        table[r['id']]=''.join(v[m] for m in MODELS)
    path=PATH/'ledger.outputs.json'
    return stamp(path.with_suffix('.lock.json'),dict(version=contract,model=selected,
            dc=records,code=bind(CODE),outputs=save(path,table,write)),write)


def analyse(samples,j):
    totals={}
    for kind in SETS:
        pair=0
        exact=0
        count=Counter()
        truth=Counter()
        for z in range(12):
            local=[]
            for i in (0,1):
                row=samples[2*z+i]
                require((row['group'],row['index'])==(z,i),'Pair drift')
                ok=0
                for t in (0,1):
                    k=kind+str(t)
                    target=row['truth'][k]
                    pred=row['votes'][k][j]
                    count[target+pred]+=1
                    truth[target]+=1
                    ok+=int(pred==target)
                local.append(ok)
                pair+=int(ok==2)
            exact+=int(sum(local)==4)
        totals[kind]=dict(full=exact,both=pair,expected=dict(truth),table=dict(sorted(count.items())))
    total=Counter()
    for row in samples:
        n=str(row['index'])
        def get(k):
            return row['votes'][k+n][j]
        if get('plain')=='S':
            total['eligible']+=1
            for k in SETS[1:]:
                total[k+'_'+get(k)]+=1
        for n in ('0','1'):
            total['format_changed']+=int(get('plain')!=get('integer'))
    return dict(scores=totals,transitions=dict(total))


def report(write):
    f=PATH/'ledger.outputs.json'
    lock=f.with_suffix('.lock.json')
    cfg=read(lock)
    require(cfg['outputs']==sha(f) and cfg['code']==bind(CODE) and
            all(v==sha(RUN/'dc'/k/'DC.lock.json') for k,v in cfg['dc'].items()),
            'New predictions changed')
    ref=PATH/'atomic.outputs.json'
    require(read(ref.with_suffix('.lock.json'))['payload']==sha(ref),'Atomic decisions changed')
    votes=read(f)
    prev=keyed(read(ref))
    archive={}
    rows=[]
    for r in labels('ledger'):
        sample={k:votes[v] for k,v in r['cases'].items()}
        if 'part' in r:
            former=prev[r['cases']['given']]['votes']
            require(''.join(former[m] for m in MODELS)==sample['given'],'Prior item drift')
            archive[r['part']]=sample
        else:
            rows.append(dict(group=r['group'],index=r['index'],truth=r['truth'],votes=sample))
    rows.sort(key=lambda r:(r['group'],r['index']))
    require(len(archive)==5 and len(rows)==24,'Panel drift')
    outcome={m:analyse(rows,j) for j,m in enumerate(MODELS)}
    data=dict(methods=list(MODELS),archive=archive,rows=rows,summary=outcome)
    path=OUT/'ledger.json'
    safe(data)
    write_value(path,data,write)
    print(archive['main'],flush=True)
    return stamp(PATH/'ledger.lock.json',dict(raw=sha(lock),previous=sha(ref),results=sha(path)),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('freeze','check','predict','replay','seal','verify'))
    v=cli.parse_args().verb
    if v in ('freeze','check'):
        print(build(v=='freeze'))
    elif v in ('predict','replay'):
        print(predict(v=='predict'))
    else:
        print(report(v=='seal'))
