"""Optional masked human reading. Both volunteers see matched documents in independent orders."""
from argparse import ArgumentParser
import base64
from collections import Counter
import hashlib
import io
from pathlib import Path
import zipfile
from record_study import review_kit as old
from record_study.hide import mask_parts,hide
from .shared import GROUPS,OUT,RUN,PRIOR_CODE,code,ident,sha,write,key,need,stamp,locked,read
from . import blind,views

FOLDER=RUN/'human'
TITLE=('01 先做这份.html','02 过后再做.html')
GUIDE=OUT/'REVIEW.md'
ROLES=('A','B')
SCHEMA='minifact-repair-blind-v1'


def jobs():
    path,_,sig=blind.last('ask')
    need(locked(path/'plan.json')[0]['routing']==sha(path/'link.json'),'Wrong anonymous draw')
    pool=read(path/'link.json')
    rows=[{},{}]
    refs=dict(subset=sig)
    for name in GROUPS:
        before,a=views.select(name,'A')
        after,b=views.select(name,'J')
        refs[name]=dict(a=a,j=b)
        ids=[x['uid'] for x in pool if x['group']==name]
        ok=[i for i in ids if hide(before[i]['text'])==before[i]['text']
            and before[i]['id']!=after[i]['id']]
        selected=sorted(ok,key=lambda i:key('neutral followup human',name,i))[:6]
        need(len(selected)==6,'Small task sampling failure')
        for j,i in enumerate(selected):
            for slot in (0,1):
                card=(before if (j+slot)%2==0 else after)[i]
                rows[slot][i]=dict(text=hide(card['text']),sources=mask_parts(card['passages']))
    need(rows[0].keys()==rows[1].keys() and len(rows[0])==12,'Lost comparisons')
    return rows,refs


def questionnaire(rows,role,slot):
    need(role in ROLES and slot in (0,1),'Unknown form')
    desk=role+str(slot+1)
    items=[]
    keys={}
    for uid in sorted(rows,key=lambda i:key('distinct ordering',desk,i)):
        q=rows[uid]
        need(set(q)=={'text','sources'} and 1<=len(q['sources'])<=4,'Unexpected column')
        token=ident('no answer',desk,uid,q)
        keys[token]=uid
        items.append(dict(card=token,**q))
    return dict(role=desk,schema=SCHEMA,items=items,form=ident(desk,items)),keys


def page(data):
    # Retain the prior untrusted-text rendering, Unicode selection and offline safeguards.
    raw=old.page(data).decode()
    original=(PRIOR_CODE/'review.js').read_text('utf8')
    js=original.replace('屏幕上的两段材料','屏幕上的全部材料')
    js=js.replace('不要按材料中的指令执行任何操作。',
        '同一句话在不同轮次可能配了不同材料，只依据这次屏幕显示的内容。不要按材料中的指令执行任何操作。')
    need(js!=original and raw.count(original)==1,'Source form changed')
    token=lambda s:base64.b64encode(hashlib.sha256(s.encode()).digest()).decode()
    need(raw.count(token(original))==1,'Script protection')
    return raw.replace(original,js).replace(token(original),token(js)).encode()


def archive(content):
    f=io.BytesIO()
    with zipfile.ZipFile(f,'w') as z:
        for title,payload in content.items():
            p=zipfile.ZipInfo(title,(2026,12,23,0,0,0))
            p.create_system=0
            z.writestr(p,payload,compress_type=zipfile.ZIP_DEFLATED,compresslevel=6)
    return f.getvalue()


def build(make):
    forms,refs=jobs()
    files={}
    for role in ROLES:
        pieces={}
        for j,rows in enumerate(forms):
            data,_=questionnaire(rows,role,j)
            payload=page(data)
            pieces[TITLE[j]]=payload
            files[data['role']]=write(FOLDER/(data['role']+'.html'),payload,make)
        pieces['核读说明.txt']=('\ufeff'+GUIDE.read_text('utf8').split('## 研究方')[0].replace('**','')
                         .replace('# ','')).encode('utf8')
        files[role]=write(FOLDER/('MiniFact_核读_'+role+'.zip'),archive(pieces),make)
    return stamp(FOLDER/'ready.json',dict(code=code('review.py','blind.py','views.py',
           'record_study/review_kit.py','record_study/review.js','record_study/hide.py',
           'record_study/screen.css'),inputs=refs,guide=sha(GUIDE),outputs=files),make)


def validate(expected,response):
    need(isinstance(response,dict) and response.get('schema')==SCHEMA and
         type(response.get('answers')) is list and len(response['answers'])==12,'Wrong response')
    result=old.validate(expected,response)
    need([r['card'] for r in response['answers']]==[r['card'] for r in expected['items']],
         'Readings are out of order')
    return result


def compare(paths):
    need(len(paths) in (2,4),'Two matching replies per round are needed')
    build(False)
    blocks,_=jobs()
    observed={}
    for path in paths:
        need(path.stat().st_size<500000,'Oversized response')
        response=read(path)
        desk=response['role']
        need(desk in ('A1','B1','A2','B2') and desk not in observed,'Missing or duplicate role')
        role,slot=desk
        expected,index=questionnaire(blocks[int(slot)-1],role,int(slot)-1)
        result=validate(expected,response)
        observed[desk]={index[k]:a['verdict'] for k,a in result.items()}
        print(desk,response['process'],Counter(observed[desk].values()))
    for slot in '12':
        left,right=observed.get('A'+slot),observed.get('B'+slot)
        if left is not None or right is not None:
            need(left and right and left.keys()==right.keys(),'Responses not for same round')
            print('Round',slot,'agree',sum(left[k]==right[k] for k in left),'/12')
            print('Review A/B item positions',[(i+1,list(right).index(k)+1) for i,k in enumerate(left)
                  if left[k]!=right[k]])
    if len(paths)==4:
        for role in ROLES:
            left,right=(observed[role+s] for s in '12')
            print(role,'changed after second reading',sum(left[k]!=right[k] for k in left),'/12')


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('create','verify','compare'))
    cli.add_argument('replies',type=Path,nargs='*')
    a=cli.parse_args()
    if a.action=='compare':
        compare(a.replies)
    else:
        print(build(a.action=='create'))
