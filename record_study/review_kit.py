"""Optional offline human check. Fifteen-minute size is not assumed; stop and resume locally."""
from argparse import ArgumentParser
from collections import Counter
import base64
import hashlib
import io
from pathlib import Path
import zipfile
from .core import RUN,MODULE,OUT,code,encode,ident,key,keyed,locked,need,read,save,sha,stamp,write
from .audit import DIR,sealed_rows
from .decision import HELD
from .inputs import links,panel

FOLDER=RUN/'review_pack'
TITLE='请帮忙核对材料.html'
ROLES=('A','B')
SCHEMA='minifact-blind-material-check-1'
SCOPE='https://huggingface.co/datasets/zxc123cc/TrendFact/tree/f0838d22138f341189602fb719998787875985fe'


def schedule():
    routed,signature=sealed_rows(DIR,'map.json','route')
    out=[]
    proofs={}
    for g in HELD:
        jobs=[i for i,r in routed.items() if r['split']==g]
        picked=sorted(jobs,key=lambda j:key('short human review',j))[:6]
        ix,proof=links(g)
        inputs,panelproof=panel(g)
        need(panelproof==proof,'Blind mismatch')
        proofs[g]=proof
        route=keyed(ix)
        packets=keyed(inputs)
        for j in picked:
            pid=route[routed[j]['raw']]['views']['aligned']
            t=packets[pid]
            out.append((j,dict(text=t['text'],sources=t['passages'])))
    need(len(out)==12,'Unexpected kit length')
    return out,dict(draw=signature,panels=proofs)


def questionnaire(material,role):
    need(role in ROLES,'Unknown desk')
    rows=[]
    index={}
    for uid,r in sorted(material,key=lambda x:key('independent ordering',role,x[0])):
        token=ident('blind card',role,uid,r)
        index[token]=uid
        rows.append(dict(card=token,**r))
    return dict(schema=SCHEMA,role=role,form=ident(role,rows),items=rows),index


def page(data):
    css=(MODULE/'screen.css').read_text('utf8')
    js=(MODULE/'review.js').read_text('utf8')
    token=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    raw=encode(data).decode('utf8').replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026')
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'sha256-{token}'; base-uri 'none'; form-action 'none'; object-src 'none'">
<title>材料核读 · {data['role']}</title><style>{css}
textarea{{width:100%;font:inherit;border:1px solid #98acb1;border-radius:8px;padding:10px;resize:vertical}}
.options button[aria-pressed=true],.go{{background:#00685d;color:white;border-color:#00685d}}
.options button:hover,.go:hover:not(:disabled){{background:#165751;color:white}}
.listnav{{display:flex;flex-wrap:wrap;gap:5px;margin:10px 0}}.listnav button{{padding:6px 11px}}.listnav .active{{box-shadow:0 0 0 2px #166e69}}
.listnav .finished{{background:#daefe7}}.reading{{line-height:1.8;max-height:none}}.choice{{margin:9px 0}}.upload{{width:100%}}
</style><body><div id="app"></div>
<script type="application/json" id="form">{raw}</script><script>{js}</script>
<footer>材料来自 Zhang 等人的 TrendFact（CC BY 4.0）所整理主张与网页库。此处截取少量片段进行内部研究核对，不含参考裁决。原网页内容权利归原作者。<br><span class="break">{SCOPE}</span><br>https://creativecommons.org/licenses/by/4.0/</footer>
</body></html>
""".encode('utf8')


def bundle(raw):
    data=io.BytesIO()
    with zipfile.ZipFile(data,'w') as z:
        entry=zipfile.ZipInfo(TITLE,(2026,12,22,0,0,0))
        entry.create_system=0
        z.writestr(entry,raw,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    return data.getvalue()


def build(create):
    selected,up=schedule()
    files={}
    for role in ROLES:
        q,ix=questionnaire(selected,role)
        body=page(q)
        a=write(FOLDER/role/TITLE,body,create)
        z=write(FOLDER/('MiniFact_material_'+role+'.zip'),bundle(body),create)
        data=save(FOLDER/('link_'+role+'.json'),ix,create)
        files[role]=dict(html=a,zip=z,index=data,version=q['form'])
    return stamp(FOLDER/'plan.json',dict(code=code('review_kit.py','review.js','screen.css'),
                 upstream=up,n=len(selected),files=files),create)


def validate(expected,response):
    need(isinstance(response,dict) and set(response)=={'schema','role','form','answers','process'}
         and all(expected[k]==response[k] for k in ('schema','role','form')),'Wrong form')
    need(response['process'] in ('solo','assisted','other'),'Missing review provenance')
    answers=keyed(response['answers'],'card')
    need(answers.keys()==keyed(expected['items'],'card').keys(),'Not the same twelve questions')
    for q in expected['items']:
        answer=answers[q['card']]
        need(set(answer)=={'card','verdict','reason','quote'} and
             answer['verdict'] in ('S','R','U','C') and isinstance(answer['reason'],str)
             and 4<=len(answer['reason'].strip())<=1200,'Incomplete reason or judgement')
        t=answer['quote']
        if t is None:
            need(answer['verdict']=='U','An explicit judgement requires an excerpt')
        else:
            need(set(t)=={'source','start','end','text'} and type(t['source']) is int
                 and 0<=t['source']<len(q['sources']),'Unknown source')
            source=q['sources'][t['source']]
            a,b=t['start'],t['end']
            need(type(a) is type(b) is int and 0<=a<b<=len(source) and t['text']==source[a:b]
                 and len(t['text'].strip())>=2,'Quotation mismatch')
    return answers


def compare(paths):
    build(False)
    items,_=schedule()
    decisions=[]
    for role,path in zip(ROLES,paths,strict=True):
        expected,ix=questionnaire(items,role)
        need(path.stat().st_size<500000,'Unexpected payload')
        response=read(path)
        result=validate(expected,response)
        decisions.append({ix[i]:r['verdict'] for i,r in result.items()})
        print(role,response['process'],Counter(decisions[-1].values()))
    a,b=decisions
    print('Agreed',sum(a[i]==b[i] for i in a),'/',len(a))
    print('Review again',sorted(i for i in a if a[i]!=b[i]))


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('create','verify','compare'))
    cli.add_argument('replies',nargs='*',type=Path)
    a=cli.parse_args()
    if a.action=='compare':
        need(len(a.replies)==2,'A and B reply paths required')
        compare(a.replies)
    else:
        print(build(a.action=='create'))
