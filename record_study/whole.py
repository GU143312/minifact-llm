"""Post-hoc sentence-level evidence reading. No inference or model selection here."""
from argparse import ArgumentParser
from collections import Counter
from .audit import rows,cite
from .core import RUN,OUT,key,code,keyed,locked,need,read,save,sha,stamp
from .hide import hide,mask_parts
from .supplement import windows
from .inputs import packet

FOLDER=RUN/'whole'
TAGS='SREATDNVPC'
ORDER=('recent','earlier')
FILES=['whole.py','hide.py','audit.py','inputs.py','supplement.py']


def prepare(create):
    all_rows=[]
    proofs={}
    for name in ORDER:
        docs,s=windows(name)
        need(len(docs)==720,'Incomplete group')
        proofs[name]=s
        for i,item in docs.items():
            body=item['text']
            parts=[p['text'] for p in item['materials']['aligned']]
            need(hide(body)==body and len(parts)==2,'Review inputs')
            a=mask_parts(parts)
            need(list(map(len,a))==list(map(len,parts)),'Changed offsets')
            all_rows.append((name,i,packet(body,parts)['id'],body,a,parts!=a))
    all_rows.sort(key=lambda r:key('whole evidence only',r[2]))
    queue=[]
    route=[]
    for j,(name,i,pid,q,a,hidden) in enumerate(all_rows,1):
        index='W%04d'%j
        queue.append(dict(id=index,text=q,passages=a))
        route.append(dict(id=index,split=name,raw=i,packet=pid,masked=hidden))
    need(len({x['packet'] for x in route})==1440,'Duplicate observation')
    plan=dict(code=code(*FILES),rules=sha(OUT/'WHOLE_DESIGN.md'),inputs=proofs,
              blind=save(FOLDER/'blind.json',queue,create),
              route=save(FOLDER/'route.json',route,create),n=len(route))
    return stamp(FOLDER/'plan.json',plan,create)


def data(which='blind'):
    need(which in {'blind','route'},'Wrong panel')
    plan,s=locked(FOLDER/'plan.json')
    path=FOLDER/(which+'.json')
    need(plan[which]==sha(path) and plan['rules']==sha(OUT/'WHOLE_DESIGN.md'),'Reading plan drift')
    return keyed(read(path)),s


def display(lo,hi):
    obs,_=data()
    for i,r in obs.items():
        if lo<=int(i[1:])<=hi:
            print(i,r['text'])
            for j,t in enumerate(r['passages'],1):
                print(j,' '.join(t.split()))


def entry(r,cols):
    tag,items,why=cols
    need(len(tag)==1 and tag in TAGS and len(why)>=4 and hide(why)==why,'Check category or reason')
    refs=[] if items=='-' else [cite(r['passages'],c) for c in items.split('~')]
    need(refs or tag not in 'SRTD','Please cite the direction')
    need(not any('＊' in x['quote'] for x in refs),'Cited hidden information')
    truth=tag if tag in 'SR' else 'U'
    permissive={'T':'S','D':'R'}.get(tag,truth)
    return dict(id=r['id'],verdict=truth,category=tag,assume=permissive,citations=refs,reason=why)


def completed(complete=True):
    obs,_=data()
    records={}
    bad=[]
    for i,cols in rows(FOLDER/'notes').items():
        try:
            records[i]=entry(obs[i],cols)
        except (ValueError,KeyError,IndexError) as exc:
            bad.append((i,str(exc)))
    need(not bad,'Invalid whole notes '+str(bad))
    need(not complete or records.keys()==obs.keys(),'Missing sentence review')
    return records


def lock(create):
    records=completed()
    inputs=data()[1]
    f=save(FOLDER/'decisions.json',records,create)
    return stamp(FOLDER/'lock.json',dict(plan=inputs,results=f,n=len(records),
                 quotes=sum(len(r['citations']) for r in records.values()),
                 reader='same Agent, after seeing first aggregate tables'),create)


def reviewed():
    meta,s=locked(FOLDER/'lock.json')
    need(data()[1]==meta['plan'] and sha(FOLDER/'decisions.json')==meta['results'],'Changed second review')
    return read(FOLDER/'decisions.json'),s


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('stage',choices=['plan','lock'])
    p.add_argument('mode',choices=['create','verify'])
    args=p.parse_args()
    print((prepare if args.stage=='plan' else lock)(args.mode=='create'))
