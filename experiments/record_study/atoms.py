"""Match proposed vs required propositions and compare decisions at unchanged evidence."""
from argparse import ArgumentParser
from collections import Counter
import re
from .core import OUT,RUN,code,key,keyed,locked,need,read,save,sha,stamp
from .audit import DIR,reviewed,panel_items,sealed_rows,rows as notes
from .extract import automatic
from .inputs import packet,write_panel
from .supplement import windows,combine
from .decision import blind,HELD
from .census import locator

FOLDER=RUN/'atom_eval'
READERS=('D','L','K','X')
MODES=('aligned','given')
ISSUE=('auto','listed')
FILES=['atoms.py','extract.py','audit.py','inputs.py','decision.py','supplement.py']


def texts(t,x):
    return {'auto':(list(dict.fromkeys(r['text'] for r in x['rows'])) if x['usable'] else [t['text']]),
            'listed':list(dict.fromkeys(t['facts']))}


def identifier(i,text):
    return key('same evidence',i,text)[:24]


def build(create):
    _,q=panel_items()
    meta,up=sealed_rows(DIR,'map.json','route')
    a,source=automatic()
    articles={n:windows(n) for n in HELD}
    jobs=[]
    for i,d in meta.items():
        doc=articles[d['split']][0][d['raw']]
        need(doc['text']==q[i]['text'],'Changed claim')
        distinct=sorted({z for cases in texts(q[i],a[i]).values() for z in cases},key=key)
        for t in distinct:
            jobs.append((identifier(i,t),
                         {m:packet(t,[p['text'] for p in doc['materials'][m]]) for m in MODES}))
    parents=dict(automatic=source,review=up,facts=sha(DIR/'facts.json'),
                 source={n:v[1] for n,v in articles.items()},plan=sha(OUT/'CLAIMS.md'))
    return write_panel('atoms',jobs,parents,FILES,create)


def display(lo,hi):
    reviewed('cuts')
    _,q=panel_items()
    a,_=automatic()
    for i,r in q.items():
        if lo<=int(i[1:])<=hi:
            print(i,r['text'])
            print('F',' / '.join(r['facts']))
            print('A',' / '.join(f"{j}:{z['text']}" for j,z in enumerate(a[i]['rows'],1)) or '-')


def align(needed,proposed,fields):
    # Per reference: 0 missing, or <proposal row><i standalone/m merged><+ intact/- omitted/! altered>.
    # All proposals left over must be explicitly marked d duplicate, n new or f fragment.
    tags,extras,reason=fields
    seen=set()
    matched=[]
    for q in tags.split():
        if q=='0':
            matched.append(dict(index=0,solo=False,qualifier='absent'))
        else:
            hit=re.fullmatch(r'([1-9]\d*)(i|m)([+!-])',q)
            need(hit,'Expected proposal number, i/m and +, - or !')
            n=int(hit[1])
            need(n<=len(proposed),'No corresponding proposal')
            seen.add(n)
            matched.append(dict(index=n,solo=hit[2]=='i',qualifier={'+':'kept','-':'dropped','!':'changed'}[hit[3]]))
    need(len(matched)==len(needed),'One code for each necessary fact')
    for m in matched:
        if m['solo']:
            need(sum(x['index']==m['index'] for x in matched)==1,'Single proposal used twice')
    issues={}
    for q in ([] if extras=='-' else extras.split()):
        hit=re.fullmatch(r'([1-9]\d*)(d|n|f)',q)
        need(hit and int(hit[1]) not in issues,'Expected extra number and d/n/f')
        issues[int(hit[1])]=dict(d='duplicate',n='new',f='fragment')[hit[2]]
    need(set(range(1,len(proposed)+1))-seen==set(issues),'Unaccounted proposal')
    return dict(mapping=matched,extras={str(i):v for i,v in issues.items()},reason=reason)


def matches(complete=True):
    reviewed('cuts')
    auto,_=automatic()
    _,q=panel_items()
    data={}
    invalid=[]
    for i,cells in notes(FOLDER/'notes').items():
        try:
            data[i]=align(q[i]['facts'],auto[i]['rows'],cells)
        except (KeyError,IndexError,ValueError) as e:
            invalid.append((i,str(e)))
    need(not invalid,'Invalid mappings '+str(invalid))
    need(not complete or data.keys()==q.keys(),'Missing alignment notes')
    return data


def seal(create):
    data=matches()
    parents=[automatic()[1],reviewed('cuts')[1],sha(DIR/'facts.json')]
    a=save(FOLDER/'matching.json',data,create)
    return stamp(FOLDER/'lock.json',dict(code=code(*FILES),inputs=parents,data=a,n=len(data)),create)


def union(v):
    need(v and set(v)<=set('SRUI'),'Missing atomic answer')
    return 'R' if 'R' in v else 'I' if 'I' in v else 'S' if set(v)=={'S'} else 'U'


def statuses(a,m):
    links=m['mapping']
    present=[v for v in links if v['index']]
    whole=[v for v in present if v['solo'] and v['qualifier']=='kept']
    e=Counter(m['extras'].values())
    return dict(required=len(links),found=len(present),individual=sum(v['solo'] for v in present),
              kept=sum(v['qualifier']=='kept' for v in present),complete=len(whole),
              all_complete=len(whole)==len(links),parsed=a['parsed'],usable=a['usable'],finished=a['finished'],
              proposals=len(a['rows']),located=sum(bool(t['hits']) for t in a['rows']),
              repeated=sum(len(t['hits'])>1 for t in a['rows']),duplicates=e['duplicate'],new=e['new'],
              fragments=e['fragment'],tokens=a['tokens'],mean_lp=round(a['lp'],6) if a['lp'] is not None else None)


def release(create):
    meta,check=locked(FOLDER/'lock.json')
    need(meta['data']==sha(FOLDER/'matching.json'),'Changed mapping')
    aligned=read(FOLDER/'matching.json')
    results,proof=blind('atoms')
    auto,x=automatic()
    route,up=sealed_rows(DIR,'map.json','route')
    pages,_=sealed_rows(DIR/'pages','map.json','route')
    opinions,review=reviewed()
    _,q=panel_items()
    pub={}
    for n in HELD:
        original,ref,_,bound=combine(n)
        index=locator(ref)
        visible=[]
        for i,v in route.items():
            if v['split']!=n:
                continue
            k=v['raw']
            data=ref[k]
            z=dict(id=index[k][0],truth=data['truth'],part=data['part'],extraction=statuses(auto[i],aligned[i]))
            for view in MODES:
                raw=original[k][view]['verdict']
                e=opinions[pages[i+'-'+view]['review']]
                obj=dict(whole={p:raw[p] for p in READERS},evidence=e['verdict'],targets=e['facts'])
                for tag,values in texts(q[i],auto[i]).items():
                    obs=[results[identifier(i,t)][view] for t in values]
                    obj[tag]={p:union([x['verdict'][p] for x in obs]) for p in READERS}
                    if tag=='listed':
                        obj['by_fact']={p:''.join(u['verdict'][p] for u in obs) for p in READERS}
                    # If extraction is invalid the original decision is the registered fallback.
                    if tag=='auto' and not auto[i]['usable']:
                        obj[tag]=obj['whole'].copy()
                z[view]=obj
            visible.append(z)
        pub[n]=sorted(visible,key=lambda r:r['id'])
        need(len(pub[n])==72,'Incomplete atomic arm')
    a=save(OUT/'atomic.json',pub,create)
    return stamp(RUN/'exports'/'atomic.json',dict(code=code(*FILES),predictions=proof,extraction=x,
                 alignment=check,targets=up,evidence=review,data=a),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('task',choices=('inputs','notes','export'))
    cli.add_argument('mode',choices=('create','verify'))
    a=cli.parse_args()
    print({'inputs':build,'notes':seal,'export':release}[a.task](a.mode=='create'))
