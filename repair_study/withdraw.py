"""Construct one targeted omission and one length-matched comparison, without looking at outcomes."""
from argparse import ArgumentParser
from collections import Counter
from fractions import Fraction
import re
from record_study import inputs
from record_study.core import visit
from record_study.hide import mask_parts,hide
from .shared import GROUPS,RUN,OUT,need,read,code,key,keyed,sha,stamp,locked,save
from .routing import workspace
from . import blind,material,merge,views

DESIGN=OUT/'WITHDRAW.md'
HERE=RUN/'withheld'
C='withdraw'
J='probe_withdraw'
FIELDS=('keyed','placebo')
FILES=('withdraw.py','views.py','merge.py','blind.py','material.py','record_study/inputs.py',
       'record_study/hide.py')
BREAK=re.compile(r'[。！？]+[”’」』）】]*')
START=re.compile(r'[。！？][”’」』）】]*$')
MARK='……'


def nonblank(s):
    return len(re.sub(r'\s+','',s))


def sentences(page,i,j):
    need(0<=i<j<=len(page),'Wrong body offset')
    begin=i
    for m in BREAK.finditer(page,i,j):
        a=begin
        while a<m.end() and page[a].isspace():
            a+=1
        b=m.end()
        before=page[max(0,a-24):a].rstrip(' \t')
        if ((a==0 or before.endswith('\n') or START.search(before)) and
            nonblank(page[a:b])>=10 and nonblank(page[i:a]+page[b:j])>=20):
            yield a,b
        begin=b


def overlaps(x,y):
    return max(x[0],y[0])<min(x[1],y[1])


def options(row,doc,record,raw):
    old=[t['text'] for t in row['A']]
    mentions=record['citations']
    result=[]
    for n,v in enumerate(row['C']):
        text=v['text']
        body=v['body']
        offset=len(text)-len(body['text'])-body['start']
        source=raw[v['doc']]
        need(source[body['start']:body['end']]==body['text'],'Bad underlying body')
        for a,b in sentences(source,body['start'],body['end']):
            x,y=a+offset,b+offset
            segment=text[x:y]
            need(segment==source[a:b],'Cut is outside body')
            marked=[q for q in mentions if text==doc['passages'][q['section']] and
                    overlaps((q['start'],q['end']),(x,y))]
            is_target=any(all(q['quote'] not in t for t in old) for q in marked)
            if not is_target and (marked or any(q['quote'] in segment for q in mentions)):
                continue
            result.append(dict(part=n,begin=x,end=y,start=a,stop=b,size=nonblank(segment),
                        source=v['doc'],content=key(segment),target=is_target))
    return result


def choose(options):
    targets=[r for r in options if r['target']]
    placebos=[r for r in options if not r['target']]
    pool=[]
    for a in targets:
        for b in placebos:
            x,y=a['size'],b['size']
            if not x<=2*y or not y<=2*x:
                continue
            rank=(a['part']!=b['part'],Fraction(abs(x-y),max(x,y)),a['part'],a['begin'],b['part'],b['begin'])
            pool.append((rank,a,b))
    if not pool:
        return None,'no_keyed_sentence' if not targets else 'no_comparable_sentence'
    _,a,b=min(pool,key=lambda z:z[0])
    return dict(keyed=a,placebo=b),'paired'


def cut(parts,r):
    changed=list(parts)
    n=r['part']
    t=parts[n]
    a,b=r['begin'],r['end']
    need(0<=a<b<=len(t) and key(t[a:b])==r['content'],'Cut differs')
    changed[n]=t[:a]+MARK+t[b:]
    return changed


def eligible(obs):
    return obs['A']['verdict']=='U' and obs['J']['verdict'] in ('S','R')


def make_rows():
    decisions,base=blind.readings()
    entries={}
    proof={}
    cases={}
    counts={}
    for name in GROUPS:
        joint,proof[name]=views.select(name,'J')
        logs,sig=material.rows(name)
        proof['quotes_'+name]=sig
        needed={i:row for i,row in decisions.items() if i in joint and eligible(row)}
        want={v['doc'] for i in needed for v in logs[i]['C']}
        raw={d:t for d,_,t,_ in visit(want)} if want else {}
        counts[name]=Counter()
        for i,obs in sorted(needed.items()):
            doc=joint[i]
            original=logs[i]
            pair,result=choose(options(original,doc,obs['J'],raw))
            counts[name][result]+=1
            if not pair:
                continue
            q=doc['text']
            A=[v['text'] for v in original['A']]
            supp=[v['text'] for v in original['C']]
            x={k:cut(supp,r) for k,r in pair.items()}
            data={k:inputs.packet(q,t) for k,t in x.items()}
            both={k:inputs.packet(q,merge.merge(A+t)) for k,t in x.items()}
            entries[i]=dict(C=data,J=both)
            cases[i]=dict(group=name,edits=pair,source=doc['id'],original=obs['J']['verdict'])
    return entries,cases,dict(reviews=base,inputs=proof),counts


def build(make):
    rows,links,parent,counts=make_rows()
    proof=save(HERE/'selection.json',links,make)
    spec=dict(code=code(*FILES),sources=parent,design=sha(DESIGN),cases=proof,n=len(rows),counts=counts)
    receipt=stamp(HERE/'sample.json',spec,make)
    if not rows:
        return receipt
    ids=sorted(rows,key=lambda i:key('omissions',i))
    panels={}
    with workspace():
        for side,label in (('C',C),('J',J)):
            panels[label]=inputs.write_panel(label,[(i,rows[i][side]) for i in ids],dict(subset=receipt),
                            ['repair_study/withdraw.py'],make)
    queue=[(i,k,rows[i]['J'][k]) for i in ids for k in FIELDS]
    queue.sort(key=lambda t:key('omission blind',t[0],t[1]))
    public=[]
    private=[]
    for idx,(i,k,pkt) in enumerate(queue,1):
        public.append(dict(id=idx,text=hide(pkt['text']),passages=mask_parts(pkt['passages'])))
        private.append(dict(id=idx,uid=i,view=k,packet=pkt['id']))
    pages=save(HERE/'pages.json',public,make)
    route=save(HERE/'map.json',private,make)
    return stamp(HERE/'plan.json',dict(code=code(*FILES),panels=panels,resampling=receipt,route=route,
                 pages=pages,n=len(queue)),make)


def queue():
    meta,parent=locked(HERE/'sample.json')
    data,ref=locked(HERE/'plan.json')
    need(meta['design']==sha(DESIGN) and meta['cases']==sha(HERE/'selection.json') and
         data['resampling']==parent and data['route']==sha(HERE/'map.json') and
         data['pages']==sha(HERE/'pages.json'),'Changed contrast')
    pages=read(HERE/'pages.json')
    need(len(pages)==data['n']==2*meta['n'],'Number of variants')
    return pages,ref


def path(i):
    return HERE/'items'/('%04d.json'%i)


def preview(n=5,start=0):
    pages,_=queue()
    i=next((r['id'] for r in pages if not path(r['id']).exists()),len(pages)+1)
    print('remaining',len(pages)-i+1,'/',len(pages))
    j=(start or i)-1
    for p in pages[j:j+n]:
        print(p['id'],p['text'])
        for i,t in enumerate(p['passages'],1):
            print(f'{i}:',t.replace('\n','↵'))


def record(text,make=True):
    pages,ref=queue()
    need(not make or not (HERE/'end.json').exists(),'Already sealed')
    rows={}
    errors=[]
    for line in text.strip().splitlines():
        try:
            i=int(line.partition('|')[0])
            need(1<=i<=len(pages) and i not in rows,'Invalid card')
            obs=blind.encode(pages[i-1],'extra',line)
            rows[i]=dict(plan=ref,raw=line,observation=obs)
        except (ValueError,KeyError,IndexError) as e:
            errors.append(str(e))
    need(not errors and rows,'Check '+str(errors))
    hashes=[stamp(path(i),value,make) for i,value in rows.items()]
    if make:
        print('submitted',len(hashes))
    return hashes


def close(make):
    pages,ref=queue()
    need(len(pages)==len(list((HERE/'items').glob('*.json'))),'Incomplete')
    data=[read(path(r['id'])) for r in pages]
    need(all(x['utc']>=read(HERE/'plan.json')['utc'] for x in data),'Time order')
    hashes=record('\n'.join(r['data']['raw'] for r in data),False)
    return stamp(HERE/'end.json',dict(plan=ref,n=len(pages),entries=key(hashes)),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('step',choices=('open','close'))
    p.add_argument('action',choices=('create','verify'))
    a=p.parse_args()
    print((build if a.step=='open' else close)(a.action=='create'))
