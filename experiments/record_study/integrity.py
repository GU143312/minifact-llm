"""Anonymous deliverable checks. Private scan is a separate, optional local operation."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'record_study'
OUT=ROOT/'reports'/'record_20261222'
MANIFEST=OUT/'manifest.json'
DENY=('docs.google.com','drive.google.com','colab.research.google.com','xwechat_files',
      'c:/users/','e:/minifact-llm-runtime','file://','ghp_','github_pat_')
FIELDS={'text','excerpts','excerpt','link','source_path','ref_url','evidence_url','raw_text',
        'title','token_trace','prompt_input_ids','generated_token_ids','generation','values_raw',
        'ip','email','user','phone','annotator','source_id','claim','question','passages',
        'passage','reason','quote','notes','subject','raw','rationale','article','explanation','snippet'}


def check(flag,msg):
    if not flag:
        raise ValueError(msg)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def docs():
    return sorted(p for p in OUT.rglob('*') if p.is_file() and p!=MANIFEST)


def files():
    return docs()+sorted(p for p in APP.rglob('*') if p.is_file() and '__pycache__' not in p.parts)+[
            ROOT/'tests'/'test_record_study.py']


def field_check(v,folder,depth=0):
    if isinstance(v,list):
        for a in v:
            field_check(a,folder,depth+1)
    elif isinstance(v,dict):
        for k,value in v.items():
            if k in FIELDS:
                # D and raw are names of aggregate comparisons, never literal passages.
                check(k=='raw' and folder=='selection.json' and isinstance(value,dict)
                      and set(value)=={'literal','semantic','aligned'},'Unexpected field '+k+' in '+folder)
            if k=='url':
                check(folder=='official_files.json' and value.startswith('https://www.ons.gov.uk/'),
                      'Unexpected external row locator')
            if k in ('id','pair'):
                check(type(value) is int and 0<=value<=720,'Nonanonymous ID')
            field_check(value,folder,depth+1)
    elif isinstance(v,str):
        check(len(v)<=300 and not re.search(r'[\u3400-\u9fff]{5}',v),'Long free text in '+folder)
        if '://' in v:
            check(folder=='official_files.json','URL in ledger '+folder)


def report_cells():
    """Main report tables are hand typeset. Check every displayed numeric result against the ledgers."""
    expected={}
    stats={}
    evidence={}
    titles={'recent':'2023–24','earlier':'2022'}
    for k,title in titles.items():
        def load(file):
            return json.loads((OUT/(file+'.json')).read_text('utf8'))
        news=load(k)
        labels=load('grounds')[k]
        check(len(labels)==len(news)==720,'Missing report rows')
        for i,(r,t) in enumerate(zip(news,labels,strict=True),1):
            check(t['id']==i==r['id'] and (t['truth'],t['part'])==(r['truth'],r['part'])
                  and all(t[x]==r['pred']['aligned'][x] for x in ('D','X')),'Bad crosswalk')
        for caption,v,p in [(' 词项 D','literal','D'),(' 相同材料 D','aligned','D'),(' 候选 X','aligned','X')]:
            def votes(part,y):
                return [r['pred'][v][p] for r in news if r['part']==part and r['truth']==y]
            s,f,e,u=votes('balanced','S'),votes('balanced','R'),votes('risk','R'),votes('unknown','U')
            check(len(s)==len(f)==len(e)==200 and len(u)==120,'Report strata')
            hits=s.count('S')+f.count('R')
            expected[title+caption]=[hits,f'{hits/400:.2%}',f.count('S'),200-f.count('R'),s.count('R'),
                                     e.count('S'),200-e.count('R'),u.count('U')]
        a=[t for t in labels if t['part']=='balanced']
        ids=lambda condition:{t['id'] for t in a if condition(t)}
        right=ids(lambda t:t['X']==t['truth'])
        old=ids(lambda t:t['D']==t['truth'])
        u=ids(lambda t:t['D']=='U')
        flip=ids(lambda t:t['D'] in ('S','R') and t['D']!=t['truth'])
        legit=ids(lambda t:t['verdict']==t['truth'])
        gap=ids(lambda t:t['verdict']=='U')
        pos=ids(lambda t:t['truth']=='S' and t['X']=='R')
        neg=ids(lambda t:t['truth']=='R')
        stats[k]=[len(u&right),len(u&ids(lambda t:t['X'] in ('S','R'))-right),len(flip&right),
                  len(old-right),len(right)-len(old),len(right&legit)-len(old&legit)]
        def fraction(y):
            return f'{len(y&right)}/{len(y)}'
        evidence[k]=[f'{len(right&legit)}/400',len(right&gap),len(right-legit-gap),len(pos&legit),
                     len(pos&gap),len(pos-legit-gap),fraction(neg&legit),fraction(neg-legit)]
    expected.update(zip(('D 判不足，X 答对','D 判不足，X 给了错误方向','D 给反方向，X 答对',
                         'D 原来答对，X 改错或停下','净增正确','其中还可从两段读出同向依据的净增'),
                        zip(*stats.values(),strict=True),strict=True))
    expected.update(zip(('题库答对，且有同向依据','题库答对，材料不足','题库答对，材料反向',
                         '真判假中，材料支持原句','真判假中，材料不足','真判假中，材料也反驳原句',
                         '反例中有反证且检出','反例中没有明确反证却检出'),
                        zip(*evidence.values(),strict=True),strict=True))
    return {k:list(map(str,v)) for k,v in expected.items()}


def check_tables(body,expected):
    found=set()
    for line in body.splitlines():
        if not line.startswith('|'):
            continue
        row=[s.strip().replace('**','') for s in line.strip('|').split('|')]
        if row[0] in ('---','时段与判断','同一题从 D 到 X','只看主组原两段'):
            continue
        check(row[0] not in found and expected.get(row[0])==row[1:],'Check summary row '+row[0])
        found.add(row[0])
    check(found==expected.keys(),'Missing summary row')
    return sum(map(len,expected.values()))


def audit():
    links=0
    for p in docs():
        check(p.suffix in {'.json','.md','.html','.csv'},'Unexpected file '+p.name)
        s=p.read_text('utf-8-sig')
        check(not any(z in s.lower().replace(chr(92),'/') for z in DENY),'Sensitive path in '+p.name)
        if p.suffix=='.json':
            field_check(json.loads(s),p.name)
        if p.suffix=='.md':
            for href in re.findall(r'\[[^\]\n]*\]\(([^)\n]+)\)',s):
                part=href.split('#')[0]
                if not part or part.startswith(('https://','http://')):
                    continue
                item=(p.parent/unquote(part)).resolve()
                check(item.is_relative_to(ROOT) and item.exists(),'Broken local link '+p.name+' '+part)
                links+=1
        if p.suffix=='.html':
            check(p.name=='comparison.html','Only aggregate HTML in project')
            block=re.search('<script type="application/json" id="records">(.*?)</script>',s,re.S)
            check(block is not None,'Dashboard contents')
            obj=json.loads(block[1])
            check(set(obj)=={'news','choice','numeric'},'Private dashboard found')
            field_check(obj,'comparison.html')
            for n,group in obj['news'].items():
                def data(k):
                    return json.loads((OUT/(k+'.json')).read_text('utf8'))
                check(n in ('recent','earlier') and group['rows']==data(n),'Dashboard news')
                check(group['review']==data('evidence')[n],'Dashboard evidence')
                check(group['gate']==data(n+'_statistics')['gate'],'Dashboard verdicts')
                check(group['bounds']==data('ranking')[n],'Dashboard ranking')
                check(set(group)=={'rows','gate','retrieval','review','bounds','atomic','controls','stopping','grounds','lift','pool','pooled'},
                      'Unexpected dashboard property')
                check(group['grounds']==data('grounds')[n],'Dashboard whole reading')
                check(group['lift']==data('lift')[n],'Dashboard evidence intervention')
                check(group['pool']==data('pool')[n] and group['pooled']==data('pool_stats')['groups'][n],
                      'Dashboard combined evidence')
                check(group['atomic']==data('atomic')[n],'Dashboard fact extraction')
                check(group['controls']==data('probe')['groups'][n]['statistics'],'Dashboard probes')
                check(group['stopping']==data('stopping')[n]['counts'],'Dashboard stopping')
                check(group['retrieval']==data(n+'_statistics')['retrieval']['all'],'Dashboard retrieval')
                check(obj['choice']==data('selection')['winner']['settings'],'Dashboard model')
            check(obj['numeric']==data('numbers'),'Dashboard numbers')
    cells=check_tables((OUT/'REPORT.md').read_text('utf8'),report_cells())
    print('Summary table cells verified',cells)
    return links


def check_private():
    from record_study.core import dependency
    from record_study.cohort import get
    from record_study.supplement import windows
    dependency()
    import ahocorasick
    words=ahocorasick.Automaton()
    for g in ('fit','cal','recent','earlier'):
        for q in get(g)[0]:
            words.add_word(q['text'],True)
    for g in ('recent','earlier'):
        for r in windows(g)[0].values():
            for group in r['materials'].values():
                for p in group:
                    t=p['text']
                    if len(t)>=40:
                        words.add_word(t,True)
    from record_study import pool
    from record_study.core import DATA, read
    from record_study.hide import hide
    # Include the new explanation field and local redactions. Generic brief endings can recur.
    for item in read(DATA):
        for field in (item['explanation'],item['evidence'].get('text') or ''):
            if len(field)>=25:
                words.add_word(field,True)
                words.add_word(hide(field),True)
    for page in pool.data()[0].values():
        for block in page['passages']:
            if len(block)>=40:
                words.add_word(block,True)
    words.make_automaton()
    for p in docs():
        check(not any(True for _ in words.iter(p.read_text('utf-8-sig'))),'Unexpected quotation '+p.name)
    print('Exact-string exposure check OK',len(words),'patterns')


def package(create=False):
    n=audit()
    records={str(p.relative_to(ROOT).as_posix()):dict(sha256=digest(p),bytes=p.stat().st_size)
             for p in files()}
    check(len(records)==len(files()) and (OUT/'REPORT.md').is_file(),'Incomplete release')
    obj=dict(scope='MiniFact record study',links=n,files=records)
    payload=(json.dumps(obj,ensure_ascii=False,indent=2)+'\n').encode('utf8')
    if create and not MANIFEST.exists():
        with MANIFEST.open('xb') as f:
            f.write(payload)
    check(MANIFEST.read_bytes()==payload,'Manifest drift')
    print('Verified',len(records),'files and',n,'local links',digest(MANIFEST))


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('operation',choices=('create','verify','private','scan'))
    mode=p.parse_args().operation
    if mode=='private':
        check_private()
    elif mode=='scan':
        print(audit())
    else:
        package(mode=='create')
