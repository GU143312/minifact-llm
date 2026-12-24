"""Two-record accounting, separating the ability to form examples from the ability to verify them."""
from argparse import ArgumentParser
from collections import Counter
from decimal import Decimal
import re
from .core import RUN,OUT,code,key,keyed,locked,need,read,save,sha,stamp
from .inputs import links,panel
from .decision import blind
from .ons_set import ONS, VARIANTS, reference, table, time_series
from .ons_match import parse, solve, cells, ROW
from .ons_extend import FOLDER, PURPOSE

NEURAL=('D','L','K','B','T','X')
SYSTEMS=('digits','units','series','dated','both',*NEURAL)
FILES=['ons_metrics.py','ons_set.py','ons_match.py','ons_extend.py','decision.py','inputs.py']


def reduced(text,passages):
    """Ablations use the same parsed sentence. Only comparisons with record fields vary."""
    spec=parse(text)
    if not spec:
        return dict.fromkeys(SYSTEMS[:4],'I')
    facts,relation=spec
    numbers={abs(Decimal(ROW.fullmatch(t)['value'])) for s in passages for t in s.splitlines()[1:]}
    data=cells(passages)
    normalized={abs(z) for vs in data.values() for z,_,_ in vs}
    def test(options):
        return 'S' if all(abs(value) in options for *k,value in facts) else 'R'
    out=dict(digits=test(numbers),units=test(normalized))
    # Deliberately ignore either date, or both series and horizon. Use a matching value if
    # there are several possible rows. This probes the risk of opportunistic matching.
    for k,drop in (('series',2),('dated',0)):
        results=[]
        for s,h,month,rate in facts:
            hits={v for (a,b,c),vals in data.items() for v,i,j in vals
                    if ((a,b)==(s,h) if drop==2 else c==month)}
            results.append('S' if rate in hits else 'R' if hits else 'U')
        out[k]='R' if 'R' in results else 'U' if 'U' in results else 'S'
    return out


def inspected(p,ref,claim,m):
    u=solve(p['text'],p['passages'])
    spec=u['facts']
    expected=[(s,k,f'{y:04d}-{t:02d}') for s,k,y,t in ref['fields']]
    positions=[tuple(q['fields'])==f for q,f in zip(spec,expected)] if spec else [False,False]
    requested=[Decimal(q['requested'])==Decimal(z) for q,z in zip(spec,claim['amounts'])] if spec else [False,False]
    missing=dict(no_now=0,no_then=1).get(m)
    expected_status=['missing' if j==missing else 'different' if claim['changed']
                     and ref['edit']['index']==j else 'equal' for j in (0,1)]
    got=[z['status'] for z in spec]
    return dict(keys=positions,amounts=requested,aligned=bool(spec) and got==expected_status,
                status=u['reason'],steps=got,rule=u['prediction']),u


def expected():
    corpus,proof=reference()
    routing,sig=links('ons')
    data,sig2=panel('ons')
    need(sig==sig2,'Changed ONS packets')
    index=keyed(routing)
    text=keyed(data)
    values=time_series()
    events=[]
    for j,r in enumerate(sorted(corpus,key=lambda r:key('month',r['id'])),1):
        info=dict(id=j,year=r['year'],series=r['series'],availability=r['status'])
        if r['status']=='ok':
            info['which']='unmodified' if not r['edit'] else ('then' if r['edit']['index'] else 'now')
            info['views']={}
            for q in r['entries']:
                variant='changed' if q['changed'] else 'original'
                result={}
                for m in VARIANTS:
                    pid=index[q['id']]['views'][m]
                    p=text[pid]
                    claim=r['edit']['text'] if q['changed'] else r['bullet']['text']
                    expected=table([tuple(x) for x in r['fields']],values,r['id'],m)
                    need(p['text']==claim and p['passages']==expected,'Altered number intervention')
                    details,reason=inspected(p,r,q,m)
                    rule=reduced(p['text'],p['passages'])
                    rule['both']=reason['prediction']
                    result[m]=dict(truth=q['truth'][m],audit=details,output=rule)
                info['views'][variant]=result
        events.append((info,r))
    need(len(events)==184 and len(index)==sum(len(r['entries']) for r in corpus),'Incomplete ONS')
    return events,dict(ledger=proof,materials=sig)


def evaluate():
    events,proof=expected()
    answers,digest=blind('ons')
    need(set(answers)=={e['id'] for _,r in events for e in r['entries']},'Missing ONS response')
    for info,r in events:
        for q in r['entries']:
            which='changed' if q['changed'] else 'original'
            for m in VARIANTS:
                entry=answers[q['id']][m]['verdict']
                info['views'][which][m]['output'].update({k:entry[k] for k in NEURAL})
    return [v for v,r in events],dict(**proof,blind=digest)


def summary(rows,names=SYSTEMS):
    counts={k:0 for k in ('n','correct','S','R','U','I','supported','refuted','insufficient')}
    counts.update(strict=0,missed=0,fp=0,stopped=0,true_stop=0,wrong_stop=0)
    result={}
    for k in names:
        v=counts.copy()
        for item in rows:
            y,p=item['truth'],item['output'][k]
            v['n']+=1
            v[p]+=1
            v['correct']+=int(y==p)
            v[{'S':'supported','R':'refuted','U':'insufficient'}[y]]+=1
            v['strict']+=int(y=='R' and p=='S')
            v['missed']+=int(y=='R' and p!='R')
            v['fp']+=int(y=='S' and p=='R')
            v['stopped']+=int(y=='U' and p=='U')
            v['true_stop']+=int(y=='S' and p=='U')
            v['wrong_stop']+=int(y=='R' and p=='U')
        result[k]=v
    return result


def group(records,names=SYSTEMS):
    good=[r for r in records if r['availability']=='ok']
    results={}
    for variant in ('original','changed'):
        usable=[r['views'][variant] for r in good if variant in r['views']]
        block={m:summary([v[m] for v in usable],names) for m in VARIANTS}
        if variant=='changed':
            for answer,name in [('U','contradiction_removed'),('R','contradiction_visible')]:
                rows=[v[m] for v in usable for m in ('no_now','no_then') if v[m]['truth']==answer]
                need(len(rows)==len(usable),'Missing opposite withdrawal')
                block[name]=summary(rows,names)
            for which in ('then','now'):
                block[which]=summary([r['views']['changed']['full'] for r in good
                                      if r['which']==which],names)
        ablation={}
        for k in names:
            ablation[k]=dict(all_four=sum(all(v[m]['output'][k]==v[m]['truth'] for m in VARIANTS)
                            for v in usable),unit_flips=sum(v['full']['output'][k]!=v['basis']['output'][k]
                            for v in usable),unit_losses=sum(v['full']['output'][k]==v['full']['truth']
                            and v['basis']['output'][k]!=v['basis']['truth'] for v in usable))
        block['joint']=ablation
        block['keys']=sum(all(v['full']['audit']['keys']) for v in usable)
        block['rates']=sum(all(v['full']['audit']['amounts']) for v in usable)
        block['attributed']=sum(all(v[m]['audit']['aligned'] for m in VARIANTS) for v in usable)
        results[variant]=block
    return dict(slots=len(records),eligible=len(good),reasons=dict(Counter(r['availability']
                for r in records)),**results)


def additional():
    meta,sig=locked(FOLDER/'lock.json')
    need(sha(FOLDER/'results.json')==meta['data'],'Early period changed')
    data=read(FOLDER/'results.json')
    expected=dict(full='S',basis='S',no_now='U',no_then='U',wrong_now='R',wrong_then='R')
    items=[]
    for j,r in enumerate(sorted(data,key=lambda r:key('language',r['id'])),1):
        x=dict(id=j,year=r['year'],series=r['series'],status=r['status'],split=r.get('bullet',{}).get('split',False))
        for m in ('original','revised'):
            z=r.get(m,{})
            x[m]=dict(status=z.get('status','missing'),
                      passed={v:bool(z.get('status')=='ok' and z['readings'][v]['prediction']==expected[v])
                              for v in PURPOSE})
        items.append(x)
    return items,sig


def summarize(records):
    out={'overall':group(records)}
    for field in ('series','year'):
        for val in sorted({r[field] for r in records}):
            out[str(val)]=group([r for r in records if r[field]==val])
    return out


def compute(create):
    rows,proof=evaluate()
    other,extra=additional()
    stats=summarize(rows)
    public=save(OUT/'numbers.json',dict(records=rows,early=other),create)
    tables=save(OUT/'number_statistics.json',stats,create)
    return stamp(RUN/'exports'/'numbers.json',dict(code=code(*FILES),primary=proof,extra=extra,
                 data=public,statistics=tables),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=['create','verify'])
    print(compute(cli.parse_args().action=='create'))
