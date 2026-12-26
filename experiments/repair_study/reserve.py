"""Collect missing evidence readings for the separate risk and native-U panels."""
from argparse import ArgumentParser
from collections import defaultdict
from record_study.hide import hide,mask_parts
from . import complete,blind,views
from .shared import GROUPS,OUT,RUN,need,key,sha,code,read,save,stamp,locked

ROOT=RUN/'reserve'
STEPS=('left','right')
N=624
RULES=OUT/'RESERVE_PLAN.md'
FILES=('reserve.py','complete.py','blind.py','views.py','sample.py','record_study/hide.py',
       'record_study/whole.py','record_study/audit.py')


def select(rows,name,step):
    idx=STEPS.index(step)
    chosen=set(blind.draw(rows,name))
    source=[r for r in rows if r['id'] not in chosen]
    sequence=[]
    for group,n in [('risk',180),('unknown',100)]:
        ids=sorted((r['id'] for r in source if r['part']==group),key=lambda i:key('mixed order',name,i))
        need(len(ids)==n,'Additional review size')
        sequence.extend((i,'AJ'[(idx+int(j>=n//2))%2],False) for j,i in enumerate(ids))
    pairs=defaultdict(list)
    for r in source:
        if r['part']=='balanced':
            pairs[r['pair']].append(r['id'])
    keys=sorted(pairs,key=lambda p:key('mixed controls',name,p))[idx*16:(idx+1)*16]
    need(len(keys)==16 and all(len(pairs[p])==2 for p in keys),'Incomplete pair')
    for j,p in enumerate(keys):
        sequence.extend((i,'AJ'[j%2],True) for i in pairs[p])
    need(len(sequence)==len({i for i,s,t in sequence})==N//2,'Repeated reading')
    return sequence


def plan(step,make):
    links=[]
    deps={'main':locked(complete.ROOT/'second/end.json')[1]}
    if step=='right':
        deps['prior']=locked(ROOT/'left/end.json')[1]
    for name in GROUPS:
        records={}
        for k in 'AJ':
            records[k],deps[name+'_'+k]=views.select(name,k)
        for uid,s,repeat in select(blind.strata(name),name,step):
            doc=records[s][uid]
            need(doc['text']==records['A'][uid]['text']==records['J'][uid]['text'],'Wrong text')
            links.append((dict(uid=uid,group=name,side=s,repeat=repeat,packet=doc['id']),
                          dict(text=hide(doc['text']),passages=mask_parts(doc['passages']))))
    links.sort(key=lambda a:key('mixed pages',step,a[0]['uid']))
    folder=ROOT/step
    route=save(folder/'link.json',[dict(id=i,**r[0]) for i,r in enumerate(links,1)],make)
    pages=save(folder/'pages.json',[dict(id=i,**r[1]) for i,r in enumerate(links,1)],make)
    return stamp(folder/'plan.json',dict(code=code(*FILES),step=step,n=len(links),sources=deps,
        rules=sha(RULES),origin=sha(blind.RULES),routing=route,pages=pages),make)


def load(step):
    folder=ROOT/step
    info,ref=locked(folder/'plan.json')
    need(info['rules']==sha(RULES) and info['origin']==sha(blind.RULES) and info['step']==step
         and info['n']==N and info['pages']==sha(folder/'pages.json'),'Changed pages')
    return folder,read(folder/'pages.json'),ref


def preview(step,start=0,n=6):
    d,pages,_=load(step)
    j=next((r['id'] for r in pages if not blind.file(d,r['id']).exists()),N+1)
    start=start or j
    print(step,'next',j,'of',N)
    for p in pages[start-1:start-1+n]:
        print(str(p['id'])+' | '+p['text'])
        for i,t in enumerate(p['passages'],1):
            print(f'{i}:',t.replace(chr(10),'↵'))


def record(step,answers):
    d,pages,ref=load(step)
    need(not (d/'end.json').exists(),'Already sealed')
    valid={}
    errors=[]
    for line in answers.strip().splitlines():
        try:
            i=int(line.partition('|')[0])
            need(1<=i<=N and i not in valid,'Invalid id')
            rec=complete.encode(pages[i-1],line,ref)
            if blind.file(d,i).exists():
                stamp(blind.file(d,i),rec,False)
            valid[i]=rec
        except (ValueError,IndexError,KeyError) as e:
            errors.append((line.partition('|')[0],str(e)))
    need(not errors and valid,'Check '+str(errors))
    for i,body in valid.items():
        stamp(blind.file(d,i),body,True)
    print('Saved',step,len(valid),'total',len(list((d/'items').glob('*.json'))))


def close(step,make):
    d,pages,sig=load(step)
    need(plan(step,False)==sig and len(list((d/'items').glob('*.json')))==len(pages),'Incomplete')
    start=read(d/'plan.json')['utc']
    refs=[]
    cites=0
    for r in pages:
        path=blind.file(d,r['id'])
        data,ref=locked(path)
        need(complete.encode(r,data['entry'],sig)==data and read(path)['utc']>=start,'Source drift')
        refs.append(ref)
        cites+=len(data['observation']['citations'])
    return stamp(d/'end.json',dict(step=step,plan=sig,n=len(pages),items=key(refs),citations=cites),make)


def notes():
    saved={k:close(k,False) for k in STEPS}
    out=defaultdict(dict)
    for k in STEPS:
        path=ROOT/k
        for x in read(path/'link.json'):
            uid=x['uid']
            slot='repeat' if x['repeat'] else x['side']
            need(slot not in out[uid],'Repeat collision')
            note=read(blind.file(path,x['id']))['data']['observation']
            out[uid][slot]=dict(group=x['group'],side=x['side'],step=k,packet=x['packet'],**note)
    need(len(out)==688 and sum(set(x)=={'repeat'} for x in out.values())==128
         and sum(set(x)==set('AJ') for x in out.values())==560,'Wrong number')
    return dict(out),saved


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('step',choices=STEPS)
    p.add_argument('op',choices=('open','close','verify','show'))
    p.add_argument('--start',type=int,default=0)
    p.add_argument('--n',type=int,default=6)
    a=p.parse_args()
    if a.op=='show':
        preview(a.step,a.start,a.n)
    elif a.op=='open':
        print(plan(a.step,True))
    else:
        print(close(a.step,a.op=='close'))
