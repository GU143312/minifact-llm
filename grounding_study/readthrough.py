"""Small, separately sealed, systematic readings to distinguish source goals and document utility."""
import argparse
from collections import Counter,defaultdict
from .core import (RUN,OUT,metadata,labels,documents,require,object_sha,save,stamp,read,
                   keyed,order,sha,bind)
from .pools import get,plan
from .assessment import totals

ROOT=RUN/'reading'
GROUPS={'M':{'matched':('more','plus','review')},
        'J':{'article':('lex','focus'),'search':('lex','focus')}}
MODELS=('D','C','A','N','X')
REGISTER=['grounding_study/readthrough.py','grounding_study/assessment.py','grounding_study/pools.py']
REASONS=('support','conflict','partial','other','echo','time','number','identity',
         'speech','assumption','mixed','ambiguous','context','image','comparison','cause')


def ids(group,write):
    spec={}
    for name in GROUPS[group]:
        if name=='matched':
            keys=sorted((v['id'] for v in labels(name)),key=lambda k:order('reading',k))
            source=metadata(name)[1]
        else:
            keys=sorted((v['id'] for v in get(name)),key=lambda k:order('reading',k))
            source=plan(name)[1]
        spec[name]=dict(keys=keys[:48 if group=='M' else 100],source=source)
    path=ROOT/group/'selection.json'
    if write and not path.exists() and group=='J':
        require(all(not (RUN/'predictions'/(k+'.json')).exists() for k in spec),
                'Reading selection too late')
    reg=stamp(path,dict(selection=spec,protocol=sha(OUT/'READTHROUGH.md'),code=bind(REGISTER)),write)
    return spec,reg


def mix(group,write):
    spec,reg=ids(group,False)
    book={}
    source={}
    index=[]
    for name,views in GROUPS[group].items():
        public=keyed(documents(name))
        items=keyed(labels(name))
        source[name]=metadata(name)[1]
        for uid in spec[name]['keys']:
            loc={k:items[uid]['cases'][k] for k in views}
            for pid in loc.values():
                require(book.setdefault(pid,public[pid])==public[pid],'Duplicate packet')
            index.append(dict(group=name,item=uid,cases=loc))
    keys=sorted(book,key=lambda k:order('shuffle',k,group))
    codes={v:f'{group}{i+1:03d}' for i,v in enumerate(keys)}
    data=[dict(code=codes[v],text=book[v]['text'],context=book[v]['context'],
               evidence=[u['answer'] for u in book[v]['evidence']]) for v in keys]
    for r in index:
        r['cases']={k:codes[v] for k,v in r['cases'].items()}
    root=ROOT/group
    a=save(root/'blind.json',data,write)
    key=save(root/'index.json',index,write)
    print(group,len(data),len(index),flush=True)
    return stamp(root/'input.lock.json',dict(source=source,selected=reg,key=key,blind=a,
                    n=len(data),rows=len(index)),write)


def fetch(group):
    root=ROOT/group
    meta=read(root/'input.lock.json')
    require(meta['selected']==ids(group,False)[1] and meta['blind']==sha(root/'blind.json') and
            meta['key']==sha(root/'index.json'),'Reader input changed')
    return read(root/'blind.json')


def annotate(group,start,records):
    data=fetch(group)
    page=data[start-1:start-1+8]
    require(len(page)==len(records) and (start-1)%8==0 and records,'Unaligned reader batch')
    sav=[]
    for r,item in zip(page,records,strict=True):
        key,quote,whole,inner,why,ref,note=item
        require(key==r['code'] and whole in ('S','R','U','A')
                and inner in ('S','R','U','A','-') and why in REASONS and len(note)>=4,
                'Unknown code '+key)
        require(r['text'].count(quote)==1 and len(quote)>1 and quote.strip()==quote,'Span '+key)
        require(ref in ('-','1','2','3','12','13','23','123') and
                (ref!='-' or (whole not in 'SR' and inner not in 'SR')) and
                (ref=='-' or int(ref[-1])<=len(r['evidence'])),'Bad citation '+key)
        begin=r['text'].index(quote)
        sav.append(dict(code=key,whole=whole,content=inner,reason=why,ref=ref,note=note,
                span=dict(quote=quote,start=begin,end=begin+len(quote)),source=object_sha(r)))
    return save(ROOT/group/'ratings'/f'{start:03d}.json',sav,True)


def lock(group,write):
    root=ROOT/group
    data=fetch(group)
    all_records=[]
    for i in range(1,len(data)+1,8):
        all_records.extend(read(root/'ratings'/f'{i:03d}.json'))
    for rec,src in zip(all_records,data,strict=True):
        q=rec['span']
        require(rec['code']==src['code'] and rec['source']==object_sha(src) and
                src['text'][q['start']:q['end']]==q['quote'],'Reading changed')
    result=keyed(all_records,'code')
    receipt=stamp(root/'ratings.lock.json',dict(input=sha(root/'input.lock.json'),
             rows=len(result),responses=object_sha(result)),write)
    return result,receipt


def statistics(rows,k,models):
    y=[r['truth'] for r in rows]
    d=[r['views'][k] for r in rows]
    clear=[r for r in d if r['whole'] in ('S','R')]
    unknown=[r for r in d if r['whole']=='U']
    usable=[r for r in d if r['whole']!='A']
    def summary(r):
        return dict(counts=dict(Counter(t['whole'] for t in r)),
                    content=dict(Counter(t['content'] for t in r)),
                    reasons=dict(Counter(t['reason'] for t in r)))
    out=dict(n=len(y),goals=dict(Counter(y)),agent=summary(d),decisive=len(clear),
             agreement=sum(r['whole']==v for r,v in zip(d,y,strict=True)),
             alignment=dict(Counter(v+r['whole'] for r,v in zip(d,y,strict=True))),
             insufficiency=summary(unknown),m={})
    for m in models:
        def same(seq):
            return totals([r['whole'] for r in seq],[r['votes'][m] for r in seq]) if seq else None
        out['m'][m]=dict(against_source=totals(y,[r['votes'][m] for r in d]),
                decision=same(clear),retention=same(unknown),agent=same(usable))
    return out


def shift(rows,old,new,methods):
    transitions=Counter()
    gains={m:defaultdict(Counter) for m in methods}
    for r in rows:
        a,b=r['views'][old],r['views'][new]
        g=r['truth']
        key=a['whole']+b['whole']
        transitions[key]+=1
        code=('match' if b['whole']==g else 'opposite' if b['whole'] in ('S','R') else 'unclear')
        origin=('match' if a['whole']==g else 'opposite' if a['whole'] in ('S','R') else 'unclear')
        for m in methods:
            p,q=a['votes'][m],b['votes'][m]
            cur=gains[m][origin+'_'+code]
            cur['n']+=1
            cur['fixed']+=int(p!=g and q==g)
            cur['lost']+=int(p==g and q!=g)
    return dict(ratings=dict(transitions),readers={m:{v:dict(s) for v,s in c.items()}
                 for m,c in gains.items()})


def integrate(group,write):
    from .apply import predictions
    root=ROOT/group
    responses,digest=lock(group,False)
    results={}
    details=[]
    deps={}
    for name,views in GROUPS[group].items():
        keys=keyed(labels(name))
        entries=[v for v in read(root/'index.json') if v['group']==name]
        if group=='M':
            path=RUN/'comparisons/masked.json'
            require(sha(path)==read(path.with_suffix('.lock.json'))['payload'],'Prior model output drift')
            hidden=read(path)['rows']
            deps[name]=sha(path)
            goals=keys
        else:
            pred,deps[name]=predictions(name)
            goals=keyed(get(name,True))
        rows=[]
        for row in entries:
            uid=row['item']
            table={}
            for k,code in row['cases'].items():
                r=responses[code]
                outputs=(hidden[uid]['votes'][k] if group=='M' else
                         pred[keys[uid]['cases'][k]]['answer'])
                table[k]=dict(code=code,votes={m:outputs[m] for m in MODELS},
                    **{v:r[v] for v in ('whole','content','reason')})
            rows.append(dict(id=uid,truth=goals[uid]['truth'],views=table,group=name,
                             panel=goals[uid].get('panel','prior')))
        details.extend(rows)
        summary={k:statistics(rows,k,MODELS) for k in views}
        changes={a+'_'+b:shift(rows,a,b,MODELS) for i,a in enumerate(views) for b in views[i+1:]}
        results[name]=dict(views=summary,transitions=changes,split=dict(Counter(v['panel'] for v in rows)))
        print(name,{k:v['decisive'] for k,v in summary.items()})
    data=save(root/'comparison.json',dict(rows=details,results=results),write)
    return stamp(root/'comparison.lock.json',dict(answers=digest,deps=deps,records=data,
        program=bind(REGISTER)),write)


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('verb',choices=('selection','mix','check','seal','join','verify'))
    cli.add_argument('group',choices=('M','J'))
    args=cli.parse_args()
    g,op=args.group,args.verb
    print(ids(g,op=='selection')[1])
    if op!='selection':
        print(mix(g,op=='mix'))
    if op in ('seal','join','verify'):
        print(lock(g,op=='seal')[1])
    if op in ('join','verify'):
        print(integrate(g,op=='join'))
