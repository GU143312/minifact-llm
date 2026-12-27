"""Offline, read-only comparison. Raw text must never appear in a repository file."""
from argparse import ArgumentParser
from base64 import b64encode
from hashlib import sha256
import json
import re

from record_study.hide import hide, mask_parts
from record_study.core import encode
from . import (arguments,argument_data,blind,dashboard,further,further_read,ledger,reasons)
from .shared import HERE,RUN,code,locked,need,read,sha,stamp,write


FILES=('reason_page.py','arguments.py','argument_data.py','reason.js','reason.css','dashboard.py',
       'followup.py','further_read.py','record_study/hide.py')
LOCAL=RUN/'reason_review.html'


def originals():
    info,proof=locked(ledger.HERE/'pages.json')
    page=RUN/'inspection.html'
    need(info['local']==sha(page),'Check original reading page before exporting')
    blob=re.search(r'<script id="figures" type="application/json">(.*?)</script>',
                   page.read_text('utf8'),re.S)
    need(blob is not None,'Missing local data')
    return json.loads(blob.group(1))['cases'],proof


def rereads():
    out={}
    paths={}
    for step in further_read.STEPS:
        root,pages,sig=further_read.load(step)
        finished,paths[step]=locked(root/'end.json')
        need(finished['plan']==sig,'Plan drift')
        for t,page in zip(read(root/'link.json'),pages,strict=True):
            v=locked(blind.file(root,t['id']))[0]
            need(v['plan']==sig and page['id']==t['id'],'Wrong record')
            note=v['observation']
            key=(t['group'],t['num'],t['side'])
            need(key not in out,'Duplicate assessment')
            out[key]=dict(verdict=note['verdict'],tag=note['category'],
                          body=page['passages'],note=dashboard.private_note(note))
    need(len(out)==864,'Expected both readings for all follow-up items')
    return out,paths


def validate(parts,note):
    for k,a,b in note['quotes']:
        need(0<=k<len(parts) and 0<=a<b<=len(parts[k]),'Invalid displayed offsets')


def merge_masks(first,second):
    """Redactions may differ at boundaries. Keep the union in each shared passage."""
    need(len(first)==len(second),'Altered paragraph')
    if first==second:
        return first
    need(all(a==b or '＊' in (a,b) for a,b in zip(first,second,strict=True)),'Altered text')
    return ''.join(a if a==b else '＊' for a,b in zip(first,second,strict=True))


def entry(g,r,case,packets,reread,audit):
    j=r['id']
    x=r['pred']['aligned']['X']
    y=r['pred']['joint']['Y']
    docJ=case['J']['docs']
    docH=case['H']['docs']
    w=mask_parts(packets['W']['passages'])
    n=len(docJ)
    need(len(docH)==1 and hide(packets['W']['text'])==case['q'] and
         mask_parts(packets['J']['passages'])==docJ and len(w)==n+r['extra']['n'],
         'Display link mismatch')
    for i,t in enumerate(docJ):
        w[i]=merge_masks(t,w[i])
    notes={'first':case['J']['note'],'H':case['H']['note']}
    validate(w[:n],notes['first'])
    validate(docH,notes['H'])
    reader=r['extra']['reader']
    if reader:
        for s in ('J','W'):
            a=reread[g,j,s]
            need((a['verdict'],a['tag'])==(reader[s]['answer'],reader[s]['tag'])
                 and a['body']==mask_parts(packets[s]['passages']),'Review mismatch')
            notes[s]=a['note']
            validate(w[:n] if s=='J' else w,notes[s])
    comment=None
    if audit:
        layer,v,t=audit
        need(v['passages'][0]==docH[0] and v['text']==case['q'] and
             argument_data.take(layer,v,t)==r['audit'],'Explanation mismatch')
        comment=dict(reason=hide(t['notes']),quotes=[[x['section'],x['start'],x['end']]
                     for x in t['citations']],explanation=v['passages'][1])
        validate([*v['passages'],v['text']],comment)
    need(bool(comment)==bool(r['audit']),'Reading missing')
    joint={model:{k:r['pred'][model][k] for k in ('direct','match')} for model in ('joint','nine')}
    return dict(g=g,id=j,part=r['part'],truth=r['truth'],x=x,y=y,kind=arguments.rowtype(r),
         claim=case['q'],H=docH[0],docs=w,base=n,notes=notes,reader=reader,
         first=r['prev']['answer'],h=r['H'],end=r['end'],a=r['audit'],comment=comment,
         seen=[r['in_J'],r['in_W']],extra=r['extra']['choices'],joint=joint)


def build():
    report,parents=locked(argument_data.PROOF)
    need(sha(argument_data.PATH)==report['output'],'Unverified audit')
    old,proof=originals()
    again,refs=rereads()
    reviews,_,sealed=reasons.finished()
    need(sealed==report['parents']['readings'],'Wrong explanation version')
    docs,links,src=further.lookup()
    panels,data=arguments.records()
    rows=[]
    for g,panel in panels.items():
        numbers=further_read.number(links,g)
        for r in panel:
            if r['audit'] or r['extra']['reader']:
                j=r['id']
                d=further_read.content(numbers[j],links,docs)
                rows.append(entry(g,r,old[g][str(j)],d,again,reviews.get((g,j))))
    need(len({(r['g'],r['id']) for r in rows})==len(rows) and
         sum(bool(r['comment']) for r in rows)==data['selected'] and
         sum(bool(r['reader']) for r in rows)==432,'Lost annotations')
    return rows,dict(inputs=src,previous=proof,second=refs,arguments=parents)


def document(rows):
    js=(HERE/'reason.js').read_text('utf8')
    css=(HERE/'reason.css').read_text('utf8')
    token=b64encode(sha256(js.encode('utf8')).digest()).decode('ascii')
    text=encode(rows).decode('utf8').replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="referrer" content="no-referrer">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';script-src 'sha256-{token}';connect-src 'none';base-uri 'none';form-action 'none';object-src 'none'">
<title>MiniFact · 证据与解释核对 | 仅限本机</title><style>{css}</style></head>
<body><div id="root"></div><noscript>请在离线环境允许当前文件执行脚本。</noscript>
<script type="application/json" id="rows">{text}</script><script>{js}</script></body></html>
""".encode('utf8')


def run(make):
    rows,parents=build()
    page=write(LOCAL,document(rows),make)
    print('Offline case comparison:',len(rows),'unique items')
    return stamp(reasons.AREA/'page.json',dict(code=code(*FILES),parents=parents,output=page,
                                              n=len(rows)),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    print(run(p.parse_args().action=='create'))
