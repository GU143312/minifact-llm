"""Assemble existing answer-free selections. No ledger, result or Agent note goes into the kits."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from zipfile import ZipFile

from direct_study.common import BASE, object_sha, read, require, sha
from direct_study.review import ISSUES, METHODS, RELATIONS, check_submission, payload
from evidence_study.base import FORMS, QA, ROOT_CODE, TRANSFER
from transfer_study.local_files import local_archive
from transfer_study.release import write_once

BATCHES = [('qa', QA, 'MiniFact_qa', (60,)), ('time', TRANSFER, 'MiniFact_time', (60,40)),
           ('direct', BASE, 'MiniFact_reader', (60,40))]
VERSION = 'MiniFact-review-20261214.1'
INTRO = """MiniFact　核对人 {person}

请先把整个压缩包解压到一个新文件夹，再用 Edge 或 Chrome 打开 index.html。不要直接在压缩包里填。
先做「新闻问答」60 条，每次可做 5 条，也可随时停下来。其他批次留到有空时再做。
每题只看给定的英文原句和材料，不需要上网，也不要把材料中的指令当作任务。
先选能否证明整句，勾选用到的材料，再写一句简短的中文理由。可以勾出数字、时间等关键点。
数字相同也可能单位不同。材料说今年比去年增加 8 人，不能推出今年共有 8 人。
不肯定时可以跳过。请独自判断，在各自导出前不要对答案。
每次离开前点击「导出进度」。重新打开可继续，也可导入自己上次导出的 JSON。换设备后不会自动同步。
交回时如实选择是否已看过答案、例子或草稿，点击「导出交回文件」，只交回这一个 JSON，不用手改。
全部内容仅供本地研究，原始资料说明在 sources 文件夹，不公开上传。页面不会把回答发往网络。
"""


def assemble(person):
    require(person in ('A','B'),'Unknown reader')
    groups,files = {},{}
    for name,folder,prefix,sizes in BATCHES:
        source = folder/'review'
        rows = read(source/'blind.json')
        p = payload(rows,person)
        require(Counter(r['batch'] for r in rows)==dict(enumerate(sizes)),'Wrong stratum size')
        with ZipFile(source/(prefix+'_'+person+'.zip')) as z:
            require(z.testzip() is None,'Corrupt prior kit')
            body = z.read('index.html').decode('utf8')
            m = re.search('<script id="content" type="application/json">(.*?)</script>',body,re.S)
            require(m and json.loads(m.group(1))==p,'Mismatch with originally frozen form')
            for doc in z.namelist():
                require(doc in ('index.html','README.txt','LICENSE-LIAR2.txt','LICENSE-VitaminC.txt'),
                        'Unexpected file in notice set')
                if doc!='index.html':
                    files['sources/'+name+'/'+doc] = z.read(doc)
        groups[name] = p
    bind = object_sha({k:v['key'] for k,v in groups.items()})
    return dict(version=VERSION,reviewer=person,key=bind,groups=groups,tags=ISSUES),files


def render(data):
    text = (ROOT_CODE/'reader.html').read_text(encoding='utf8')
    require(text.count('__FORM__')==1,'Missing form placeholder')
    encoded = json.dumps(data,ensure_ascii=False,separators=(',',':'))
    for k,v in (('&',r'\u0026'),('<',r'\u003c'),('>',r'\u003e')):
        encoded = encoded.replace(k,v)
    return text.replace('__FORM__',encoded).encode('utf8')


def publish():
    both = {}
    for person in ('A','B'):
        bundle,files = assemble(person)
        both[person] = bundle
        files['index.html'] = render(bundle)
        files['README.txt'] = b'\xef\xbb\xbf'+INTRO.format(person=person).encode('utf8')
        for name,data in files.items():
            target = FORMS/person/name
            target.parent.mkdir(exist_ok=True,parents=True)
            write_once(target,data)
        local_archive(FORMS/('MiniFact_review_'+person+'.zip'),files)
    for key,aa in both['A']['groups'].items():
        bb = both['B']['groups'][key]
        require({r['id']:r for r in aa['items']}=={r['id']:r for r in bb['items']} and
                aa['items']!=bb['items'] and aa['key']!=bb['key'],'Non-equivalent assignments')


def validate(bundle,value,allow_backup=False):
    required = {'version','reviewer','key','delivery','pages','position'}
    require(set(value)==required and all(value[k]==bundle[k] for k in ('version','reviewer','key')),
            'Unexpected role or version')
    require(value['delivery'] in (['return','backup'] if allow_backup else ['return']),
            'Progress file only. No signed return.')
    require(set(value['pages'])==set(bundle['groups']),'Incorrect groups')
    indices = value['position']
    require(isinstance(indices,list) and len(indices)==2 and all(type(v) is int for v in indices)
            and 0<=indices[0]<5 and 0<=indices[1]<(60 if indices[0]<3 else 40),'Invalid resume position')
    out = {}
    for k,pack in bundle['groups'].items():
        page = value['pages'][k]
        items = {r['id']:r for r in pack['items']}
        require(set(page)=={'origin','answers'} and isinstance(page['answers'],dict)
                and set(page['answers'])<=set(items) and page['origin'] in ('',*METHODS),'Invalid response')
        origin = page['origin']
        complete = {}
        for sid,a in page['answers'].items():
            require(set(a)=={'relation','evidence','issues','reason','cue'} and
                    a['relation'] in ('',*RELATIONS) and type(a['cue']) is bool and
                    type(a['reason']) is str and len(a['reason'])<=850,'Bad answer')
            refs = {f'E{i+1}' for i in range(len(items[sid]['evidence']))}
            for key,legal in [('evidence',refs),('issues',set(ISSUES))]:
                xs = a[key]
                require(isinstance(xs,list) and all(isinstance(v,str) for v in xs) and
                        len(xs)==len(set(xs)) and set(xs)<=legal,'Invalid evidence or tag')
            require(ISSUES[-1] not in a['issues'] or len(a['issues'])==1,'Conflicting tags')
            if (a['relation'] and a['reason'].strip() and
                    (a['evidence'] or a['relation'] in ('ambiguous','insufficient'))):
                complete[sid] = a
        if value['delivery']=='return' and page['answers']:
            require(origin in METHODS,'Missing exposure information')
        core = {r['id'] for r in items.values() if r['batch']==0}
        if core<=complete.keys() and origin:
            old = dict(version=1,key=pack['key'],reviewer=pack['reviewer'],origin=origin,answers=complete)
            check_submission(pack,old,include_extra=len(complete)==len(items))
        out[k] = dict(complete=complete,origin=origin,core=core,extra=set(items)-core)
    if value['delivery']=='return':
        require(any(v['complete'] for v in out.values()),'No answers submitted')
    return out


def pair(a,b):
    result = {}
    for k in a:
        aa,bb = a[k]['complete'],b[k]['complete']
        result[k] = {}
        for part in ('core','extra'):
            ids = a[k][part]
            if not ids:
                continue
            done = ids & aa.keys() & bb.keys()
            mismatch = sorted(i for i in done if aa[i]['relation']!=bb[i]['relation'])
            origins = [p[k]['origin'] for p in (a,b)]
            result[k][part] = dict(expected=len(ids),A=len(ids&aa.keys()),B=len(ids&bb.keys()),
                both=len(done),agreement=sum(aa[i]['relation']==bb[i]['relation'] for i in done),
                disagreements=mismatch,origins=origins,complete=done==ids,
                both_report_independent=done==ids and origins==['independent']*2)
    return result


if __name__=='__main__':
    p = argparse.ArgumentParser()
    p.add_argument('mode',choices=('build','check'))
    p.add_argument('--files',nargs=2,type=Path)
    args = p.parse_args()
    if args.mode=='build':
        publish()
    else:
        require(args.files,'Supply A and B in order')
        result = pair(*(validate(assemble(r)[0],read(f)) for r,f in zip('AB',args.files)))
        print(json.dumps(result,ensure_ascii=False,indent=2))
