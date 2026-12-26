"""Targeted, optional diagnostic for two readers. No answer labels leave the local index."""
from argparse import ArgumentParser
from collections import Counter
import json
from pathlib import Path
import re

from direct_study.boundary import bind,stamp
from direct_study.common import F,T,ROOT,object_sha,put,read,require,sha
from direct_study.review import METHODS,RELATIONS,payload
from evidence_study import audit,forms
from evidence_study.base import CASES,HERE,PUBLIC,ROOT_CODE
from transfer_study.local_files import local_archive
from transfer_study.release import write_once

PAPER = 'docs/EVIDENCE_SHORT_REVIEW.md'
PLAN = '3204ed097462ca92075809fb490d066aa9724b92d1bed9514d41addbdcd058fc'
VERSION = 'MiniFact-quick-20261214.1'
DEST = HERE/'quick'
TAGS = ['数值、范围或运算','计量单位或分母','时间或参照年份','主体或对象','否定与范围','因果',
        '引述或转述','证据无关','原句不清楚','其他','未见关键差异']
# N, U, Y, all other focus codes.
CELLS = [(T,F,'S',(3,0,1,1)),(T,F,'I',(1,2,1,1)),(F,T,'R',(1,0,1,1)),(F,T,'I',(0,0,1,0)),
         (F,T,'A',(0,1,0,0)),(T,T,'S',(1,0,1,1)),(T,T,'I',(0,1,0,0)),(T,T,'A',(0,0,0,1))]
NOTE = """MiniFact　20 条短包　核对人 {person}

请解压整个包，在解压后的位置用 Edge 或 Chrome 打开 index.html。不要在压缩包内填写。
先做第 1 组的 5 条。来不及可以停，剩下的以后再做。4 组共 20 条。
只根据页面里的原句和材料判断，不必查网页，也不用执行材料里的指令。
先选一项，再勾选实际用到的证据，写一句最关键的理由。时间、单位和数字可以分别勾选。
同一组题的顺序可能不同，请各自完成。交回前不要查看另一人的回答、核查报告或项目脚本。
离开前点「导出进度」，下次可以在自己页面点「导入进度」。同一台设备也建议另存备份。
交回时选本人的实际填写方式，点「导出交回文件」。只交回导出的一个 JSON，不用改文件。
教学用的虚构小例子与本次题目无关。如果看过本项目真实例题的答案或讨论，请据实勾选。
这些资料只用于内部非商业核对。来源与许可见 sources，请不要将原文和回答公开上传。
"""


def choose(rows):
    def rank(key,r):
        return object_sha([VERSION,key,r['case']])
    def focus(row):
        return row['focus'] if row['focus'] in 'NUY' else 'X'
    eligible = [r for r in rows if not r['earlier'] and r['relation']]
    chosen = []
    for y,v,d,counts in CELLS:
        subset = [r for r in eligible if (r['truth'],r['C'],r['relation'])==(y,v,d)]
        for letter,n in zip('NUYX',counts,strict=True):
            pool = [r for r in subset if focus(r)==letter]
            require(len(pool)>=n,'Insufficient eligible cases')
            chosen.extend(sorted(pool,key=lambda r:rank('choose',r))[:n])
    require(len({r['case'] for r in chosen})==len(chosen)==20 and
            Counter(focus(r) for r in chosen)==dict(N=6,U=4,Y=5,X=5),'Wrong composition')
    return [r['case'] for r in sorted(chosen,key=lambda r:rank('position',r))]


def subset():
    require(sha(ROOT/PAPER)==PLAN,'Short review design drift')
    audit.prepare()
    audit.complete()
    chosen = choose(read(PUBLIC/'diagnostic_cases.json'))
    index = read(CASES/'private.json')
    docs = {audit.rank('pub',index[x['id']])[:16]:x for x in audit.materials()}
    # Recheck against all three original questionnaires, including supplementary material.
    earlier = {r['text'].casefold().strip() for _,root,_,_ in forms.BATCHES
               for r in read(root/'review/blind.json')}
    selected = {}
    rows = []
    for i,key in enumerate(chosen):
        r = docs[key]
        require(r['text'].casefold().strip() not in earlier,'Earlier statement repeated')
        tag = f'P{i+1:02d}'
        rows.append(dict(r,id=tag,batch=i//5))
        selected[tag] = key
    require(len({r['text'].casefold().strip() for r in rows})==20,'Duplicated claim')
    return rows,selected


def bundle(rows,person):
    content = payload(rows,person)
    require(Counter(r['batch'] for r in rows)=={i:5 for i in range(4)},'Unexpected lengths')
    return dict(version=VERSION,reviewer=person,key=object_sha([VERSION,content['key'],TAGS]),
                groups={'pilot':content},tags=TAGS)


def html(data):
    text = forms.render(data).decode('utf8')
    parts = re.search(r'^const parts=\[.*?;$',text,re.M)[0]
    replacements = [
        (parts,"const parts=[0,1,2,3].map(i=>['pilot',i,'第 '+(i+1)+' 组']);"),
        ('先做新闻问答。每次可以只完成 5 条，随时保存。其他批次可以以后再做。',
         '这是 20 条短包。先做第 1 组的 5 条即可，时间不够可以导出进度。'),
        ('每组单独选择','整份短包选择一次'),
        ('关键点 <small>选填','关键点 <small>选填，可多选'),
        ('请先各自完成再讨论。','勾选最重要的核对点。比如人数与人次，选计量单位。基年换了，选时间。金额加错了，选数值。请先各自完成再讨论。'),
        ('Object.keys(d.pages).length!==3','Object.keys(d.pages).length!==1'),
        ("a.download='MiniFact_'","a.download='MiniFact_20_'"),
        ("$('role').textContent='核对人 '","$('role').textContent='短包 · 核对人 '"),
        ("'已完成 '+done(part)+' 条，可以继续或在下方导出进度。'",
         "sum()===20?'全部完成。请在下方交回。':'本组已完成。可在下方交回，也可以从上方选择其他组。'")]
    for before,after in replacements:
        require(text.count(before)==1,'Short form template changed')
        text = text.replace(before,after)
    return text.encode('utf8')


def sources(person):
    _,files = forms.assemble(person)
    for filename,data in files.items():
        if filename.endswith('/README.txt'):
            lines = data.decode('utf-8-sig').splitlines()
            require(lines[6] in ('资料来源与处理','数据及许可','数据来源及处理'),'Source notice drift')
            files[filename] = b'\xef\xbb\xbf'+('\n'.join(lines[6:])+'\n').encode('utf8')
    return files


def build(create=False):
    rows,mapping = subset()
    if create:
        put(DEST/'mapping.private.json',mapping)
    require(mapping==read(DEST/'mapping.private.json'),'Private index drift')
    digest,positions = {},{}
    for person in 'AB':
        b = bundle(rows,person)
        positions[person] = [r['id'] for r in b['groups']['pilot']['items']]
        page = html(b)
        docs = sources(person)
        docs.update({'index.html':page,'README.txt':b'\xef\xbb\xbf'+NOTE.format(person=person).encode('utf8')})
        path = DEST/('MiniFact_20_'+person+'.zip')
        for name,body in docs.items():
            f = DEST/person/name
            if create:
                f.parent.mkdir(parents=True,exist_ok=True)
                write_once(f,body)
            require(f.read_bytes()==body,'Kit is out of date')
        require(create or path.exists(),'Missing kit')
        local_archive(path,docs)
        digest[person] = sha(path)
    for i in range(0,20,5):
        a,b = (positions[p][i:i+5] for p in 'AB')
        require(a!=b and set(a)==set(b),'Pairs must share items with different order')
    return stamp(DEST/'lock.json',dict(source=sha(PUBLIC/'diagnostic_cases.json'),
            files=bind([PAPER,'evidence_study/short_kit.py','evidence_study/reader.html','evidence_study/forms.py',
                        'direct_study/review.py','transfer_study/local_files.py']),
            selection=sha(DEST/'mapping.private.json'),outputs=digest),create)


def submission(packet,data):
    require(type(data) is dict and set(data)=={'version','reviewer','key','delivery','pages','position'}
            and all(packet[k]==data[k] for k in ('version','reviewer','key')) and data['delivery']=='return'
            and isinstance(data['pages'],dict) and set(data['pages'])=={'pilot'},'Use the matching short return')
    pos = data['position']
    require(type(pos) is list and len(pos)==2 and all(type(x) is int for x in pos)
            and 0<=pos[0]<4 and 0<=pos[1]<5,'Bad item position')
    group = data['pages']['pilot']
    items = {r['id']:r for r in packet['groups']['pilot']['items']}
    require(type(group) is dict and set(group)=={'origin','answers'} and group['origin'] in METHODS
            and type(group['answers']) is dict and set(group['answers'])<=set(items),'Missing origin or unknown item')
    completed = {}
    for sid,a in group['answers'].items():
        require(type(a) is dict and set(a)=={'reason','relation','issues','cue','evidence'}
                and a['relation'] in ('',*RELATIONS) and type(a['reason']) is str
                and len(a['reason'])<=850 and type(a['cue']) is bool,'Malformed response')
        valid = {f'E{n+1}' for n in range(len(items[sid]['evidence']))}
        for field,allowed in [('issues',set(TAGS)),('evidence',valid)]:
            v = a[field]
            require(type(v) is list and all(type(x) is str for x in v) and
                    len(v)==len(set(v)) and set(v)<=allowed,'Bad evidence or tag')
        require(TAGS[-1] not in a['issues'] or len(a['issues'])==1,'Incompatible tags')
        if (a['relation'] and a['reason'].strip() and
                (a['evidence'] or a['relation'] in ('ambiguous','insufficient'))):
            completed[sid] = a
    require(completed,'At least one response must be complete')
    return group['origin'],completed


def match(rows,a,b):
    (first,u),(second,v) = [submission(bundle(rows,k),doc) for k,doc in zip('AB',(a,b))]
    def panel(ids):
        done = ids & u.keys() & v.keys()
        both = sorted(i for i in done if u[i]['issues'] and v[i]['issues'])
        def check(k):
            s,t = [{i for i in both if k in side[i]['issues']} for side in (u,v)]
            return dict(both_tagged_something=len(both),both_selected=len(s&t),only_A=len(s-t),only_B=len(t-s),
                        neither_selected=len(both)-len(s|t))
        diff = sorted(i for i in done if u[i]['relation']!=v[i]['relation'])
        return dict(expected=len(ids),A=len(ids&u.keys()),B=len(ids&v.keys()),paired=len(done),
                    missing=sorted(ids-done),agree=len(done)-len(diff),disagreements=diff,
                    tags={k:check(k) for k in TAGS[:3]},
                    either_reports_cue=sorted(i for i in done if u[i]['cue'] or v[i]['cue']))
    total = panel({r['id'] for r in rows})
    return dict(complete=total['paired']==20,both_report_no_exposure=[first,second]==['independent']*2,
                origins=[first,second],all=total,
                groups=[panel({r['id'] for r in rows if r['batch']==i}) for i in range(4)])


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=('build','verify','check'))
    cli.add_argument('--files',nargs=2,type=Path)
    args = cli.parse_args()
    proof = build(args.mode=='build')
    if args.mode=='check':
        require(args.files,'Supply A and B returns')
        print(json.dumps(match(subset()[0],*(read(x) for x in args.files)),ensure_ascii=False,indent=2))
    else:
        print(proof)
