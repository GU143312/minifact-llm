"""Separate text-only, two single-view and union readings. Do not export the crosswalk."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from record_study import inputs,audit,whole
from record_study.hide import hide,mask_parts
from .routing import workspace
from .shared import GROUPS,OUT,RUN,need,key,keyed,sha,code,read,save,stamp,locked,now
from . import sample

AREA=RUN/'blind'
RULES=OUT/'BLIND_PLAN.md'
STEPS=('ask','one','two','all')
SIZE=(400,400,400,440)
FILES=('blind.py','sample.py','routing.py','record_study/hide.py','record_study/audit.py',
       'record_study/whole.py','record_study/inputs.py')


def strata(name):
    # Only the randomisation fields are used here. No judgement or document lookup.
    return [{k:r[k] for k in ('id','part','pair')} for r in sample.get(name,True)[0]]


def draw(rows,name):
    chosen=[]
    group=defaultdict(list)
    for r in rows:
        group[r['part'],r['pair']].append(r['id'])
    for k,n in (('balanced',80),('risk',20),('unknown',20)):
        keys=sorted([v for t,v in group if t==k],key=lambda v:key('neutral draw',name,v))
        for p in keys[:n]:
            values=group[k,p]
            need(len(values)==(2 if k=='balanced' else 1),'Faulty grouping')
            chosen.extend(values)
    need(len(set(chosen))==len(chosen)==200,'Incomplete blinded subset')
    return chosen


def order(name,step,ids):
    repeats=set(sorted(ids,key=lambda i:key('balanced reread',name,i))[:20])
    for uid in ids:
        i=int(key('side',uid)[-1],16)%2
        if step=='all':
            yield (uid,'J')
            if uid in repeats:
                yield (uid,'AC'[int(key('repeat',uid)[-1],16)%2])
        else:
            yield (uid,{'ask':'Q','one':'AC'[i],'two':'AC'[1-i]}[step])


def source(name,step,ids):
    queries,sig=sample.get(name)
    questions=keyed(queries)
    bound=dict(draw=sig)
    panels={}
    if step!='ask':
        with workspace():
            for side,title,view in [('A',name,'aligned'),('C','expanded_'+name,'updated'),
                                    ('J','both_'+name,'joint')]:
                if side=='J' and step!='all':
                    continue
                packets,ref=inputs.panel(title)
                links,digest=inputs.links(title)
                need(digest==ref,'Different panel')
                mapped=keyed(packets)
                panels[side]={r['id']:mapped[r['views'][view]] for r in links}
                bound[title]=digest
    result=[]
    for uid,side in order(name,step,ids):
        q=questions[uid]['text']
        packet=panels[side][uid] if side!='Q' else dict(passages=[],text=q,id='empty')
        need(packet['text']==q,'Wrong question')
        result.append((dict(uid=uid,side=side,group=name,packet=packet['id']),
                       hide(q),mask_parts(packet['passages'])))
    return result,bound


def last(step):
    path=AREA/step
    p,sig=locked(path/'plan.json')
    rows=read(path/'pages.json')
    need(p['rules']==sha(RULES) and p['step']==step and p['pages']==sha(path/'pages.json')
         and len(keyed(rows))==p['n']==SIZE[STEPS.index(step)],'Reading data changed')
    return path,rows,sig


def plan(step,make):
    j=STEPS.index(step)
    prior=locked(AREA/STEPS[j-1]/'end.json')[1] if j else None
    sources={}
    records=[]
    for name in GROUPS:
        add,sources[name]=source(name,step,draw(strata(name),name))
        records+=add
    records.sort(key=lambda x:key('random reading',step,x[0]['uid'],x[0]['side']))
    need(len(records)==SIZE[j],'Reading count')
    public=[]
    routes=[]
    for i,(meta,text,parts) in enumerate(records,1):
        public.append(dict(id=i,text=text,passages=parts))
        routes.append(dict(id=i,**meta))
    path=AREA/step
    pages=save(path/'pages.json',public,make)
    crosswalk=save(path/'link.json',routes,make)
    return stamp(path/'plan.json',dict(code=code(*FILES),step=step,previous=prior,source=sources,
                 pages=pages,routing=crosswalk,n=len(public),rules=sha(RULES)),make)


def encode(page,step,line):
    num,decision,anchors,reason=line.split('|',3)
    need(num==str(page['id']) and len(reason)>=4 and hide(reason)==reason and '|' not in reason,
         'Give the key point or reason')
    if step=='ask':
        need(decision=='?' and not page['passages'],'Questions only')
        parts=[page['text']]
        fields=[audit.cite(parts,'1'+(s if s.startswith('.') and ':' in s else ':'+s))
                for s in anchors.split('~')]
        need(all('＊' not in c['quote'] for c in fields),'Masked key point')
        return dict(id=page['id'],citations=fields,focus=reason)
    return whole.entry(page,[decision,anchors,reason])


def preview(step,start=0,n=8):
    folder,pages,_=last(step)
    j=next((i for i in range(1,len(pages)+1) if not (folder/'items'/('%04d.json'%i)).exists()),len(pages)+1)
    a=start or j
    need(1<=a<=len(pages)+1 and n>0,'Invalid page')
    print(step,'next',j,'of',len(pages))
    for p in pages[a-1:a-1+n]:
        print(str(p['id'])+' | '+p['text'])
        for i,t in enumerate(p['passages'],1):
            print(f'{i}:',t.replace('\n','↵'))


def file(folder,i):
    return folder/'items'/('%04d.json'%i)


def record(step,answers):
    path,pages,ref=last(step)
    need(not (path/'end.json').exists(),'Readings already sealed')
    staged={}
    errors=[]
    for line in answers.strip().splitlines():
        try:
            i=int(line.partition('|')[0])
            need(1<=i<=len(pages) and i not in staged,'Invalid index')
            page=pages[i-1]
            obs=encode(page,step,line)
            data=dict(link=ref,input=key(page),entry=line,observation=obs)
            p=file(path,i)
            if p.exists():
                stamp(p,data,False)
            staged[i]=data
        except (ValueError,IndexError,KeyError) as e:
            errors.append((line.partition('|')[0],str(e)))
    need(not errors and staged,'Check '+str(errors))
    for i,data in staged.items():
        stamp(file(path,i),data,True)
    print('Saved',step,len(staged),'total',len(list((path/'items').glob('*.json'))))


def close(step,make):
    path,pages,ref=last(step)
    need(plan(step,False)==ref and len(list((path/'items').glob('*.json')))==len(pages),'Missing responses')
    start=read(path/'plan.json')['utc']
    refs=[]
    citations=0
    for r in pages:
        p=file(path,r['id'])
        data,digest=locked(p)
        answer=encode(r,step,data['entry'])
        need(data['link']==ref and data['input']==key(r) and read(p)['utc']>=start and
             data['observation']==answer,'Reading changed')
        refs.append(digest)
        citations+=len(answer['citations'])
    return stamp(path/'end.json',dict(step=step,plan=ref,items=key(refs),n=len(pages),
                 citations=citations),make)


def readings():
    """Crosswalk is only returned when all four reading rounds are sealed."""
    results=defaultdict(dict)
    dependencies={s:close(s,False) for s in STEPS}
    for step in STEPS:
        d=AREA/step
        for r in read(d/'link.json'):
            uid=r['uid']
            side=r['side']
            where=side if step!='all' or side=='J' else 'repeat'
            need(where not in results[uid],'Duplicate reading slot')
            results[uid][where]=dict(side=side,step=step,packet=r['packet'],
                group=r['group'],**read(file(d,r['id']))['data']['observation'])
    need(len(results)==400 and all(set(v)>=set('QACJ') for v in results.values())
         and sum('repeat' in v for v in results.values())==40,'Missing side')
    return dict(results),dependencies


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('step',choices=STEPS)
    p.add_argument('action',choices=('open','close','verify','show'))
    p.add_argument('--n',type=int,default=8)
    p.add_argument('--start',type=int,default=0)
    a=p.parse_args()
    if a.action=='show':
        preview(a.step,a.start,a.n)
    elif a.action=='open':
        print(plan(a.step,True))
    else:
        print(close(a.step,a.action=='close'))
