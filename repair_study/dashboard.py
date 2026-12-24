"""Build offline explorers. Only the local one receives redacted source snippets or notes."""
from argparse import ArgumentParser
import base64
import hashlib
from record_study import census
from record_study.core import encode
from record_study.hide import hide,mask_parts
from . import ledger,complete,reserve,predict,views,train,census as full,reserve_stats,reference,reference_stats
from .shared import HERE,RUN,OUT,GROUPS,code,sha,stamp,locked,read,need,write,keyed


def add_readings(rows,first,extra,refs):
    new=keyed([*first,*extra])
    need(len(new)==520 and set(new)=={r['id'] for r in rows if r['read'] is None},
         'Incorrect supplement')
    specified=keyed(refs)
    records=[]
    for r in rows:
        audit=r['read'] or new[r['id']]['read']
        rec=specified[r['id']]
        records.append(dict(r,read=dict(audit,H=rec['H']),literal=rec['literal']))
    return records


def shorten(row):
    pred={v+'.'+k:y for v,method in row['pred'].items() for k,y in method.items() if v!='evidence'}
    return dict(id=row['id'],pair=row['pair'],truth=row['truth'],part=row['part'],tags=row['tags'],
        pred=pred,audit={s:row['read'][s]['tag'] for s in 'ACJH' if s in row['read']},
        initial='Q' in row['read'],literal=row['literal'],
        hits={s:row['hits'][s]['document'] for s in 'ACJ'},logprob={k:row['qa'][k] for k in ('n','empty','given','difference')})


def private_note(item):
    return dict(reason=hide(item['reason']) if 'reason' in item else hide(item['focus']),
         quotes=[[a['section'],a['start'],a['end']] for a in item['citations']])


def private_cases(group,rows,added,specified):
    _,ref,notes,_=predict.evaluate(group)
    parts={s:views.select(group,s)[0] for s in 'ACJ'}
    public=keyed(rows)
    cases={}
    for i,(n,_) in census.locator(ref).items():
        p=public[n]
        need(p['truth']==ref[i]['truth'],'Link drift')
        q=hide(parts['A'][i]['text'])
        record=notes[i] if i in notes else added[i]
        need(set(record)&set('ACJ')==set(p['read'])&set('ACJ'),'Inconsistent sides')
        case=dict(q=q,focus=private_note(record['Q']) if 'Q' in record else None)
        for s in 'ACJ':
            doc=parts[s][i]
            if s in record:
                need(record[s]['packet']==doc['id'] and record[s]['category']==p['read'][s]['tag'],
                     'Wrong reading')
            case[s]=dict(docs=mask_parts(doc['passages']),note=private_note(record[s]) if s in record else None)
        h=specified[i]['H']
        need(h['category']==p['read']['H']['tag'] and h['group']==group,'Wrong reference')
        case['H']=dict(docs=[h['shown']],note=private_note(h))
        cases[n]=case
    return cases


def document(public,cases=None):
    css=(HERE/'study.css').read_text('utf8')
    js=(HERE/'study.js').read_text('utf8')
    token=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    payload=encode(dict(**public,cases=cases)).decode()
    raw=payload.replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    title='逐题检查 · 本机' if cases else '证据补全与误判控制'
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'sha256-{token}';object-src 'none';connect-src 'none';base-uri 'none';form-action 'none'">
<meta name="referrer" content="no-referrer">
<title>{title} · MiniFact</title><style>{css}</style></head>
<body><div id="root"></div><noscript>请允许此文件在本机运行脚本，或阅读同目录的报告。</noscript>
<script id="figures" type="application/json">{raw}</script><script>{js}</script>
</body></html>
""".encode('utf8')


def run(make):
    panels,parent=ledger.tables()
    primary,main_sig=full.tables()
    other,rest_sig=reserve_stats.tables()
    given,ref_sig=reference_stats.tables()
    panels={g:add_readings(rows,primary[g]['additional'],other[g]['additional'],given[g]['items'])
            for g,rows in panels.items()}
    files={'news':'news','readings':'readings','numbers':'numbers','withdraw':'withdraw','focus':'focus','swap':'swap','gaps':'gaps','boundary':'boundary'}
    raw={}
    refs={}
    for group,label in files.items():
        path=OUT/(label+'.json')
        refs[group]=sha(path)
        raw[group]=read(path)
    news=raw['news']
    numbers=raw['numbers']['table']
    rule,big,_,selected=train.chosen()
    refs.update(main=main_sig,other=rest_sig,reference=ref_sig)
    data=dict(rule=rule,big=big,boundary=raw['boundary'],news={n:{k:v for k,v in news[n].items()
         if k in ('primary','prior','all','paired','retrieval','logprob')} for n in GROUPS},
         readings=raw['readings'],withdraw=raw['withdraw'],numeric=numbers,
         focus={g:raw['focus']['news'][g]['summary'] for g in GROUPS},
         limits={g:{level:{k:v[k] for k in ('current','best','base','both')} for level,v in raw['gaps'][g].items()} for g in GROUPS},
         given={g:{k:given[g][k] for k in ('repeat','by','ceiling')} for g in GROUPS},
         swaps={axis:v['full'] for axis,v in raw['swap']['summary'].items()},
         challenge={k:raw['focus']['numeric'][k] for k in ('summary','verdicts')},
         review={g:dict(main=primary[g]['full'],more=primary[g]['order']['repeat'],
                            risk=other[g]['risk']['full'],unknown=other[g]['unknown']['full'],
                            controls=other[g]['repeat']) for g in GROUPS},
         items={g:[shorten(r) for r in panels[g]] for g in GROUPS})
    share=write(OUT/'comparison.html',document(data),make)
    a,_=complete.notes()
    b,_=reserve.notes()
    supplement={**a,**{i:r for i,r in b.items() if 'A' in r}}
    need(len(supplement)==1040,'Supplemental mapping')
    excerpts,_=reference.readings()
    cases={g:private_cases(g,panels[g],supplement,excerpts) for g in GROUPS}
    local=write(RUN/'inspection.html',document(data,cases),make)
    return stamp(ledger.HERE/'pages.json',dict(code=code('dashboard.py','study.css','study.js',
                  'record_study/hide.py','reserve_stats.py','census.py','reference_stats.py','reference.py'),selection=selected,ledger=parent,inputs=refs,
                  public=share,local=local),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
