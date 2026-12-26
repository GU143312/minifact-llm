"""Complete the paired evidence census without revisiting the original readings."""
from argparse import ArgumentParser
from collections import defaultdict
from record_study.hide import hide,mask_parts
from . import blind,views,withdraw
from .shared import GROUPS,OUT,RUN,need,key,keyed,sha,code,read,save,stamp,locked

ROOT=RUN/'census'
STEPS=('first','second')
SIZE=(480,528)
RULES=OUT/'CENSUS_PLAN.md'
FILES=('complete.py','blind.py','views.py','sample.py','withdraw.py','record_study/hide.py',
       'record_study/whole.py','record_study/audit.py')


def select(rows,name,step):
    old=set(blind.draw(rows,name))
    pairs=defaultdict(list)
    for r in rows:
        if r['part']=='balanced' and r['id'] not in old:
            pairs[r['pair']].append(r['id'])
    need(len(pairs)==120 and all(len(v)==2 for v in pairs.values()),'Incomplete complement')
    sequence=sorted(pairs,key=lambda k:key('counterbalance',name,k))
    out=[]
    for side,batch in zip(('A','J'),(sequence[:60],sequence[60:]),strict=True):
        ids=[i for k in batch for i in pairs[k]]
        trial=side if step=='first' else ('J' if side=='A' else 'A')
        out.extend((i,trial,False) for i in ids)
        if step=='second':
            repeated=sorted(ids,key=lambda i:key('counterbalance repeat',name,i))[:12]
            out.extend((i,side,True) for i in repeated)
    need(len(out)==SIZE[STEPS.index(step)]//2 and not old.intersection(i for i,_,_ in out),
         'Reused original')
    return out


def plan(step,make):
    deps=dict(first=locked(blind.AREA/'all/end.json')[1],withdraw=locked(withdraw.HERE/'end.json')[1])
    if step=='second':
        deps['previous']=locked(ROOT/'first/end.json')[1]
    items=[]
    for name in GROUPS:
        refs={}
        for k in 'AJ':
            refs[k],deps[name+'_'+k]=views.select(name,k)
        for i,s,repeat in select(blind.strata(name),name,step):
            r=refs[s][i]
            need(refs['A'][i]['text']==refs['J'][i]['text'],'Wrong claim')
            items.append((dict(uid=i,group=name,side=s,repeat=repeat,packet=r['id']),
                          dict(text=hide(r['text']),passages=mask_parts(r['passages']))))
    items.sort(key=lambda t:key('complement blind',step,t[0]['uid'],t[0]['side']))
    root=ROOT/step
    links=save(root/'link.json',[dict(id=j,**a) for j,(a,_) in enumerate(items,1)],make)
    public=save(root/'pages.json',[dict(id=j,**v) for j,(_,v) in enumerate(items,1)],make)
    return stamp(root/'plan.json',dict(code=code(*FILES),step=step,n=len(items),rules=sha(RULES),
                 focus=sha(OUT/'FOCUS_PLAN.md'),original=sha(blind.RULES),sources=deps,
                 routing=links,pages=public),make)


def load(step):
    path=ROOT/step
    info,sig=locked(path/'plan.json')
    need(info['rules']==sha(RULES) and info['step']==step and info['n']==SIZE[STEPS.index(step)] and
         info['pages']==sha(path/'pages.json'),'Changed reading pages')
    return path,read(path/'pages.json'),sig


def preview(step,start=0,n=6):
    path,pages,_=load(step)
    j=next((r['id'] for r in pages if not blind.file(path,r['id']).exists()),len(pages)+1)
    start=start or j
    print(step,'next',j,'of',len(pages))
    for p in pages[start-1:start-1+n]:
        print(str(p['id'])+' | '+p['text'])
        for i,t in enumerate(p['passages'],1):
            print(f'{i}:',t.replace('\n','↵'))


def encode(page,line,sig):
    item=blind.encode(page,'one',line)
    return dict(plan=sig,source=key(page),entry=line,observation=item)


def record(step,answers):
    path,pages,ref=load(step)
    need(not (path/'end.json').exists(),'Already sealed')
    buffer={}
    errors=[]
    for s in answers.strip().splitlines():
        try:
            i=int(s.partition('|')[0])
            need(1<=i<=len(pages) and i not in buffer,'Bad index')
            data=encode(pages[i-1],s,ref)
            p=blind.file(path,i)
            if p.exists():
                stamp(p,data,False)
            buffer[i]=data
        except (ValueError,IndexError,KeyError) as e:
            errors.append((s.partition('|')[0],str(e)))
    need(not errors and buffer,'Check '+str(errors))
    for i,data in buffer.items():
        stamp(blind.file(path,i),data,True)
    print('Saved',step,len(buffer),'total',len(list((path/'items').glob('*.json'))))


def close(step,make):
    path,pages,sig=load(step)
    need(plan(step,False)==sig and len(list((path/'items').glob('*.json')))==len(pages),'Incomplete')
    start=read(path/'plan.json')['utc']
    entries=[]
    n=0
    for r in pages:
        p=blind.file(path,r['id'])
        data,ref=locked(p)
        need(encode(r,data['entry'],sig)==data and read(p)['utc']>=start,'Source drift')
        entries.append(ref)
        n+=len(data['observation']['citations'])
    return stamp(path/'end.json',dict(step=step,n=len(pages),plan=sig,items=key(entries),citations=n),make)


def notes():
    saved={k:close(k,False) for k in STEPS}
    results=defaultdict(dict)
    for k in STEPS:
        path=ROOT/k
        for item in read(path/'link.json'):
            uid=item['uid']
            slot='repeat' if item['repeat'] else item['side']
            need(slot not in results[uid],'Duplicate')
            note=read(blind.file(path,item['id']))['data']['observation']
            results[uid][slot]=dict(group=item['group'],side=item['side'],step=k,packet=item['packet'],**note)
    need(len(results)==480 and all(set(r)>={'A','J'} for r in results.values()) and
         sum('repeat' in r for r in results.values())==48,'Additional reviews')
    return dict(results),saved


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
