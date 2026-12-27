"""Check local links, released numbers, absence of raw samples and the release manifest.

The public path uses the standard library. No prior experiment code executes on import.
"""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote
import base64
import hashlib
import json
import math
import re

ROOT=Path(__file__).resolve().parents[1]
APP=ROOT/'repair_study'
OUT=ROOT/'reports'/'repair_20261223'
PREVIOUS=ROOT/'reports'/'record_20261222'/'manifest.json'
MANIFEST=OUT/'manifest.json'
CATEGORIES={'公卫','政治','文化','社会','科学'}
DENY=('docs.google.com','drive.google.com','colab.research.google.com','xwechat_files',
      'c:/users/','e:/minifact-llm-runtime','file://','ghp_','github_pat_')
SENSITIVE=set('excerpt excerpts text body claim card explanation headline article remarks reason rationale '
   'reviewer annotator doc qid question token_trace generated_token_ids snippet source_path raw_text passage '
   'passages ref_url url quote mail email ip phone hidden_f32 prompt_input_ids start_idx end_idx'.split())
KEYS={'larger','retrieved','tokens','detail','balanced','combined'}
BATCHES=('late','early')


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def unique(pairs):
    out=dict(pairs)
    check(len(out)==len(pairs),'Repeated JSON key')
    return out


def loads(raw):
    return json.loads(raw,object_pairs_hook=unique)


def data(name):
    return loads((OUT/(name+'.json')).read_text('utf-8-sig'))


def docs():
    found=sorted(p for p in OUT.rglob('*') if p.is_file() and p!=MANIFEST)
    check(all(p.parent==OUT and p.resolve().parent==OUT and not p.is_symlink() for p in found),
          'Unexpected child in report directory')
    return found


def files():
    src=sorted(p for p in APP.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    check(all(p.parent==APP and p.resolve().parent==APP and not p.is_symlink() and
              p.suffix in ('.cjs','.py','.js','.css') for p in src),'Unrecognized source')
    return docs()+src+[ROOT/'tests'/'test_repair_study.py']


def public_strings(obj,name):
    # The signed dependence input names two upstream digests "passages".
    # Permit only these two concrete parent objects, never any strings or actual passage fields.
    parents=()
    if name=='dependence.json':
        parents=tuple(obj['sources'][g] for g in BATCHES)
        for node in parents:
            check(set(node)=={'sample','passages','material'} and
                  isinstance(node['passages'],dict) and set(node['passages'])=={'A','J'} and
                  all(isinstance(s,str) and re.fullmatch('[0-9a-f]{64}',s)
                      for s in (node['sample'],node['material'],*node['passages'].values())),
                  'Expected only digests in the control provenance')
    pending=[obj]
    while pending:
        v=pending.pop()
        if isinstance(v,dict):
            reserved=set(v)&SENSITIVE
            check(not reserved or (reserved=={'passages'} and any(v is t for t in parents)),
                  'Private field in '+name)
            if 'note' in v:
                check(isinstance(v['note'],dict) and set(v['note'])==set('tag side round answer assumed quotes masked'.split()),
                      'Unexpected repeat metadata')
            if 'title' in v:
                check(v['title'] in KEYS,'Unexpected name')
            pending.extend(v.keys())
            pending.extend(v.values())
        elif isinstance(v,list):
            pending.extend(v)
        elif isinstance(v,str):
            # The only public sources with URLs here are the statistics office links.
            if '://' in v:
                check(name=='official.json' and re.fullmatch(
                    r'https://www\.stats\.gov\.cn/(?:sj/zxfb(?:hjd)?|xxgk/sjfb/zxfb2020)/\d{6}/t\d{8}_\d+\.html',v),'Unexpected URL in '+name)
            if re.search(r'[\u3400-\u9fff]',v):
                check(v in CATEGORIES or v.removeprefix('domain_') in CATEGORIES,'Unexpected text in '+name)
            check(len(v)<=180 and '@' not in v,'Unexpected value in '+name)
        elif type(v) is float:
            check(math.isfinite(v),'Non-finite number')


def safe_page(body):
    blob=re.search(r'<script id="figures" type="application/json">(.*?)</script>',body,re.S)
    check(blob and len(re.findall(r'<script\b',body,re.I))==2,'Embedded script count')
    js=(APP/'study.js').read_text('utf8')
    css=(APP/'study.css').read_text('utf8')
    signature=base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    check('<script>'+js+'</script>' in body and '<style>'+css+'</style>' in body and
         f"script-src 'sha256-{signature}'" in body and "default-src 'none'" in body and
         "connect-src 'none'" in body and 'src="' not in body,'Page content not self-contained')
    obj=loads(blob[1])
    check(set(obj)==set('rule big news numeric swaps limits boundary given focus challenge review readings withdraw items cases'.split())
          and obj['cases'] is None,'Private page')
    public_strings(obj,'public page')
    return obj


def linked_dashboard(body):
    obj=safe_page(body)
    news,main,extra,focus,gaps,given=map(data,['news','census','reserve','focus','gaps','reference'])
    check(obj['rule']==data('development')['winner']['rule'] and obj['big'] is True,'Different system')
    check(obj['boundary']==data('boundary'),'Inconsistent threshold bounds')
    check(obj['numeric']==data('numbers')['table'] and obj['readings']==data('readings') and
         obj['swaps']=={k:v['full'] for k,v in data('swap')['summary'].items()} and
         obj['withdraw']==data('withdraw') and obj['challenge']=={k:focus['numeric'][k] for k in ('summary','verdicts')},
         'Inconsistent supplementary results')
    for g in BATCHES:
        check(obj['news'][g]=={k:news[g][k] for k in ('primary','prior','all','paired','retrieval','logprob')},
              'Mixed news rows')
        check(obj['focus'][g]==focus['news'][g]['summary'] and obj['review'][g]==
              dict(main=main[g]['full'],more=main[g]['order']['repeat'],risk=extra[g]['risk']['full'],
                   unknown=extra[g]['unknown']['full'],controls=extra[g]['repeat']),'Reading mismatch')
        check(obj['limits'][g]=={mode:{k:v[k] for k in ('current','best','base','both')}
           for mode,v in gaps[g].items()} and obj['given'][g]=={k:given[g][k] for k in ('repeat','by','ceiling')},
           'Diagnostic counts')
        excerpts={q['id']:q for q in given[g]['items']}
        extend={q['id']:q['read'] for q in main[g]['additional']+extra[g]['additional']}
        check(len(extend)==520,'Incorrect reading count')
        for x,y in zip(data(g),obj['items'][g],strict=True):
            entry=excerpts[x['id']]
            observed=dict(x['read'] or extend[x['id']],H=entry['H'])
            row={k:x[k] for k in ('id','pair','truth','part','tags')}
            row.update(audit={k:observed[k]['tag'] for k in 'ACJH' if k in observed},literal=entry['literal'],
                       initial=x['read'] is not None,
                       pred={t+'.'+k:p for t,a in x['pred'].items() if t!='evidence' for k,p in a.items()},
                       hits={k:x['hits'][k]['document'] for k in 'ACJ'},logprob={k:x['qa'][k] for k in ('n','empty','given','difference')})
            check(row==y,'Anonymous dashboard drift')


def verify_receipts(records):
    timeline=records['timeline']
    clocks={}
    for name,ref in timeline.items():
        clocks[name]=datetime.fromisoformat(ref['time'])
        check(clocks[name].utcoffset().total_seconds()==0 and
             re.fullmatch('[0-9a-f]{64}',ref['digest']),'Bad checkpoint')
    check(list(clocks.values())==sorted(clocks.values()),'Timeline not sorted')
    def order(*keys):
        check(all(clocks[a]<=clocks[b] for a,b in zip(keys,keys[1:])),'Unsealed test')
    order('sample','base','search','windows','fit_reranker','reranked','one_plan')
    order('sample','ask_end','one_end','two_end','all_end','cut_read','first_end',
          'second_end','left_end','right_end','simulated','extras','boundary_plan','development','choice','trained')
    order('check_four','check_nine','bounded','development')
    for name in ('late','early','numeric'):
        order('trained','predicted_'+name,'all_predicted','news_join','census','reserve','offline')
    order('all_predicted','specified_plan','specified_end','news_join','specified','offline')
    order('all_predicted','numeric','offline')
    order('exports','boundary','offline')
    order('specified','boundary')
    order('all_predicted','switch_predicted','switch_report','offline')
    order('all_predicted','cut_predicted','cut_report','offline')
    for name in BATCHES:
        f=records['format_audit'][name]
        check(set(f['checks'])=={'joint.direct','joint.match','nine.direct','nine.match'} and
              f['predictions']==timeline['predicted_'+name]['digest'],'Format checks')
        check(all(t['n']==sum(t['choices'].values())==720 and set(t['choices'])<=
              {'identical','tied','outside'} and 0<=t['mean_label_mass']<=1.00002
              for t in f['checks'].values()),'Raw vocabulary check size')
    jobs=records['measurements']
    check(len(jobs)==len({(r['panel'],r['stage']) for r in jobs})==95,'Job count')
    for k,v in records['totals'].items():
        group=[r for r in jobs if r['stage']==k]
        check(len(group)==v['panels'],'Wrong job count')
        for field in v.keys()-{'panels'}:
            check(abs(math.fsum(r[field] for r in group)-v[field])<1.e-5,'Job total mismatch')
    check(set(records['totals'])=={r['stage'] for r in jobs},'Missing totals')
    for k,v in records['protocols'].items():
        check(Path(k).name==k and k.endswith('.md') and digest(OUT/k)==v,'Registered design changed')
    check(digest(OUT/'screening.json')==records['screening'] and data('screening')['prior']==digest(PREVIOUS),
          'Previous snapshot changed')


def headline(body):
    expected={}
    for k,title in [('late','较晚'),('early','较早')]:
        rows=data(k)
        for name,system in [('词项 D','literal.D'),('原材料 D','aligned.D'),('原方案 X','aligned.X'),
                            ('本轮 Y','joint.Y')]:
            a,b=system.split('.')
            cnt=Counter((r['part'],r['truth'],r['pred'][a][b]) for r in rows)
            positive=cnt['balanced','S','S']
            negative=cnt['balanced','R','R']
            right=positive+negative
            expected[title+' · '+name]=[str(right),f'{right/4:.2f}%',str(cnt['balanced','R','S']),
                str(200-negative),str(cnt['balanced','S','R']),str(cnt['risk','R','S']),
                str(200-cnt['risk','R','R']),str(cnt['unknown','U','U'])]
    rows=[line for line in body.splitlines() if line.startswith('|')]
    seen=set()
    for line in rows:
        bits=[s.replace('**','').strip() for s in line.strip().strip('|').split('|')]
        if bits[0] in expected:
            check(expected[bits[0]]==bits[1:] and bits[0] not in seen,'Summary mismatch '+bits[0])
            seen.add(bits[0])
    check(seen==expected.keys(),'Missing main results table')
    return sum(len(v) for v in expected.values())


def common_errors(rows):
    """Cross the four readings with the explanation, only on joint false supports."""
    counts=Counter()
    for x,y,truth,first,h,j,w,audit in rows:
        if truth!='R' or x!='S' or y!='S':
            continue
        check(all(s in ('S','R','U') for s in (first,h,j,w)),'Missing evidence reading')
        check(audit and audit['layer']=='error','Missing joint error audit')
        counts['n']+=1
        counts['J']+=j=='R'
        counts['W']+=w=='R'
        counts['gain']+=j!='R' and w=='R'
        counts['loss']+=j=='R' and w!='R'
        if 'R' not in (first,h,j,w):
            counts['none']+=1
            counts['unresolved']+=not (audit['target']=='R' and audit['category']=='K')
    check(counts['W']-counts['J']==counts['gain']-counts['loss'],'Review transitions')
    return counts


def supplement_tables(body):
    """Independently align the unaggregated anonymous observations with both tables."""
    extra,notes=[data(name)['groups'] for name in ('followup','arguments')]
    reference,review,main,more=map(data,('reference','review_stats','census','reserve'))
    columns=[]
    for g in BATCHES:
        items=data(g)
        later={r['id']:r['read'] for r in main[g]['additional']+more[g]['additional']}
        aligned=[]
        change=correct=0
        same=Counter()
        for row,s,q,h in zip(items,extra[g],notes[g],reference[g]['items'],strict=True):
            i=row['id']
            check(i==s['id']==q['id']==h['id'],'Unaligned explanations')
            x=row['pred']['aligned']['X']
            y=row['pred']['joint']['Y']
            t=row['truth']
            change+=x!=y
            if row['part']=='balanced':
                correct+=x!=y or y==t
                for mode in ('strict','wide'):
                    if q[mode] in ('S','R') and q[mode]!=t:
                        check(x==y,'A conflicting ending affects the comparison')
            if x==y=='S' and t=='R':
                same[row['part']]+=1
                first=(row['read'] or later[i])['J']['answer']
                pair=s['reader']
                aligned.append((x,y,t,first,h['H']['answer'],pair['J']['answer'],pair['W']['answer'],q['audit']))
        counts=common_errors(aligned)
        stats=review[g]['limits']
        ideal=stats['perfect']
        check(ideal['n']==change and ideal['metrics']['correct']==correct and not ideal['numeric'],
              'Inconsistent perfect review')
        repairs=[stats['shared_after_perfect'][p]['additional']['both'] for p in ('balanced','risk')]
        check(sum(repairs)==stats['after_required'],'Review minima')
        columns.append([f'{change}/{len(items)}',f'{correct/4:.2f}%',f"{same['balanced']}/200",
            f"{same['risk']}/200",f'{repairs[0]} + {repairs[1]}',str(stats['all_items']['attained']),
            str(counts['n']),str(counts['J']),str(counts['W']),f"{counts['gain']} / {counts['loss']}",
            str(counts['none']),str(counts['unresolved'])])
    section=body.split('## 只复核两套方案的分歧，能否解决问题')[-1].split('### 核对题库解释后')[0]
    observed=[]
    for ln in section.splitlines():
        if ln.startswith('| ') and not ln.startswith('| ---') and not ln.endswith('| 较晚 | 较早 |'):
            observed.append(tuple(ln[2:-2].split(' | ')[1:]))
    check(observed==list(zip(*columns,strict=True)),'Incorrect summary of post-hoc review')
    return sum(map(len,columns))


def reserve_limits(available,drawn):
    """Per-time quotas are non-exchangeable. No new held-out items are opened."""
    result={}
    for k in BATCHES:
        quota=drawn[k]
        remaining={t:available[k][t]-quota[t] for t in 'SRU'}
        check(min(remaining.values())>=0,'Draw exceeds candidates')
        result[k]={t:(remaining[t],max(0,quota[t]-remaining[t])) for t in 'SRU'}
    return result


def capacity():
    info=data('screening')
    n={k:Counter(t['truth'] for t in data(k)) for k in BATCHES}
    check(all(d==dict(S=200,R=400,U=120) for d in n.values()),'Unexpected class layout')
    remain=reserve_limits(info['availability'],n)
    totals={t:tuple(sum(remain[k][t][i] for k in BATCHES) for i in range(2)) for t in 'SRU'}
    count=sum(x for x,_ in totals.values())
    check(info['remaining']==count+sum(sum(q.values()) for q in n.values()),'Held-out capacity')
    s=(OUT/'NEXT.md').read_text('utf8')
    for label,b in [('较晚',remain['late']),('较早',remain['early']),('两期合计',totals)]:
        row='| '+' | '.join([label,*[f'{b[t][0]} / {b[t][1]}' for t in 'SRU'],
                             str(sum(y for _,y in b.values()))])+' |'
        check(s.replace('**','').splitlines().count(row)==1,'Incorrect quotas '+label)
    return count,sum(y for _,y in totals.values())


def scan():
    capacity()
    links=0
    pages=docs()
    for p in pages:
        check(p.suffix in ('.json','.html','.md','.csv'),'Unexpected public file')
        s=p.read_text('utf-8-sig')
        check(not any(word in s.lower().replace(chr(92),'/') for word in DENY),'Local path or secret '+p.name)
        if p.suffix=='.json':
            public_strings(loads(s),p.name)
        elif p.suffix=='.md':
            for link in re.findall(r'\[[^\]\n]*\]\(([^)\n]+)\)',s):
                part=link.partition('#')[0]
                if not part or part.startswith('https://'):
                    continue
                path=(p.parent/unquote(part)).resolve()
                check(path.is_relative_to(ROOT) and path.is_file(),'Broken local link '+p.name+' '+link)
                links+=1
        elif p.suffix=='.html':
            check(p.name=='comparison.html','Another HTML page')
            linked_dashboard(s)
    check((OUT/'comparison.html').exists() and (OUT/'REPLAY.md').exists(),'Missing overview')
    verify_receipts(data('receipts'))
    body=(OUT/'REPORT.md').read_text('utf8')
    cells=headline(body)
    supplement_tables(body)
    return links,cells


def searchable(value,minimum):
    # Some HTML windows contain only tabs, spaces or line breaks, just like code indentation.
    return isinstance(value,str) and len(value)>=minimum and bool(value.strip())


def check_private():
    from record_study.core import DATA,dependency
    from record_study.hide import hide
    from repair_study.shared import RUN
    from repair_study import sample,tables
    dependency()
    import ahocorasick
    patterns=ahocorasick.Automaton()
    def include(s,length):
        if searchable(s,length):
            patterns.add_word(s,True)
            patterns.add_word(hide(s),True)
    for row in loads(DATA.read_text('utf-8-sig')):
        include(row.get('explanation'),22)
        include((row.get('evidence') or {}).get('text'),22)
    for g in BATCHES:
        for row in sample.get(g)[0]:
            include(row['text'],1)
    for name in ('late','early','both_late','both_early','probe_numeric','probe_withdraw','probe_swap'):
        for d in loads((RUN/'inputs'/name/'blind.json').read_text('utf8')):
            include(d['text'],10)
            for para in d['passages']:
                include(para,24)
                # Also test local portions, not only complete passages.
                for j in range(0,len(para)-33,17):
                    include(para[j:j+34],34)
    from repair_study import further
    for doc in further.panel()[0]:
        for para in doc['passages']:
            include(para,24)
            for j in range(0,len(para)-33,17):
                include(para[j:j+34],34)
    for r in tables.load()[0].values():
        for z in r['claims']:
            include(z['raw'],14)
    # Do not read any of the new rationale annotations before all are closed.
    root=RUN/'rationale'
    if (root/'end.json').is_file():
        from repair_study import blind
        for card in loads((root/'deck.json').read_text('utf8')):
            for para in card['passages']:
                include(para,18)
                for j in range(0,len(para)-33,17):
                    include(para[j:j+34],34)
            entry=loads(blind.file(root,card['id']).read_text('utf8'))['data']['observation']
            include(entry['notes'],12)
            for t in entry['citations']:
                include(t['quote'],14)
    patterns.make_automaton()
    for p in files():
        check(not any(True for _ in patterns.iter(p.read_text('utf-8-sig'))),'Possible verbatim excerpt '+p.name)
    print('Exact-string checks passed',len(patterns),'patterns')


def package(create=False):
    links,cells=scan()
    doc={str(p.relative_to(ROOT).as_posix()):dict(sha256=digest(p),bytes=p.stat().st_size)
         for p in files()}
    payload=(json.dumps(dict(scope='MiniFact evidence completion study',links=links,cells=cells,
                             files=doc),ensure_ascii=False,indent=2)+'\n').encode('utf8')
    if create and not MANIFEST.exists():
        with MANIFEST.open('xb') as f:
            f.write(payload)
    check(MANIFEST.read_bytes()==payload,'Manifest changed')
    print('Verified',len(doc),'files,',links,'links and',cells,'main result cells',digest(MANIFEST))


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify','private','scan'))
    op=cli.parse_args().mode
    if op=='private':
        check_private()
    elif op=='scan':
        print('Local links and headline cells',scan())
    else:
        package(op=='create')
