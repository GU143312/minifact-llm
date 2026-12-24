"""Two offline views from the same anonymous data. Text and coordinates stay on the data drive."""
from argparse import ArgumentParser
import base64
import hashlib
from .core import MODULE,OUT,RUN,code,encode,key,keyed,locked,need,read,sha,stamp,write
from .inputs import links,panel
from .census import locator
from .decision import HELD,chosen
from .supplement import combine,redact
from .audit import DIR,VIEWS,panel_items,parts_after,reviewed,sealed_rows
from .whole import data as whole_data, reviewed as whole_review
from .recheck import data as supplemental, reviewed as supplement_review
from .hide import mask_item,hide
from . import pool
from .ons_set import reference
from .extract import automatic
from .atoms import FOLDER as SEMANTIC

PLAIN=OUT/'comparison.html'
PRIVATE=RUN/'inspection.html'
CSS=MODULE/'screen.css'
JS=MODULE/'screen.js'
SOURCES=['screen.css','screen.js','book.py','audit.py','ons_set.py','supplement.py','extract.py','atoms.py','probe.py','stopping.py','whole.py','hide.py','scope.py','recheck.py','lift.py','pool.py','pool_stats.py']


def localized(entry):
    return dict(reason=hide(entry['reason']),citations=[
        {k:p[k] for k in ('section','start','end')} for p in entry['citations']])


def details(name):
    main,ref,items,proof=combine(name)
    codes=locator(ref)
    targets=read(DIR/'facts.json')
    refs={r['raw']:j for j,r in sealed_rows(DIR,'map.json','route')[0].items() if r['split']==name}
    lookup=sealed_rows(DIR/'pages','map.json','route')[0]
    notes=reviewed()[0]
    originals=panel_items()[0]
    cut_notes=reviewed('cuts')[0]
    shortened=sealed_rows(DIR/'cuts','map.json','route')[0]
    full=whole_review()[0]
    blind=whole_data()[0]
    mapping_whole={r['raw']:r['id'] for r in whole_data('route')[0].values() if r['split']==name}
    extra=supplement_review()[0]
    additional=supplemental()[0]
    second_routes=supplemental('route')[0]
    unions=pool.data('route')[0]
    versions=pool.data()[0]
    judgements=pool.reviewed()[0]
    proposed,_=automatic()
    ledger=SEMANTIC/'matching.json'
    need(sha(ledger)==locked(SEMANTIC/'lock.json')[0]['data'],'Changed semantics')
    mapping=read(ledger)
    data={}
    for raw,x in items.items():
        v=refs.get(raw)
        o=dict(text=x['text'],pages=x['materials'],trigger=x['trigger'])
        if x['deleted']:
            o['pages']['redacted']=[dict(text=y) for y in redact(x['materials']['aligned'])[0]]
        if v:
            o.update(subject=targets[v]['subject'],facts=targets[v]['facts'],
                     automatic=proposed[v]['rows'],meaning=mapping[v],
                     audit={k:notes[lookup[v+'-'+k]['review']] for k in VIEWS})
            for mode in ('key','removed'):
                link=shortened.get(v+'-'+mode)
                if not link:
                    continue
                j=link['source']
                parts=parts_after(originals[j],notes[j],mode=='key')
                o['pages'][mode]=[dict(text=t) for t in parts]
                if link['reuse']=='empty':
                    entry=dict(facts='U'*len(o['facts']),verdict='U',citations=[],reason='没有留下文字。')
                elif link['reuse']:
                    entry=notes[link['reuse']]
                else:
                    entry=cut_notes[link['review']]
                o['audit'][mode]=entry
        o=mask_item(o)
        j=mapping_whole[raw]
        second=full[j]
        need(o['text']==blind[j]['text'] and
             [r['text'] for r in o['pages']['aligned']]==blind[j]['passages'],'Wrong review materials')
        o['whole']=localized(second)
        o['lift']={}
        route=second_routes[raw]
        need(route['original']==j and route['split']==name,'Retest routing')
        for a,z in route['variants'].items():
            t=z['review']
            binding=additional[t] if t else blind[j]
            need(o['text']==binding['text'] and
                 [r['text'] for r in o['pages'][a]]==binding['passages'],'Changed retest evidence')
            o['lift']['repeat' if a=='aligned' else a]=localized(extra[t]) if t else o['whole']
        if raw in unions:
            d=unions[raw]
            need((d['split'],d['index'])==(name,codes[raw][0]),'Wrong pooled reading')
            o['pool']={}
            for k,arm in d['arms'].items():
                if k=='context' and not d['added']:
                    continue
                v=arm['review']
                text=versions[v]
                need(o['text']==hide(text['text']),'Pooled question drift')
                passages=[dict(**span,text=s,page=p) for span,s,p in
                          zip(arm['spans'],text['passages'],text['pages'],strict=True)]
                o['pool'][k]=dict(**localized(judgements[v]),passages=passages)
        data[codes[raw][0]]=o
    return data


def numbers():
    cases,_=reference()
    routing=keyed(links('ons')[0])
    docs=keyed(panel('ons')[0])
    items={}
    for j,r in enumerate(sorted(cases,key=lambda x:key('month',x['id'])),1):
        if r['status']!='ok':
            continue
        q={}
        for z in r['entries']:
            ids=routing[z['id']]['views']
            q['changed' if z['changed'] else 'original']=docs[ids['full']]['text']
        e=routing[r['entries'][0]['id']]['views']
        items[j]=dict(month=r['month'],claims=q,records={v:docs[i]['passages'] for v,i in e.items()})
    return items


def public():
    data={}
    verdict=read(OUT/'selection.json')['winner']['settings']
    proof=read(OUT/'evidence.json')
    evidence=read(OUT/'ranking.json')
    clean=read(OUT/'probe.json')['groups']
    cuts=read(OUT/'stopping.json')
    atoms=read(OUT/'atomic.json')
    grounds=read(OUT/'grounds.json')
    lift=read(OUT/'lift.json')
    cases=read(OUT/'pool.json')
    pooled=read(OUT/'pool_stats.json')['groups']
    for k in HELD:
        news=read(OUT/(k+'.json'))
        stats=read(OUT/(k+'_statistics.json'))
        need(all(i==x['id']==y['id']==z['id'] for i,(x,y,z) in
                 enumerate(zip(news,grounds[k],lift[k],strict=True),1)),'Dashboard alignment')
        data[k]=dict(rows=news,gate=stats['gate'],retrieval=stats['retrieval']['all'],
                     review=proof[k],bounds=evidence[k],atomic=atoms[k],grounds=grounds[k],lift=lift[k],
                     pool=cases[k],pooled=pooled[k],controls=clean[k]['statistics'],stopping=cuts[k]['counts'])
    return dict(news=data,choice=verdict,numeric=read(OUT/'numbers.json'))


def html(payload,private):
    js=JS.read_text('utf8')
    css=CSS.read_text('utf8')
    token=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    data=encode(payload).decode('utf8').replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    need('</script' not in js.lower() and '</style' not in css.lower(),'Broken application assets')
    title='MiniFact · 逐题材料' if private else 'MiniFact · 结果对照'
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{token}'; base-uri 'none'; form-action 'none'; object-src 'none'">
<title>{title}</title><style>{css}</style></head>
<body><div id="app"></div><noscript>在本地浏览器启用 JavaScript 后可切换对照。</noscript>
<script type="application/json" id="records">{data}</script><script>{js}</script></body></html>
""".encode('utf8')


def build(create):
    data=public()
    need(data['choice']==chosen()[0],'Public choice drift')
    a=write(PLAIN,html(data,False),create)
    data['raw']={n:details(n) for n in HELD}
    data['official']=numbers()
    b=write(PRIVATE,html(data,True),create)
    return stamp(RUN/'exports'/'book.json',dict(code=code(*SOURCES),public=a,private=b),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('create','verify'))
    print(build(cli.parse_args().action=='create'))
