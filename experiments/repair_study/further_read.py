"""Post-outcome reader. Show only current material and the claim, with roles concealed.

The participant is the same agent and already knows the main findings. Repeated readings
are diagnostics, never new labels or candidates for relabelling.
"""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from record_study.hide import hide,mask_parts
from . import further as f,ledger,views,complete,blind,material,evidence
from .shared import GROUPS,key,keyed,locked,read,stamp,code,save,sha,need

STEPS=('one','two')
FILES=('further_read.py','further.py','ledger.py','complete.py','blind.py','evidence.py',
       'record_study/hide.py','record_study/whole.py','record_study/audit.py')
FOLDER=f.HOME/'assessment'
SIZES={'late':(88,42,83),'early':(77,59,83)}
N=432


def define(row):
    x=row['pred']['aligned']['X']
    y=row['pred']['joint']['Y']
    if x!=y:
        return 'dispute'
    if row['part']!='unknown' and x!=row['truth']:
        return 'shared'
    return 'check'


def cohort(rows,g):
    groups=defaultdict(list)
    for row in rows:
        groups[define(row)].append(row['id'])
    output={}
    for kind,n in zip(('dispute','shared','check'),SIZES[g],strict=True):
        ids=sorted(groups[kind],key=lambda i:key('supplemental layer',g,kind,i))
        if kind=='check':
            ids=ids[:n]
        need(len(ids)==n,'Layer size differs')
        for j,i in enumerate(ids):
            output[i]=(kind,'JW'[(j+GROUPS.index(g))%2])
    return output


def number(links,g):
    ids=sorted((i for i,t in links.items() if t['group']==g),key=lambda i:key('public order',i))
    need(len(ids)==720,'Wrong population')
    return {j:i for j,i in enumerate(ids,1)}


def content(i,d,docs):
    r=d[i]
    v=docs[r['W']]
    orig=f.packet(v['text'],v['passages'][:r['n']])
    need(orig['id']==r['J'] and len(v['passages'])==r['n']+len(r['added']),'Wrong reference packet')
    return dict(J=orig,W=v)


def design(step,make):
    docs,links,src=f.lookup()
    rows,s=ledger.tables()
    up={'primary':s,'inputs':src}
    if step=='two':
        up['first']=locked(FOLDER/'one/end.json')[1]
    else:
        need(step=='one','Review schedule')
    items=[]
    for g in GROUPS:
        ids=number(links,g)
        prior,up[g]=views.select(g,'J')
        selected=cohort(rows[g],g)
        for j,(layer,first) in selected.items():
            i=ids[j]
            v=content(i,links,docs)
            need(v['J']==prior[i],'Old texts or link do not match')
            side=first if step=='one' else ('W' if first=='J' else 'J')
            item=v[side]
            label=dict(uid=i,group=g,num=j,arm=layer,side=side,seen=first,packet=item['id'])
            exposed=dict(text=hide(item['text']),passages=mask_parts(item['passages']))
            items.append((label,exposed))
    items.sort(key=lambda pair:key('masked sequence W',step,pair[0]['uid']))
    need(len({l['uid'] for l,_ in items})==len(items)==N,'Missing review')
    root=FOLDER/step
    a=save(root/'link.json',[dict(id=k,**v) for k,(v,_) in enumerate(items,1)],make)
    b=save(root/'pages.json',[dict(id=k,**v) for k,(_,v) in enumerate(items,1)],make)
    return stamp(root/'plan.json',dict(code=code(*FILES),n=N,step=step,link=a,pages=b,source=up,
                 design=sha(f.RULES),instructions=sha(blind.RULES)),make)


def load(step):
    root=FOLDER/step
    p,ref=locked(root/'plan.json')
    need(p['pages']==sha(root/'pages.json') and p['link']==sha(root/'link.json') and
         p['step']==step and p['design']==sha(f.RULES) and p['instructions']==sha(blind.RULES),'Changed questions')
    return root,read(root/'pages.json'),ref


def preview(step,limit=10600,n=10):
    path,pages,_=load(step)
    start=next((r['id'] for r in pages if not blind.file(path,r['id']).exists()),len(pages)+1)
    print(step,'next',start,'of',len(pages))
    used=0
    for r in pages[start-1:start-1+n]:
        length=len(r['text'])+sum(map(len,r['passages']))+35
        if used and length+used>limit:
            break
        used+=length
        print(str(r['id'])+' | '+r['text'])
        for j,t in enumerate(r['passages'],1):
            print(str(j)+':',t.replace(chr(10),'↵'))


def record(step,answers):
    path,pages,sig=load(step)
    need(not (path/'end.json').exists(),'Already sealed')
    data={}
    errors=[]
    for line in answers.strip().splitlines():
        try:
            j=int(line.partition('|')[0])
            need(j not in data and 1<=j<=N,'Invalid index')
            entry=complete.encode(pages[j-1],line,sig)
            if blind.file(path,j).exists():
                stamp(blind.file(path,j),entry,False)
            data[j]=entry
        except (ValueError,KeyError,IndexError) as exc:
            errors.append((line.partition('|')[0],str(exc)))
    need(data and not errors,'Check '+str(errors))
    for j,entry in data.items():
        stamp(blind.file(path,j),entry,True)
    print('saved',len(data),'total',len(list((path/'items').glob('*.json'))))


def close(step,make):
    root,pages,sig=load(step)
    need(design(step,False)==sig and len(list((root/'items').glob('*.json')))==N,'Review incomplete')
    docs,links,src=f.lookup()
    prior={g:material.rows(g)[0] for g in GROUPS}
    start=read(root/'plan.json')['utc']
    refs=[]
    total=0
    for r,t in zip(pages,read(root/'link.json'),strict=True):
        p=blind.file(root,t['id'])
        rec,ref=locked(p)
        need(t['id']==r['id'] and rec==complete.encode(r,rec['entry'],sig) and
             read(p)['utc']>=start,'Misrouted assessment')
        i=t['uid']
        bundle=content(i,links,docs)[t['side']]
        need(bundle['id']==t['packet'],'Unmatched packet')
        notes=rec['observation']['citations']
        total+=ledger.trace(notes,bundle['passages'],r['passages'])
        old=prior[t['group']][i]
        pieces=old['A']+old['C']+(links[i]['added'] if t['side']=='W' else [])
        for citation in notes:
            section=bundle['passages'][citation['section']]
            sources=[v for v in pieces if v['text']==section]
            need(any(citation['quote'] in s['text'] for s in evidence.split(sources)),'Synthetic heading')
        refs.append(ref)
    return stamp(root/'end.json',dict(step=step,n=N,plan=sig,source=src,refs=key(refs),citations=total),make)


def observations():
    receipts={k:close(k,False) for k in STEPS}
    docs,links,_=f.lookup()
    items=defaultdict(dict)
    for k in STEPS:
        path=FOLDER/k
        for t in read(path/'link.json'):
            token=(t['group'],t['num'])
            arm=t['side']
            r=items[token]
            need(arm not in r and r.setdefault('first',t['seen'])==t['seen'] and
                 r.setdefault('layer',t['arm'])==t['arm'],'Duplicated view')
            rec=read(blind.file(path,t['id']))['data']['observation']
            ref=links[t['uid']]
            old=docs[ref['W']]['passages'][:ref['n']]
            quotes=rec['citations']
            added=[q for q in quotes if q['section']>=ref['n']]
            fresh=[q for q in added if not any(q['quote'] in text for text in old)]
            r[arm]=dict(tag=rec['category'],answer=rec['verdict'],cites=len(quotes),
                        added=len(added),fresh=len(fresh))
    need(len(items)==N and all(set(x)=={'first','layer','J','W'} for x in items.values()),'Incomplete readings')
    return dict(items),receipts


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('step',choices=STEPS)
    parser.add_argument('op',choices=('open','show','close','verify'))
    a=parser.parse_args()
    if a.op=='open':
        print(design(a.step,True))
    elif a.op=='show':
        preview(a.step)
    else:
        print(close(a.step,a.op=='close'))
