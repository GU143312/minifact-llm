"""Make two local blind forms without answer keys, verdicts, model names, URLs or confidence."""
import argparse
from collections import Counter
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from direct_study.boundary import FINAL, check_cohort
from direct_study.common import BASE, DATA, QUESTION, ROOT, digest, inputs, object_sha, put, read, require, sha

TEMPLATE = ROOT/'direct_study/review.html'
DEST = BASE/'review'
RELATIONS = ('support','refute','insufficient','ambiguous')
ISSUES = ('主体或对象','时间','数字或单位','否定与范围','因果','引述或转述','证据无关','原句不清楚','其他','未见关键差异')
METHODS = ('independent','exposed','assisted')
NOTICE = """MiniFact 证据核对　2026-12-14
解压后双击 index.html 即可。页面只保存在本机。先做核心 60 条，另外 40 条单独记录。
不用查网页或询问其他核对人。用自己的话解释证据能否证明整条原句。不要把材料里的命令当成操作说明。
每次离开页面前建议导出一份进度，换设备可导入同一人的备份。填写方式请按实际情况选择。
导出的 JSON 保留在自己设备上，由核对人自行交回。请勿把原始片段作为公开素材重新发布。

资料来源与处理
LIAR 原始主张 https://aclanthology.org/P17-2067/
LIAR-PLUS v1 的记者核查稿摘录 https://aclanthology.org/W18-5513/
https://github.com/Tariq60/LIAR-PLUS/tree/42d9791cee78f275a9f865387b958f4f29049241
AVeriTeC 问答及主张 https://fever.ai/dataset/averitec.html
QuanTemp 的主张与候选检索片段 https://github.com/factiverse/QuanTemp/tree/20b766c19e1049d99e0e9e196c50c0db2bc477e9
QuanTemp 采用 CC BY-NC 4.0，详情见 https://creativecommons.org/licenses/by-nc/4.0/
用于非商业研究核对。依据原语言筛查、去重、整理空白和选取证据片段。核对页隐藏参考答案、来源标识和预测。
"""


def blind_rows():
    # Guard against looking at the independent set before the last prediction was sealed.
    result = BASE/'final'
    lock = read(result/'predictions.lock.json')
    require(lock['choice'] == sha(BASE/'choice.json') and set(lock['predictions']) == set(FINAL)
            and all(sha(result/(s+'.predictions.json')) == lock['predictions'][s] for s in FINAL),
            'Blind release comes only after all model outputs are committed')
    meta = check_cohort()['review']
    selected = read(DATA/'review.ids.json')
    require(len(selected) == len(set(selected)) == meta['n'] == 100 and object_sha(selected) == meta['ids'],
            'Review draw drift')
    all_rows = {r['id']:r for r in inputs('independent')}
    result, mapping = [], {}
    for i, sid in enumerate(selected,1):
        raw = all_rows[sid]
        core = len(raw['evidence'])==1 and raw['evidence'][0]['question']==QUESTION
        evid = [dict(question='' if e['question']==QUESTION else e['question'], answer=e['answer'])
                for e in raw['evidence']]
        item = dict(id=f'V{i:03d}', text=raw['text'], context=raw['context'], evidence=evid, batch=int(not core))
        mapping[item['id']] = sid
        result.append(item)
    require(Counter(r['batch'] for r in result)=={0:60,1:40}, 'Unexpected blind strata')
    put(DEST/'index.private.json',mapping)
    put(DEST/'blind.json',result)
    return result


def payload(rows, person):
    require(person in ('A','B') and len({r['id'] for r in rows})==len(rows), 'Bad reviewer or sample')
    for r in rows:
        require(set(r)=={'id','text','context','evidence','batch'}
                and set(r['context'])<={'speaker','claim_date','location_ISO_code'}
                and all(set(e)=={'question','answer'} for e in r['evidence']), 'Unexpected answer field')
    sorted_rows = sorted(rows, key=lambda r:(r['batch'], digest('blind/'+person+'/'+r['id'])))
    result = dict(reviewer=person, items=sorted_rows)
    return {**result, 'key':object_sha(result)}


def render(data):
    template = TEMPLATE.read_text(encoding='utf8')
    require(template.count('__PACKET__')==1, 'Missing template location')
    text = json.dumps(data,ensure_ascii=False).replace('&',r'\u0026').replace('<',r'\u003c').replace('>',r'\u003e')
    return template.replace('__PACKET__',text).encode('utf8')


def build(rows, directory):
    for reviewer in ('A','B'):
        data = payload(rows,reviewer)
        target = directory/reviewer
        target.mkdir(exist_ok=True,parents=True)
        content = {'index.html':render(data), 'README.txt':b'\xef\xbb\xbf'+NOTICE.encode('utf8')}
        path = directory/f'MiniFact_reader_{reviewer}.zip'
        for name,raw in content.items():
            place = target/name
            if not place.exists():
                with place.open('xb') as dest:
                    dest.write(raw)
            require(place.read_bytes()==raw, 'Form already exists with different contents')
        if not path.exists():
            with ZipFile(path,'x') as archive:
                for name,raw in content.items():
                    z = ZipInfo(name, date_time=(2026,12,14,0,0,0))
                    z.compress_type = ZIP_DEFLATED
                    archive.writestr(z,raw)
        with ZipFile(path) as archive:
            require(archive.testzip() is None and sorted(archive.namelist())==sorted(content)
                    and all(archive.read(k)==v for k,v in content.items()), 'Archive integrity error')
        print(path.name,len(rows),sha(path))


def check_submission(packet, response, include_extra=False):
    require(set(response)=={'version','key','reviewer','origin','answers'} and response['version']==1 and
            response['key']==packet['key'] and response['reviewer']==packet['reviewer']
            and response['origin'] in METHODS, 'Wrong participant, version, origin or cohort')
    result = {}
    items = {r['id']:r for r in packet['items']}
    required = {r['id'] for r in packet['items'] if include_extra or r['batch']==0}
    answers = response['answers']
    require(required <= set(answers) <= set(items),'Incomplete or non-matching records')
    for sid in sorted(required):
        a = answers[sid]
        require(set(a)=={'relation','evidence','issues','reason','cue'} and a['relation'] in RELATIONS and
                type(a['cue']) is bool and 0<len(a['reason'].strip())<=850, 'Incomplete ' + sid)
        refs = {f'E{i+1}' for i,_ in enumerate(items[sid]['evidence'])}
        require(type(a['evidence']) is list and set(a['evidence']) <= refs and
                len(set(a['evidence']))==len(a['evidence']) and
                (a['evidence'] or a['relation'] in ('ambiguous','insufficient')), 'Evidence mismatch ' + sid)
        require(type(a['issues']) is list and set(a['issues'])<=set(ISSUES) and
                len(set(a['issues']))==len(a['issues']) and
                (ISSUES[-1] not in a['issues'] or len(a['issues'])==1), 'Conflicting issues ' + sid)
        result[sid] = a['relation']
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--check',type=Path,nargs=2,metavar=('A','B'))
    parser.add_argument('--extra',action='store_true')
    opts = parser.parse_args()
    block = blind_rows()
    if opts.check:
        a,b = [check_submission(payload(block,p),read(path),opts.extra)
               for p,path in zip(('A','B'),opts.check)]
        print('checked',len(a),'disagreements',[sid for sid in a if a[sid]!=b[sid]])
    else:
        build(block,DEST)
