"""Local blinded second reading, with reproducible selection and literal citation coordinates."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
import re
from .core import RUN,OUT,code,key,keyed,locked,need,read,save,sha,stamp,write
from .decision import HELD,evaluated
from .inputs import packet,write_panel
from .cohort import get
from .supplement import windows,resolved

DIR=RUN/'review'
VIEWS=('literal','aligned','add','given')
FILES=['audit.py','supplement.py','decision.py','inputs.py','cohort.py']
CUTS=re.compile(r'[。！？；;\n]+')
SYM={'S','R','U','C'}


def stratify(ref):
    order=sorted({q['pair'] for q in ref.values() if q['part']=='balanced'},key=lambda i:key('audit pair',i))
    need(len(order)==200,'Expected 200 pairs')
    selected=[i for i,q in ref.items() if q['part']=='balanced' and q['pair'] in set(order[:24])]
    for part in ('risk','unknown'):
        extra=sorted((i for i,q in ref.items() if q['part']==part),key=lambda i:key('audit extra',i))
        selected+=extra[:12]
    need(Counter(ref[i]['truth'] for i in selected)==dict(S=24,R=36,U=12),'Review scope')
    return selected


def prepare(create):
    queue=[]
    parents={}
    for name in HELD:
        _,ref,sig=evaluated(name)
        parents[name]=sig
        docs=keyed(get(name)[0])
        queue.extend((name,i,docs[i]['text']) for i in stratify(ref))
    queue.sort(key=lambda t:key('order questions',t[1]))
    hidden=[dict(id='Q%03d'%j,split=name,raw=i) for j,(name,i,text) in enumerate(queue,1)]
    shown=[dict(id='Q%03d'%j,text=text) for j,(name,i,text) in enumerate(queue,1)]
    a=save(DIR/'map.json',hidden,create)
    b=save(DIR/'blind.json',shown,create)
    return stamp(DIR/'plan.json',dict(code=code(*FILES),parents=parents,rules=sha(OUT/'FOLLOWUP.md'),
                 route=a,questions=b,n=len(queue)),create)


def sealed_rows(path,filename,kind):
    cfg,sig=locked(path/'plan.json')
    need(sha(path/filename)==cfg[kind],'Wrong blinded items')
    return keyed(read(path/filename)),sig


def prompts():
    return sealed_rows(DIR,'blind.json','questions')[0]


def rows(path):
    records={}
    for p in sorted(path.glob('*.txt')):
        for raw in p.read_text('utf-8-sig').splitlines():
            if not raw.strip():
                continue
            i,*cells=[v.strip() for v in raw.split('|')]
            need(i not in records and cells and all(cells),'Duplicate or empty value '+i)
            records[i]=cells
    return records


def facts(complete=True):
    expected=prompts()
    result={}
    for i,cols in rows(DIR/'claims').items():
        need(i in expected and 2<=len(cols)<=10 and len(set(cols[1:]))==len(cols)-1,'Invalid target '+i)
        result[i]=dict(id=i,text=expected[i]['text'],subject=cols[0],facts=cols[1:])
    if complete:
        need(expected.keys()==result.keys(),'Questions missing')
    return result


def alloc(pairs,prefix):
    ids=sorted({v['packet'] for v in pairs},key=lambda s:key('blind materials',s))
    return {v:prefix+'%03d'%j for j,v in enumerate(ids,1)}


def materials(create):
    data=facts()
    route,proof=sealed_rows(DIR,'map.json','route')
    chosen={n:windows(n) for n in HELD}
    by={}
    queue=[]
    for i,x in route.items():
        r=chosen[x['split']][0][x['raw']]
        need(data[i]['text']==r['text'],'Wrong question')
        for m in VIEWS:
            p=r['materials'][resolved(r,m)]
            parts=[s['text'] for s in p]
            pid=packet(r['text'],parts)['id']
            v=dict(question=i,passages=parts)
            need(v==by.setdefault(pid,v),'Packet collision')
            queue.append(dict(id=i+'-'+m,question=i,mode=m,packet=pid))
    names=alloc(queue,'P')
    for r in queue:
        r['review']=names[r['packet']]
    blinded=[dict(id=i,**by[pid]) for pid,i in names.items()]
    d=DIR/'pages'
    a=save(d/'map.json',queue,create)
    b=save(d/'blind.json',blinded,create)
    c=save(DIR/'facts.json',data,create)
    return stamp(d/'plan.json',dict(code=code(*FILES),questions=proof,facts=c,
               windows={n:s for n,(q,s) in chosen.items()},route=a,packets=b,n=len(blinded)),create)


def panel_items(kind='pages'):
    cfg,s=locked(DIR/'pages'/'plan.json')
    need(cfg['facts']==sha(DIR/'facts.json'),'Changed fact list')
    return sealed_rows(DIR/kind,'blind.json','packets')[0],read(DIR/'facts.json')


def joint(labels):
    need(labels and set(labels)<=SYM,'Invalid evidence labels')
    return 'R' if 'R' in labels else 'S' if set(labels)=={'S'} else 'U'


def cite(parts,tag):
    # e.g. 2:短引 or 2.3:短引. An omitted occurrence points to the first exact match.
    ref,quote=tag.split(':',1)
    a,d,b=ref.partition('.')
    j=int(a)-1
    need(0<=j<len(parts) and len(quote.strip())>=2,'Missing quotation '+tag)
    raw=parts[j]
    hits=[m.start() for m in re.finditer(re.escape(quote),raw)]
    which=int(b)-1 if d else 0
    need(0<=which<len(hits),'Non-verbatim quotation '+tag)
    p=hits[which]
    need(raw[p:p+len(quote)]==quote,'Broken quote')
    lo=max((s.end() for s in CUTS.finditer(raw,0,p)),default=0)
    end=CUTS.search(raw,p+len(quote))
    hi=end.end() if end else len(raw)
    return dict(section=j,start=p,end=p+len(quote),quote=quote,occurrences=len(hits),
                left=lo,right=hi)


def review(page,targets,cols):
    labels,citations,note=cols
    need(len(targets)==len(labels) and len(note)>=4,'One judgement per fact and a reason')
    verdict=joint(labels)
    cites=[]
    if citations!='-':
        for k in citations.split('~'):
            cites.append(cite(page['passages'],k))
    need(cites or (verdict=='U' and set(labels)=={'U'}),'Uncited positive or negative evidence')
    return dict(id=page['id'],question=page['question'],verdict=verdict,
                facts=labels,citations=cites,reason=note)


def completed(kind='pages',complete=True):
    blinded,targets=panel_items(kind)
    records={}
    problems=[]
    for i,cols in rows(DIR/kind/'notes').items():
        try:
            page=blinded[i]
            records[i]=review(page,targets[page['question']]['facts'],cols)
        except (ValueError,KeyError,IndexError) as err:
            problems.append([i,str(err)])
    need(not problems,'Invalid reviews '+str(problems))
    if complete:
        need(blinded.keys()==records.keys(),'Incomplete evidence review')
    return records


def lock(kind,create):
    metadata,sig=locked(DIR/kind/'plan.json')
    data=completed(kind)
    d=DIR/kind
    digest=save(d/'reviewed.json',data,create)
    return stamp(d/'lock.json',dict(plan=sig,results=digest,n=len(data),
        facts=sum(len(p['facts']) for p in data.values()),quotes=sum(len(p['citations']) for p in data.values()),
        origin='same Agent, outcome fields hidden, no independent human review'),create)


def reviewed(kind='pages'):
    d=DIR/kind
    meta,sig=locked(d/'lock.json')
    need(sha(d/'reviewed.json')==meta['results'] and meta['plan']==locked(d/'plan.json')[1],
         'Evidence judgement drift')
    return read(d/'reviewed.json'),sig


def parts_after(page,entry,keep):
    out=[]
    for j,s in enumerate(page['passages']):
        hits=[(v['left'],v['right']) for v in entry['citations'] if v['section']==j]
        flags=[not keep]*len(s)
        for x,y in hits:
            flags[x:y]=[keep]*(y-x)
        # Keep separate chunks visibly separated. No text is scanned into a new assertion.
        spans=[(m.start(),m.end()) for m in re.finditer('1+',''.join('1' if z else '0' for z in flags))]
        raw='…'.join(s[a:b].strip() for a,b in spans if s[a:b].strip())
        if raw:
            need(len(raw)<=len(s),'Unexpected growth after clipping')
            out.append(raw)
    return out

def abridge(create):
    review,sig=reviewed()
    packets,targets=panel_items()
    route,up=sealed_rows(DIR/'pages','map.json','route')
    prepared=[]
    blinded={}
    schedule=[]
    previous={r['packet']:r['review'] for r in route.values()}
    for i in sorted(targets):
        raw=route[i+'-given']['review']
        if review[raw]['verdict']=='U':
            continue
        q=packets[raw]
        requests={}
        for mode,keep in (('key',True),('removed',False)):
            parts=parts_after(q,review[raw],keep)
            value=packet(targets[i]['text'],parts)
            pid=value['id']
            requests[mode]=value
            reuse=previous.get(pid)
            if not parts:
                reuse='empty'
            if not reuse:
                blinded[pid]=dict(question=i,passages=parts)
            prepared.append(dict(id=i+'-'+mode,question=i,mode=mode,packet=pid,source=raw,reuse=reuse))
        schedule.append((i,requests))
    names=alloc([r for r in prepared if not r['reuse']],'R')
    for r in prepared:
        r['review']=r['reuse'] or names[r['packet']]
    items=[dict(id=i,**blinded[pid]) for pid,i in names.items()]
    d=DIR/'cuts'
    a=save(d/'map.json',prepared,create)
    b=save(d/'blind.json',items,create)
    source=stamp(d/'plan.json',dict(code=code(*FILES),original=up,judgements=sig,
                 route=a,packets=b,n=len(items)),create)
    return write_panel('ablation',schedule,dict(review=source),FILES,create)


def display(kind,lo,hi):
    if kind=='claims':
        for i,r in prompts().items():
            if lo<=int(i[1:])<=hi:
                print(i,r['text'])
    else:
        pages,targets=panel_items(kind)
        for i,r in pages.items():
            if lo<=int(i[1:])<=hi:
                q=targets[r['question']]
                print(i,q['text'],'◈','／'.join(q['facts']))
                for j,t in enumerate(r['passages'],1):
                    print(j,' '.join(t.split()))


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('task',choices=['prompts','pages','lock','cut','done'])
    cli.add_argument('action',choices=['create','verify'])
    a=cli.parse_args()
    entry={'prompts':prepare,'pages':materials,'lock':lambda v:lock('pages',v),
           'cut':abridge,'done':lambda v:lock('cuts',v)}
    print(entry[a.task](a.action=='create'))
