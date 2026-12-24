"""Optional, local, post-hoc cross-check. Never write human answers or publicize source text."""
from argparse import ArgumentParser
import json
from pathlib import Path

from direct_study.boundary import stamp, bind
from evidence_study import short_kit
from .outcomes import clean_id
from .shared import T, F, U, ROOT, OUT, RUN, read, inputs, key, check, require, sha, object_sha

AREA = RUN/'review/blind'
VERSION = 'MiniFact-basis-20261217.1'
SOURCES = ['docs/ALIGNMENT_PAIR_REVIEW.md', 'alignment_study/pair_review.py',
           'evidence_study/reader.html','evidence_study/forms.py','evidence_study/short_kit.py',
           'direct_study/review.py']
REL = {T:'support', F:'refute', U:'insufficient', 'AMBIGUOUS':'ambiguous'}
CELLS = [(T,F,T,6,'clear'),(F,T,F,3,'clear'),(T,F,U,4,'unresolved'),(F,T,U,3,'unresolved'),
         (T,T,T,1,'control'),(F,F,F,1,'control'),(T,T,U,1,'control'),(F,F,U,1,'control')]


def choose():
    original = [v for v in read(OUT/'decisions/claims_test.json') if not v['extra']]
    reviews = {v['id']:v['relation'] for v in read(OUT/'decisions/basis.json')}
    early = {v['id']:v['review']['relation'] for v in original if v.get('review')}
    require(len(original)==304 and len(early)==60 and len(reviews)==244 and not early.keys() & reviews.keys(),
            'Wrong audit cohort')
    reviews.update(early)
    chosen = {}
    for y,v,d,count,part in CELLS:
        pool = [r['id'] for r in original if (r['truth'],r['main']['score'],reviews[r['id']])==(y,v,d)]
        require(len(pool)>=count and (part!='clear' or count==len(pool)), 'Ineligible selection')
        for code in sorted(pool,key=lambda idx:object_sha([VERSION, 'draw', idx]))[:count]:
            chosen[code] = dict(case=code,part=part,reading=REL[d])
    ordered = sorted(chosen,key=lambda idx:object_sha([VERSION,'mix',idx]))
    require(len(ordered)==20, 'Wrong number of items')
    return {f'Q{i+1:02d}':dict(chosen[code],batch=i//5) for i,code in enumerate(ordered)}


def materials(index):
    docs = {r['id']:r for r in inputs('claims_test')}
    matched = {clean_id(r['id']):docs[r['doc']] for r in key('claims_test')['rows'] if not r['extra']}
    rows = []
    for label,record in index.items():
        d = matched[record['case']]
        require(not d['context'] and 1<=len(d['evidence'])<=5 and
                all(e['question']=='What information is available about the statement?' and e['answer'].strip()
                    for e in d['evidence']), 'Unexpected extra context or missing material')
        rows.append(dict(id=label, batch=record['batch'], text=d['text'], context={},
                         evidence=[dict(question='',answer=e['answer']) for e in d['evidence']]))
    require(len(set(x['text'] for x in rows))==len(rows)==20,'Duplicate prompt')
    return rows


def packet(rows,side):
    form = short_kit.bundle(rows,side)
    group = form['groups']['pilot']
    if side=='B':
        # Avoid identical presentation slots without selecting on the sentence or the answer.
        base = short_kit.bundle(rows,'A')['groups']['pilot']['items']
        group['items'] = []
        from itertools import permutations
        for batch in range(4):
            a = [r for r in base if r['batch']==batch]
            options = (b for b in permutations(a) if all(x['id']!=y['id'] for x,y in zip(a,b)))
            chosen = min(options,key=lambda b: object_sha([VERSION, 'B', [r['id'] for r in b]]))
            group['items'].extend(chosen)
        group['key'] = object_sha(dict(reviewer=side,items=group['items']))
    form.update(version=VERSION, key=object_sha([VERSION,side,group['key'],form['tags']]))
    return form


def render(form):
    page = short_kit.html(form).decode('utf8')
    changes = [
        ('<title>MiniFact · 读原句，核对证据</title>', '<title>MiniFact · 引文复核 '+form['reviewer']+'</title>'),
        ('这是 20 条短包。先做第 1 组的 5 条即可，时间不够可以导出进度。',
         '独立核对 20 条原句和引文。可以先做第 1 组的 5 条，离开前导出进度。'),
        ('原句有几件事时，','只按给定材料判断，不必另查。原句有几件事时，'),
        ('勾选实际用到的材料，写一句最关键的理由。',
         '若原句说事情发生过，只转述传闻或复述原句仍然不够。两份可靠材料直接冲突且无法消解，选有歧义。勾选实际用到的材料，写一句最关键的理由。'),
        ('只支持一部分或材料矛盾','关键条件没有根据或只在转述'),
        ('原句本身有不同理解','多种合理理解或根据彼此冲突'),
        ("a.download='MiniFact_20_'","a.download='MiniFact_basis20_'"),
        ('短包 · 核对人 ','引文复核 · 核对人 '),
        ('仅供本地研究 · 原文来源、处理及许可见压缩包的 sources 目录。不要公开转发原始材料。',
         '仅供本地研究 · 使用 Karisani 与 Ji 整理的 Snopes 英文主张和原配引文。仅核对页面所示内容，不要公开转发。')]
    for old,new in changes:
        require(page.count(old)==1,'Unexpected form template')
        page = page.replace(old,new)
    return page.encode('utf8')


def verify(create=False):
    require(not AREA.resolve().is_relative_to(ROOT.resolve()), 'Forms must stay local')
    index = choose()
    rows = materials(index)
    digests, batches = {}, {}
    for side in 'AB':
        form = packet(rows,side)
        ordered = form['groups']['pilot']['items']
        batches[side] = [[r['id'] for r in ordered if r['batch']==i] for i in range(4)]
        payload = render(form)
        require(not any(r['case'].encode('ascii') in payload for r in index.values()), 'Leaked case ID')
        path = AREA/side/'index.html'
        if create and not path.exists():
            path.parent.mkdir(parents=True,exist_ok=True)
            with path.open('xb') as f:
                f.write(payload)
        require(path.read_bytes()==payload, 'Review page mismatch')
        digests[side] = sha(path)
    require(all(all(i!=j for i,j in zip(a,b)) and set(a)==set(b) and len(a)==5
                for a,b in zip(batches['A'],batches['B'],strict=True)),
            'Wrong shared batch or repeated ordering')
    path = AREA/'mapping.private.json'
    if create and not path.exists():
        check(path,index,True)
    return stamp(AREA/'lock.json',dict(code=bind(SOURCES),forms=digests,
                 version=VERSION,index=check(path,index)),create)


def match(rows,index,a,b):
    (first,u),(second,v) = [short_kit.submission(packet(rows,k),doc) for k,doc in zip('AB',(a,b))]
    require({r['id'] for r in rows}==set(index), 'Case mismatch')
    def panel(ids):
        ids = set(ids)
        paired = ids & u.keys() & v.keys()
        def agree(i):
            return u[i]['relation']==v[i]['relation']
        diff = sorted(i for i in paired if not agree(i))
        conflicts = sorted(i for i in paired if agree(i) and u[i]['relation']!=index[i]['reading'])
        return dict(n=len(ids), A=len(ids & u.keys()), B=len(ids & v.keys()),
                    paired=len(paired), missing=sorted(ids-paired), agree=len(paired)-len(diff),
                    disagreements=diff, consensus_differs_from_agent=conflicts,
                    agent_matches_both=len(paired)-len(diff)-len(conflicts),
                    either_reports_cue=sorted(i for i in paired if u[i]['cue'] or v[i]['cue']),
                    same_reason=sorted(i for i in paired if u[i]['reason'].strip()==v[i]['reason'].strip()))
    total = panel(index)
    return dict(complete=total['paired']==20, origins=[first,second],
                both_report_no_exposure=[first,second]==['independent']*2, all=total,
                batches=[panel(i for i,r in index.items() if r['batch']==j) for j in range(4)],
                parts={s:panel(i for i,r in index.items() if r['part']==s)
                       for s in ('clear','unresolved','control')})


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('mode',choices=('build','verify','check'))
    cli.add_argument('--files',type=Path,nargs=2)
    args = cli.parse_args()
    proof = verify(args.mode=='build')
    if args.mode=='check':
        require(args.files,'Provide A and B in order')
        selected = choose()
        print(json.dumps(match(materials(selected),selected,*(read(f) for f in args.files)),
                         ensure_ascii=False,indent=2))
    else:
        print(proof)
