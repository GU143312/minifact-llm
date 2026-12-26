"""A separate, post-outcome audit of the released reasoning. Never a predictor input."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
from record_study import cohort, ending
from record_study.audit import cite
from record_study.census import locator
from record_study.core import DATA,DATA_HASH,visit
from record_study.hide import hide
from . import blind, ledger, sample, further, further_results, reference_stats
from .shared import (OUT,RUN,GROUPS,code,ident,key,keyed,locked,need,read,save,sha,stamp)

RULES=OUT/'RATIONALE_PLAN.md'
AREA=RUN/'rationale'
FILES=('reasons.py','record_study/ending.py','record_study/hide.py','record_study/audit.py',
       'ledger.py','further_results.py','sample.py','reference_stats.py')
QUOTA={'S':20,'R':10,'risk':10}


def kind(v):
    return v['truth'] if v['part']=='balanced' else v['part']


def choose(rows,closing,g):
    """All errors, deterministic controls, then other explicit disagreements."""
    out={}
    pools={k:[] for k in QUOTA}
    for row in rows:
        i=row['id']
        if row['part']=='unknown':
            continue
        if row['pred']['joint']['Y']!=row['truth']:
            out[i]='error'
        else:
            pools[kind(row)].append(i)
    for k,n in QUOTA.items():
        seq=sorted(pools[k],key=lambda j:key('reason control',g,j))
        need(len(seq)>=n,'Not enough controls')
        out.update({i:'control' for i in seq[:n]})
    for row in rows:
        i=row['id']
        if row['part']!='unknown' and closing[i]['wide'] not in ('-',row['truth']):
            out.setdefault(i,'other')
    return out


def raw(g,source,rows):
    refs,sig=sample.get(g,True)
    refs=keyed(refs)
    public=keyed(rows)
    mapping=locator(refs)
    records={}
    closes={}
    for uid,(j,pair) in mapping.items():
        r=refs[uid]
        s=source[r['source']]
        q=s['claim'].strip()
        evidence=s['evidence']
        need(uid==ident('claim',q) and r['doc']==evidence['target_idx'] and
             r['start']==0 and r['end']==len(r['excerpt']) and r['excerpt']==evidence['text'] and
             r['truth']==cohort.TRI[s['label']]==public[j]['truth'] and
             public[j]['part']==r['part'] and public[j]['pair']==pair,'Changed source link')
        exp=s['explanation'] or ''
        closes[j]=dict(id=j,strict=ending.closing(exp),wide=ending.closing(exp,True))
        records[j]=dict(uid=uid,doc=r['doc'],text=q,passages=[r['excerpt'],exp])
    need(set(records)==set(range(1,721)),'Mapping incomplete')
    return records,closes,sig


def prior():
    info,sig=locked(further_results.PROOF)
    need(sha(further_results.PATH)==info['output'] and sha(DATA)==DATA_HASH,'Missing sealed results')
    data=read(further_results.PATH)
    for step,link in data['readings'].items():
        need(locked(further.HOME/'assessment'/step/'end.json')[1]==link,'Unsealed review')
    for k,v in data['measurements'].items():
        folder=further_results.models.folder(k)
        need(locked(folder/'proof.json')[1]==v['proof'],'Missing W results')
    ref=reference_stats.tables()[1]
    main=locked(ledger.HERE/'news.json')[1]
    return dict(followup=sig,reference=ref,main=main)


def prepare(make):
    deps=prior()
    rows,deps['ledger']=ledger.tables()
    original=read(DATA)
    seen={}
    seq=[]
    terminals={}
    for g in GROUPS:
        records,closes,deps[g]=raw(g,original,rows[g])
        terminals[g]=[closes[i] for i in range(1,721)]
        selected=choose(rows[g],closes,g)
        for j,t in records.items():
            need(t['doc'] not in seen,'Repeated corpus row')
            seen[t['doc']]=t['passages'][0]
            if j in selected:
                seq.append((key('explanation order',t['uid']),g,j,selected[j],t))
    n=len(seen)
    for d,url,t,when in visit(seen):
        need(seen.pop(d)==t,'The linked excerpt was not the full stored text')
    need(not seen and n==1440,'Missing corpus text')
    pages=[]
    ids=[]
    for k,(_,g,j,layer,t) in enumerate(sorted(seq),1):
        pages.append(dict(id=k,text=hide(t['text']),passages=list(map(hide,t['passages']))))
        ids.append(dict(id=k,g=g,j=j,layer=layer))
    need(Counter(v['layer'] for v in ids)['control']==80,'Controls missing')
    plan=dict(code=code(*FILES),upstream=deps,digest=DATA_HASH,procedure=sha(RULES),
              n=len(ids),bodies=n,deck=save(AREA/'deck.json',pages,make),
              route=save(AREA/'map.json',ids,make),closing=save(AREA/'endings.json',terminals,make))
    sig=stamp(AREA/'plan.json',plan,make)
    need(time(AREA/'plan.json')>time(further_results.PROOF),'Premature access')
    print('mapped',n,'assigned',len(ids))
    return sig


def time(p):
    return datetime.fromisoformat(read(p)['utc'])


def deck():
    d,sig=locked(AREA/'plan.json')
    path=AREA/'deck.json'
    need(sha(path)==d['deck'] and sha(RULES)==d['procedure'],'Presentation changed')
    return read(path),sig


def show(n=12,limit=8300):
    pages,sig=deck()
    total=0
    count=0
    for v in pages:
        i=v['id']
        if blind.file(AREA,i).exists():
            continue
        p=v['passages']
        body=f"{i} | {v['text']}\n1: {p[0]}\n2: {p[1]}".replace('\r','').replace('\n','↵')
        if count and (total+len(body)>limit or count>=n):
            break
        if not count:
            print('next',i,'of',len(pages))
        print(body.replace('↵1: ','\n1: ').replace('↵2: ','\n2: '))
        total+=len(body)
        count+=1
    if not count:
        print('Finished',len(pages))


def parse(v,entry):
    # target is the meaning of the explanatory text, independent of the label.
    i,target,reason,topic,quotes,note=entry.split('|')
    need(i==str(v['id']) and target in set('SRUX') and reason in set('KFBGEQ')
         and topic in set('TNAVPO'),'Invalid coding')
    need(target in 'SR' or reason=='Q','Non-directional rationale')
    parts=[*v['passages'],v['text']]
    anchors=[] if quotes=='-' else [cite(parts,s) for s in quotes.split('~')]
    sections={t['section'] for t in anchors}
    need((1 in sections or target=='X') and all('＊' not in t['quote'] for t in anchors) and
         (reason!='K' or 0 in sections) and (reason not in 'BF' or sections&{0,2}) and
         len(note.strip())>=4 and hide(note)==note,'Check citations or masking')
    return dict(target=target,category=reason,topic=topic,notes=note,citations=anchors)


def record(s):
    need(not (AREA/'end.json').exists(),'Closed')
    pages,sig=deck()
    missing=[v for v in pages if not blind.file(AREA,v['id']).exists()]
    lines=s.strip().splitlines()
    need(0<len(lines)<=len(missing),'More entries than open items')
    entries=[(v,line,parse(v,line)) for v,line in zip(missing[:len(lines)],lines,strict=True)]
    for v,line,obs in entries:
        stamp(blind.file(AREA,v['id']),dict(plan=sig,page=key(v),entry=line,observation=obs),True)
    print('saved',len(entries),'total',len(pages)-len(missing)+len(entries))


def close(make):
    pages,plan=deck()
    need(prepare(False)==plan and len(list((AREA/'items').glob('*.json')))==len(pages),'Incorrect count')
    start=time(AREA/'plan.json')
    citations=Counter()
    files=[]
    for v in pages:
        path=blind.file(AREA,v['id'])
        a,ref=locked(path)
        need(a['plan']==plan and a['page']==key(v) and parse(v,a['entry'])==a['observation'] and
             time(path)>=start,'Unmatched entry')
        start=time(path)
        citations.update(t['section'] for t in a['observation']['citations'])
        files.append(ref)
    saved=stamp(AREA/'end.json',dict(plan=plan,entries=key(files),n=len(files),
                       count=[citations[i] for i in range(3)]),make)
    need(start<=time(AREA/'end.json'),'Incorrect chronology')
    return saved


def finished():
    sig=close(False)
    pages=deck()[0]
    ids=read(AREA/'map.json')
    records={}
    for v,j in zip(pages,ids,strict=True):
        need(v['id']==j['id'],'Wrong map')
        notes=locked(blind.file(AREA,v['id']))[0]['observation']
        records[j['g'],j['j']]=(j['layer'],v,notes)
    need(len(records)==len(ids),'Duplicated route')
    return records,read(AREA/'endings.json'),sig


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('op',choices=('open','show','close','verify'))
    op=parser.parse_args().op
    if op=='open':
        print(prepare(True))
    elif op=='show':
        show()
    else:
        print(close(op=='close'))
