"""Supplementary material-only diagnosis. No prediction or model fitting."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from . import recheck,whole
from .audit import rows
from .core import RUN, OUT, code, key, keyed, locked, need, read, save, sha, stamp, visit
from .hide import mask_parts
from .supplement import windows
from .decision import evaluated
from .census import locator

FOLDER=RUN/'pool'
FILES=['pool.py','audit.py','hide.py','whole.py','recheck.py','supplement.py','census.py']
VARIANTS=('aligned','expanded','given')
ARMS=('pieces','context')


def participants(a,b):
    missing=set()
    solved=defaultdict(list)
    for i,x in a.items():
        if x['part']!='balanced':
            continue
        if x['truth'] in [x['verdict'],b[i]['expanded']['verdict'],b[i]['given']['verdict']]:
            solved[x['truth']].append(i)
        else:
            missing.add(i)
    check=set()
    for y in 'SR':
        choices=sorted(solved[y],key=lambda i:key('retained control',y,i))
        check.update(choices[:15])
    need(len(check)==30 and not check&missing,'Control pool too small')
    return missing,check


def compact(spans):
    # Return separate half-open intervals. A positional gap is never bridged.
    out=[]
    for a,b in sorted(spans):
        need(0<=a<b,'Out-of-order interval')
        if out and a<=out[-1][1]:
            out[-1]=(out[-1][0],max(b,out[-1][1]))
        else:
            out.append((a,b))
    return out


def layout(material,doc,full):
    items=defaultdict(list)
    for v in VARIANTS:
        for t in material[v]:
            a,b=t['start'],t['end']
            need(len(t['text'])==b-a,'Bad snippet')
            if t['doc']==doc:
                need(t['text']==full[a:b],'Invalid reference substring')
            items[t['doc']].append((a,b,t['text']))
    need(doc in items,'Missing reference')
    visible=0
    pages=sorted(items,key=lambda d:key('mix documents',d))
    short=[]
    long=[]
    for j,d in enumerate(pages,1):
        spans=compact((a,b) for a,b,_ in items[d])
        for a,b in spans:
            buf=[None]*(b-a)
            for l,r,s in items[d]:
                if l>=b or r<=a:
                    continue
                for h,c in enumerate(s,l-a):
                    need(buf[h] in (None,c),'Overlapping text mismatch')
                    buf[h]=c
            need(None not in buf,'Invented adjacency')
            text=''.join(buf)
            t=dict(doc=d,start=a,end=b,page=j,text=text)
            short.append(t)
            if d!=doc:
                long.append(t)
            else:
                visible+=len(''.join(text.split()))
        if d==doc:
            long.append(dict(doc=d,start=0,end=len(full),page=j,text=full))
    need(sum(len(t['text']) for t in short)<=1800,'Excess pooled text')
    n=len(''.join(full.split()))-visible
    need(n>=0,'Invalid extra context')
    return short,long if n else short,n


def pack(source,parts):
    texts=[s['text'] for s in parts]
    cleaned=mask_parts(texts)
    need([len(s) for s in cleaned]==[len(s) for s in texts],'Offsets changed')
    return dict(text=source,passages=cleaned,pages=[s['page'] for s in parts]),texts!=cleaned


def prepare(create):
    base,s=locked(RUN/'exports/scope.json')
    addon,v=locked(RUN/'exports/lift.json')
    need(base['records']==sha(OUT/'grounds.json') and addon['records']==sha(OUT/'lift.json')
         and addon['inputs']['original']==s,'Changed prior ledgers')
    archived=read(OUT/'grounds.json')
    later=read(OUT/'lift.json')
    selected={}
    source={}
    for name in whole.ORDER:
        first=keyed(archived[name])
        extra=keyed(later[name])
        missing,controls=participants(first,extra)
        docs,sig=windows(name)
        _,ref,p=evaluated(name)
        source[name]=dict(material=sig,ref=p)
        for i,(j,_) in locator(ref).items():
            if j not in missing|controls:
                continue
            d=ref[i]['doc']
            need(ref[i]['truth']==first[j]['truth'] and d not in selected,'Confounded cases')
            selected[d]=(name,i,j,j in missing,docs[i])
    need(len(selected)==278,'Unexpected study population')
    deck={}
    route=[]
    for d,_,body,_ in visit(selected):
        name,i,j,gap,x=selected[d]
        a,b,n=layout(x['materials'],d,body)
        assignment=dict(id=i,split=name,index=j,missing=gap,added=n,arms={})
        for arm,parts in zip(ARMS,(a,b)):
            q,masked=pack(x['text'],parts)
            tag=key('joint reading',q)
            need(deck.setdefault(tag,q)==q,'Hash collision')
            assignment['arms'][arm]=dict(review=tag,masked=masked,spans=[
                  {k:r[k] for k in ('doc','start','end')} for r in parts])
        route.append(assignment)
    route.sort(key=lambda r:r['id'])
    need(len(keyed(route))==len(selected),'Missing source row')
    order=sorted(deck)
    numbers={t:'P%03d'%i for i,t in enumerate(order,1)}
    pages=[dict(id=numbers[t],**deck[t]) for t in order]
    for r in route:
        for arm in r['arms'].values():
            arm['review']=numbers[arm['review']]
    sig=stamp(FOLDER/'plan.json',dict(code=code(*FILES),rules=sha(OUT/'POOL_PLAN.md'),scope=s,lift=v,
         upstream=source,rows=len(route),n=len(pages),blind=save(FOLDER/'blind.json',pages,create),
         route=save(FOLDER/'route.json',route,create)),create)
    print('Cases',len(route),'readings',len(pages))
    return sig


def data(kind='blind'):
    need(kind in ('blind','route'),'Unknown source')
    info,signature=locked(FOLDER/'plan.json')
    file=FOLDER/(kind+'.json')
    need(info['rules']==sha(OUT/'POOL_PLAN.md') and sha(file)==info[kind],'Panel drift')
    return keyed(read(file)),signature


def display(lo,hi):
    for k,x in data()[0].items():
        if lo<=int(k[1:])<=hi:
            print(k,x['text'])
            for j,(p,t) in enumerate(zip(x['pages'],x['passages']),1):
                print(f'{j}[{p}]',' '.join(t.split()))


def entry(obs,fields):
    return whole.entry(obs,fields)


def completed(complete=True):
    obs,_=data()
    notes={i:entry(obs[i],fields) for i,fields in rows(FOLDER/'notes').items()}
    need(not complete or notes.keys()==obs.keys(),'Incomplete assessments')
    return notes


def lock(create):
    notes=completed()
    p=save(FOLDER/'opinions.json',notes,create)
    return stamp(FOLDER/'lock.json',dict(n=len(notes),plan=data()[1],results=p,
          anchors=sum(len(q['citations']) for q in notes.values()),
          reader='same Agent, after individual packet outcomes were summarized'),create)


def reviewed():
    info,sig=locked(FOLDER/'lock.json')
    path=FOLDER/'opinions.json'
    need(data()[1]==info['plan'] and sha(path)==info['results'],'Altered joint reading')
    return read(path),sig


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('what',choices=('plan','lock'))
    p.add_argument('mode',choices=('create','verify'))
    args=p.parse_args()
    print((prepare if args.what=='plan' else lock)(args.mode=='create'))
