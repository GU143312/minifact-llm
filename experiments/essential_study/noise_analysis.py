"""Do not pool the extra background contrast with the primary analysis."""
from collections import Counter
from . import ledger
from .core import read, sha, unique, labels, require, RUN
from .gather import BASIC
from .distractor import retrieval
from .scoring import summary, transitions, shift


def assemble(news):
    retrieval(False)
    ranks=unique(read(RUN/'audit/distractor.ranking.json'))
    records=unique(labels('distractor'))
    values=ledger.collect('distractor')
    rows=[]
    for r in news:
        k=r['id']
        if k not in records:
            continue
        spec=records[k]
        more={arm:values[key] for arm,key in spec['cases'].items()}
        require(all(b['claim']==k for b in more.values()), 'Background mismatched')
        require(r['audit']['before'] in 'UA' and r['audit']['after'] in 'SR',
                'Undocumented selection')
        selected={a:{m:r[a][m] for m in BASIC} for a in ('main','augmented')}
        rows.append(dict(id=k,truth=r['truth'],number=spec['number'],kind=spec['kind'],
                    ranking=ranks[k]['readings'],additions=ranks[k]['added'],
                    length=spec['length'],extra=spec['extra'],
                    before=r['audit']['before'],after=r['audit']['after'],**selected,
                    **{arm:b['votes'] for arm,b in more.items()}))
    require(len(rows)==38 and unique(rows).keys()==records.keys()==ranks.keys(), 'Missing decisions')
    return sorted(rows,key=lambda d:d['number'])


def ranking(rows):
    out={}
    for m in ['lex','diverse','target']:
        g=[r['ranking'][m] for r in rows]
        out[m]={k:sum(t[k] for t in g) for k in ('any','all','background','hits')}
    return dict(n=len(rows),entries=sum(x['additions'] for x in rows),
                fits=sum(x['additions']<=2 for x in rows),methods=out)


def report(rows):
    u=[r for r in rows if r['before']=='U']
    require(len(u)==36 and len(rows)==38, 'Do not mix ambiguous with unknown')
    full=summary(rows,'augmented','after',slim=True)
    orig=summary(rows,'main','truth',slim=True)
    x=shift(u,'main','background','before',slim=True)
    out=dict(n=len(rows),labels=dict(Counter(r['truth'] for r in rows)),
             agent=dict(Counter(r['after'] for r in rows)),
             background_kind=dict(Counter(r['kind'] for r in rows)),
             mean_words={k:sum(r[k] for r in rows)/len(rows) for k in ('length','extra')},
             ranking=ranking(rows),after=full,initial_source=orig,unknown=x)
    for a,b,key in [('main','background','add_background'),('background','restored','restore'),
                    ('main','augmented','add_evidence'),('augmented','restored','coexist')]:
        out[key]=dict(source=shift(rows,a,b,'truth',slim=True),
                      matched=shift(rows,a,b,'after',slim=True),
                      transitions=transitions(rows,a,b))
    out['trajectories']={}
    for m in BASIC:
        out['trajectories'][m]=dict(
           abstain_then_right=sum(r['background'][m]=='U' and r['restored'][m]==r['after'] for r in u),
           refuses_irrelevant_and_right=sum(r['main'][m]==r['background'][m]=='U'
                and r['restored'][m]==r['augmented'][m]==r['after'] for r in u),
           both_extended_right=sum(r['augmented'][m]==r['restored'][m]==r['after'] for r in rows),
           all_same=sum(len({r[v][m] for v in ('main','background','augmented','restored')})==1
                        for r in rows))
    return out


def links(rows):
    notes={d['i']:d for d in read(RUN/'audit/distractors.json')}
    targeted={d['i']:d for d in read(RUN/'audit/additions.json')}
    stuff=['# 补查对照 · 相近背景与关键资料', '',
           '本机研究记录。编号沿用 80 题补查次序。只列初读为不足或有歧义、补查后转为明确判断的 38 条。判定顺序为原配材料、只加背景、只补针对性资料、加背景再补资料。S 表示支持，R 表示反驳，U 表示不足，X 表示无效，A 表示歧义。补查标签由 Agent 复读，仅用于诊断。', '']
    source=unique(labels('enriched'))
    from .core import inputs
    docs=unique(inputs('news'))
    def safe(s):
        return s.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;').replace('[','\\[').replace(']','\\]').replace('|','\\|')
    def ref(q):
        require(q['url'].startswith(('https://','http://')) and '\n' not in q['url'],'Unsafe source')
        return safe(q['note'])+' ['+safe(q['org'])+']('+q['url'].replace(')','%29')+')'
    for r in rows:
        i=r['number']
        q=notes[i]
        d=docs[source[r['id']]['original']]
        tag={'topic':'主题相近','entity':'人、地、机构或对象相同'}[q['kind']]
        stuff += [f"## 补查 {i:02d}　{tag}",'', '> '+safe(d['text']),'',
                  f"来源 {r['truth']}　初读 {r['before']}　复读 {r['after']}",'',
                  '**背景。** '+safe(q['why'])+' '+ref(q),'','**补回的记录**','']
        for link in targeted[i]['add']:
            stuff+=['- '+ref(link)]
        stuff+=['','| 方法 | 原材料 | 加背景 | 加资料 | 背景后再加资料 |',
                 '| --- | --- | --- | --- | --- |']
        for m in BASIC:
            stuff+=['| '+m+' | '+' | '.join(r[k][m] for k in ('main','background','augmented','restored'))+' |']
        stuff+=['']
    return '\n'.join(stuff)
