"""Anonymous test ledgers and diagnostics. Never export titles, locators, strings or URLs."""
from argparse import ArgumentParser
from collections import Counter
from .core import RUN,OUT,code,ident,key,keyed,need,save,sha,stamp,visit
from .cohort import get
from .conditions import attributes,marks
from .lexicon import canonical
from .search import ranking,candidates
from .supplement import combine,lookup,resolved,HINT
from .focus import gate,wider
from .passages import novelty
from .decision import HELD,RAW,EVALUATORS
from .metrics import (BASES,MAIN,metrics,intervals,acceptance,decision,changes,subset,
                      slices,bootstrap)

ORDER=('literal','semantic','aligned','expanded','add','given')
CHECK=('year','month','day','unit','basis')
ACTIONS=('literal','semantic','aligned','expanded','add','given','wrong','redacted')
NATIVE=('D','L','K','B','T','Q','G','F','J','M','X')
SENTENCES=('L0','K0','Q0')
CATEGORIES=('公卫','政治','文化','社会','科学')
ROOT=RUN/'exports'
PROGS=['census.py','metrics.py','supplement.py','decision.py','focus.py','conditions.py',
       'grounding_study/risk_profile.py','grounding_study/crosscheck.py']


def hit(data,ref):
    """The reference can cover a whole article. Passage overlap is not fact recall."""
    spans=[(max(v['start'],ref['start']),min(v['end'],ref['end']))
           for v in data if v['doc']==ref['doc']]
    z=0
    prev=-1
    for a,b in sorted(spans):
        z+=max(0,b-max(a,prev))
        prev=max(b,prev)
    return dict(document=bool(spans),thirty=z>=30,majority=2*z>ref['end']-ref['start'])


def surface(q,data):
    texts=[p['text'] for p in data]
    x=attributes(q,'\n'.join(texts))
    levels={}
    for k in CHECK:
        levels[k]=('na' if not x[k+'_asked'] else 'all' if x[k]==1 else 'other' if x[k+'_other']
                   else 'missing' if x[k+'_missing'] else 'partial')
    seen=set(levels.values())-{'na'}
    state='na' if not seen else 'all' if seen=={'all'} else 'other' if 'other' in seen else (
          'missing' if 'missing' in seen else 'partial')
    qs=marks(q)[-1]
    return dict(state=state,fields=levels,topic=x['terms']>=.65,enough=not gate(q,texts),
                numerical=bool(qs),equal=x['equal']==1,converted=bool(x['converted']),
                hint=any(HINT.search(t) is not None for t in texts),ruling=bool(x['ruling']),
                copy=any(canonical(q) in canonical(t) for t in texts),
                repeated=len(texts)>1 and novelty(*texts)<.35,
                many_dates=len(marks('\n'.join(texts))[0])>1)


def years_over(q,year):
    return any(int(year)<y<=2035 for y in marks(q)[0])


def rankdata(block,ref):
    doc=ref['doc']
    found={}
    for k in ('literal','topic'):
        items=[v for v,_ in block[k]]
        found[k]=items.index(doc)+1 if doc in items else 0
    found.update(candidate=doc in candidates(block),wide=doc in wider(block))
    return found


def inventory(data):
    raw=set()
    passages=set()
    for record in data.values():
        for t in record.values():
            for p in t:
                raw.add(p['doc'])
                z=canonical(p['text'])
                if len(z)>12:
                    passages.add(ident(z))
    return raw,passages


def previous():
    indices=set()
    chunks=set()
    proofs={}
    for name in ('fit','cal'):
        _,items,up=lookup(name)
        d,p=inventory(items)
        indices.update(d)
        chunks.update(p)
        proofs[name]=up
    return indices,chunks,proofs


def locator(ref):
    rows=sorted(ref,key=lambda i:key('public order',i))
    pairs=sorted({v['pair'] for v in ref.values() if v['part']=='balanced'},
                 key=lambda p:key('public pairs',p))
    numbers={p:j+1 for j,p in enumerate(pairs)}
    return {i:(j+1,numbers.get(ref[i]['pair'],0)) for j,i in enumerate(rows)}


def anonymous(name,prior):
    obs,ref,records,proof=combine(name)
    lengths={i:len(t) for i,u,t,p in visit([v['doc'] for v in ref.values()])}
    raw,chunks,bound=prior
    _,ranks,sig=ranking(name)
    codes=locator(ref)
    out=[]
    for i,(j,pair) in codes.items():
        refrow=ref[i]
        r=records[i]
        docs=r['materials']
        main=docs['aligned']
        q=r['text']
        first=refrow['doc']
        need(refrow['domain'] in CATEGORIES and refrow['part'] in ('balanced','risk','unknown')
             and refrow['truth'] in ('S','R','U') and bool(pair)==(refrow['part']=='balanced'),
             'Non-categorical public metadata')
        evidence={}
        coverage={}
        for v in ORDER:
            quoted=docs[resolved(r,v)]
            evidence[v]=hit(quoted,refrow)
            coverage[v]=surface(q,quoted)
        near=coverage['aligned']
        digest={ident(z) for t in main if len(z:=canonical(t['text']))>12}
        share=any(s['doc'] in raw for s in main)
        duplicate=bool(chunks & digest)
        flags=dict(train_overlap=share or duplicate,reused_doc=share,reused_span=duplicate,
             reference_reused=first in raw,future=years_over(q,refrow['year']),
             ruling=near['hint'],near_copy=near['copy'],many_dates=near['many_dates'],
             short=lengths[first]<=300,conditioned=near['state']!='na',screened=r['trigger'],
             new_material=obs[i]['expanded']['packet']!=obs[i]['aligned']['packet'],
             altered=obs[i]['add']['packet']!=obs[i]['aligned']['packet'],
             removed=bool(r['deleted']),open=obs[i]['aligned']['available'],
             wrong_open=obs[i]['wrong']['available'])
        methods={m:{k:obs[i][m]['verdict'][k] for k in NATIVE} for m in ACTIONS}
        methods['statement']={k:obs[i]['statement']['verdict'][k] for k in SENTENCES}
        tags={k:bool(refrow['tags'][k]) for k in ('year','number','unit','speech','negation','multi')}
        out.append(dict(id=j,pair=pair,year=int(refrow['year']),domain=refrow['domain'],
             truth=refrow['truth'],part=refrow['part'],tags=tags,flags=flags,
             rank=rankdata(ranks[i],refrow),source=evidence,coverage=coverage,pred=methods))
    return out,dict(**proof,search=sig,development=bound)


def ret(rows):
    rank={}
    for k in ('literal','topic'):
        rank[k]=[sum(0<r['rank'][k]<=j for r in rows) for j in (1,5,14,40)]
    for k in ('candidate','wide'):
        rank[k]=sum(r['rank'][k] for r in rows)
    sources={}
    for view in ORDER:
        fields={k:sum(r['source'][view][k] for r in rows) for k in ('document','thirty','majority')}
        for k in ('topic','enough','numerical','equal','converted','hint','ruling','copy','repeated'):
            fields[k]=sum(r['coverage'][view][k] for r in rows)
        for k in (*CHECK,'overall'):
            values=[r['coverage'][view]['state'] if k=='overall'
                    else r['coverage'][view]['fields'][k] for r in rows]
            fields[k]={a:values.count(a) for a in ('na','all','partial','other','missing')}
        sources[view]=fields
    transitions={}
    for a,b in [('literal','semantic'),('literal','aligned'),('semantic','aligned'),
                ('aligned','expanded'),('aligned','add')]:
        for k in ('document','thirty','majority'):
            wins=sum(int(not s['source'][a][k] and s['source'][b][k]) for s in rows)
            losses=sum(int(s['source'][a][k] and not s['source'][b][k]) for s in rows)
            transitions['.'.join((a,b,k))]=dict(gained=wins,lost=losses)
    return dict(n=len(rows),order=rank,views=sources,moves=transitions)

def focus_rows(rows):
    groups={'all':rows,'balanced':subset(rows),'risk':subset(rows,'risk'),
            'unknown':subset(rows,'unknown'),'S':subset(rows,'balanced','S'),
            'R':subset(rows,'balanced','R')}
    for flag in ('short','train_overlap','ruling','screened','altered','removed','new_material'):
        groups[flag]=[r for r in rows if r['flags'][flag]]
        groups['not_'+flag]=[r for r in rows if not r['flags'][flag]]
    for k in ('document','thirty','majority'):
        for a,b in ((True,True),(False,True),(False,False),(True,False)):
            groups[k+str(int(a))+str(int(b))]=[r for r in rows
                if r['source']['literal'][k]==a and r['source']['aligned'][k]==b]
    return groups


def differences(rows):
    pairs=[('literal.D','aligned.D'),('literal.X','aligned.X'),('semantic.X','aligned.X'),
           ('aligned.B','aligned.T'),('aligned.L','aligned.K'),('aligned.Q','aligned.F'),
           ('aligned.F','aligned.M'),('statement.Q0',MAIN)]
    pairs += [(a,MAIN) for a in BASES]
    pairs += [(a+'.'+s,b+'.'+s) for a,b in [('aligned','given'),('aligned','wrong'),
              ('aligned','expanded'),('aligned','add'),('aligned','redacted')]
              for s in ('D','L','K','X')]
    return {x+'→'+y:dict(balanced=changes(rows,x,y),support=changes(rows,x,y,'balanced','S'),
                 refute=changes(rows,x,y,'balanced','R'),risk=changes(rows,x,y,'risk'),
                 unknown=changes(rows,x,y,'unknown'),bounds=bootstrap(rows,x,y)) for x,y in pairs}


def table(rows):
    methods=[m+'.'+k for m in ACTIONS for k in NATIVE]+['statement.'+t for t in SENTENCES]
    groups=focus_rows(rows)
    counts={k:sum(r['flags'][k] for r in rows) for k in rows[0]['flags']}
    diagnostics={}
    for group,values in groups.items():
        diagnostics[group]={t:metrics(values,t) for t in
            ('literal.X','aligned.X','expanded.X','add.X','given.X','redacted.X','wrong.X')}
    return dict(gate=acceptance(rows),counts=counts,
                scores={m:metrics(rows,m) for m in methods},groups=slices(rows),
                effects=differences(rows),retrieval={k:ret(v) for k,v in groups.items()
                  if k in ('all','balanced','risk','unknown','S','R','short','not_short','screened')},
                specific=diagnostics)


def run(create):
    previous_data=previous()
    files={}
    inputs={}
    for name in HELD:
        rows,proof=anonymous(name,previous_data)
        files[name]=save(OUT/(name+'.json'),rows,create)
        files[name+'_statistics']=save(OUT/(name+'_statistics.json'),table(rows),create)
        inputs[name]=proof
    return stamp(ROOT/'news.json',dict(code=code(*PROGS),sources=inputs,anonymous=files,
               goals=sha(OUT/'GOALS.md')),create)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    print(run(p.parse_args().action=='create'))
