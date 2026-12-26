"""Post-hoc reading of every fixed pair of passages. Neither select nor retune."""
from argparse import ArgumentParser
from collections import Counter
import re
from .core import RUN, OUT, code, keyed, need, save, stamp, write
from .whole import data, reviewed, TAGS, ORDER
from .audit import DIR, reviewed as first, sealed_rows
from .decision import evaluated
from .census import locator

LABELS='SRU'
WHEN={'recent':'2023–2024','earlier':'2022'}
GROUPS=['S','R','risk','unknown']
NAME={'S':'主组真例','R':'主组反例','risk':'额外反例','unknown':'来源不足'}
COHORT={'absent':'未写年份','different':'写了其他年份','same':'只写记录年','multiple':'记录年及其他年'}
GAP={'N':'数值或统计口径','A':'对象或范围','V':'转述、语气、程度或因果','E':'事件或主题不同',
     'P':'并列事实或关键行为','C':'歧义、评价或冲突','T':'仅缺时间，偏支持','D':'仅缺时间，偏反驳'}


def time_bin(text,year):
    years=set(re.findall(r'(?<!\d)((?:19|20)\d{2})\s*年',text))
    if not years:
        return 'absent'
    if str(year) not in years:
        return 'different'
    return 'same' if len(years)==1 else 'multiple'


def collect():
    route,_=data('route')
    docs,plan=data()
    results,sig=reviewed()
    link,original=sealed_rows(DIR,'map.json','route')
    pages,prior=sealed_rows(DIR/'pages','map.json','route')
    notes,source=first('pages')
    early={}
    for k,r in link.items():
        entry=pages[k+'-aligned']
        early[r['split'],r['raw']]=(entry['packet'],notes[entry['review']]['verdict'])
    need(len(early)==144 and results.keys()==route.keys()==docs.keys(),'Unlinked review')
    inputs=dict(previous=original,reading=prior,pages=source,plan=plan,final=sig)
    batches={}
    for name in ORDER:
        raw,ref,proof=evaluated(name)
        by=keyed([dict(row,id=j) for j,row in route.items() if row['split']==name],'raw')
        codes=locator(ref)
        need(len(by)==720 and by.keys()==ref.keys()==raw.keys(),'Coverage')
        inputs[name]=proof
        out=[]
        for i,(index,pair) in codes.items():
            item=by[i]
            h=item['id']
            q=ref[i]
            crew=raw[i]['aligned']
            note=results[h]
            old,prev=early.get((name,i),(item['packet'],None))
            need(old==item['packet']==crew['packet'],'Wrong material')
            a=crew['verdict']
            need(a['X'] in LABELS and a['D'] in LABELS,'Unaccounted invalid judgement')
            out.append(dict(id=index,pair=pair,truth=q['truth'],part=q['part'],X=a['X'],D=a['D'],
                 verdict=note['verdict'],assume=note['assume'],category=note['category'],
                 masked=item['masked'],quotes=len(note['citations']),first=prev,
                 calendar=time_bin(docs[h]['text'],q['year'])))
        need(len([r for r in out if r['first']])==72,'Initial overlap')
        batches[name]=out
    return batches,inputs


def score(rows,model,key='verdict'):
    def count(a,b):
        return sum(r[key]==a and r[model]==b for r in rows)
    directions={a:[count(a,b) for b in LABELS] for a in LABELS}
    def n(p):
        return sum(p(r) for r in rows)
    return dict(n=len(rows),matrix=directions,answer=n(lambda r:r[model]==r['truth']),
        aligned=n(lambda r:r[model]==r[key]),same=n(lambda r:r[key]==r['truth']!='U'),
        backed=n(lambda r:r[model]==r[key]==r['truth']!='U'),
        without=n(lambda r:r[model]==r['truth']!='U' and r[key]=='U'),
        conflict=n(lambda r:r[model]==r['truth']!='U' and r[key] not in ('U',r[model])),
        missing=n(lambda r:r[key]=='U'),stop=count('U','U'),
        FP=n(lambda r:r['truth']=='S' and r[model]=='R'),
        FN=n(lambda r:r['truth']=='R' and r[model]!='R'),
        FA=n(lambda r:r['truth']=='R' and r[model]=='S'),
        false_without=n(lambda r:r['truth']=='R' and r[key]!='R'),
        false_found_without=n(lambda r:r['truth']=='R' and r[key]!='R' and r[model]=='R'),
        false_missed_despite=n(lambda r:r['truth']=='R' and r[key]=='R' and r[model]!='R'))


def group(r):
    return r['truth'] if r['part']=='balanced' else r['part']


def slots(rows):
    main=[r for r in rows if r['part']=='balanced']
    keep={r['pair'] for r in main if r['calendar']!='same'}
    b={'all':rows,'main':main,'same_pairs':[r for r in main if r['pair'] not in keep],
       'unmasked':[r for r in main if not r['masked']]}
    for k in GROUPS:
        b[k]=[r for r in rows if group(r)==k]
    b.update({k+'_new':[r for r in y if not r['first']] for k,y in list(b.items())
              if k not in ('unmasked','same_pairs')})
    for k in COHORT:
        b[k]=[r for r in rows if r['calendar']==k]
    for k in GAP:
        b[k]=[r for r in rows if r['category']==k]
    return b


def summarize(rows):
    batches=slots(rows)
    groups={}
    for k,g in batches.items():
        groups[k]={a:score(g,a) for a in ('D','X')}
        groups[k]['time']=score(g,'X','assume')
    repeat=Counter(r['first']+r['verdict'] for r in rows if r['first'])
    changes={}
    for k in GROUPS:
        t=batches[k]
        changes[k]={a:[sum(r['verdict']==a and r['D']!='R' and r['X']=='R' for r in t),
                       sum(r['verdict']==a and r['D']=='R' and r['X']!='R' for r in t)] for a in LABELS}
    gaps={}
    for c in GAP:
        t=batches[c]
        gaps[c]=[len(t),sum(r['X']=='U' for r in t),sum(r['D']=='U' for r in t),
                 sum(r['truth']=='S' and r['X']=='R' for r in t),
                 sum(group(r)=='R' and r['X']=='R' for r in t)]
    return dict(groups=groups,repeat=dict(sorted(repeat.items())),changes=changes,gaps=gaps,
        masked=sum(r['masked'] for r in rows),quotes=sum(r['quotes'] for r in rows),
        categories={k:sum(r['category']==k for r in rows) for k in TAGS})

def line(*args):
    return '| '+' | '.join(str(v) for v in args)+' |'


def table(title,rows):
    need(all(len(q)==len(title) for q in rows),'Column count')
    return '\n'.join([line(*title),line(*['---']*len(title)),*[line(*r) for r in rows]])


def report(stats):
    body=['# 检索到的两段材料够不够',
        '这次追加核读覆盖 1,440 条，无抽样外推。材料为条件匹配检索选出的两段。D 和 X 用相同材料。'
        '先遮住题号、来源结论、模型结果和第一遍意见，读完整句及材料，写完后再对照。'
        '本次知道主检验的汇总成绩。阅读者仍是同一 Agent，不能把意见当成独立人工裁决。'
        '统计只判断这些文字能否对原句给出确定方向，无法确认报道本身可靠、模型确实依靠这些依据或其他网页能否解决问题。'
        '见[事后登记](WHOLE_DESIGN.md)及[首轮逐项核读](EVIDENCE.md)。',
        '## 答案、材料、来源分开看',
        '“来源”指数据集的裁决。“有依据答对”同时要求预测符合来源，并且按这两段文字能作出同方向的明确判断。'
        '三项相符是偏严格的诊断，不能替换主准确率。下表后三列加起来等于答对数。']
    top=[]
    shifts=[]
    for name,z in stats.items():
        for a in ('D','X'):
            s=z['groups']['main'][a]
            top.append([WHEN[name],a,s['n'],s['answer'],s['backed'],s['without'],s['conflict']])
        for k in ('S','R','risk'):
            for i,b in zip('SUR',['支持','不足','反驳']):
                g=z['groups'][k]
                add,remove=z['changes'][k][i]
                dr=g['D']['matrix'][i][1]
                xr=g['X']['matrix'][i][1]
                need(xr-dr==add-remove,'Paired changes')
                shifts.append([WHEN[name],NAME[k],b,sum(g['X']['matrix'][i]),dr,xr,add,remove,xr-dr])
    body+=[table(['记录年','读法','主组','答对','有依据答对','答对但缺依据','答对但材料方向相反'],top),
           '## 为什么真判假会增加',
           '当材料已能支持真例时，换用 X 反而减少了误判。缺条件时，X 更常给反驳，增加的误判抵消了前一项的收益。'
           '对来源反例，检出增量一部分发生在已有反证时，另一部分发生在材料不够时。'
           '这说明了同题增减的构成，仍不能直接归因于模型内部某一步。'
           '“新增”和“消除”均指从 D 换成 X 后明确判为反驳的变化，对真例意味着误判，对反例意味着检出。',
           table(['记录年','来源','材料','条数','D 反驳','X 反驳','新增','消除','净增'],shifts),
           '## 如果有反证才反驳',
           '“无反证”包括材料不足和材料反向支持。若坚持有反证才反驳，即使把有反证的题全部检出，未检出也至少等于无反证数。'
           '右侧两列先假设所有缺口都可以逐条独立补足，只计算满足 30/200 还差的最低条数，以及仅补齐时间后剩余的无反证数。'
           '这些推论都以本次核读正确为前提，只适用于这两段，不能当作搜索整库后的最低漏检率。']
    risk=[]
    for n,z in stats.items():
        for k in ('R','risk'):
            g=z['groups'][k]
            x=g['X']
            f=x['false_without']
            y=x['false_found_without']
            risk.append([WHEN[n],NAME[k],x['backed'],x['false_missed_despite'],y,f-y,f,max(0,f-30),
                         g['time']['false_without']])
    body.append(table(['记录年','反例组','有反证检出','有反证未检出','无反证却检出','无反证未检出',
                       '无反证合计','至少需新增反证','假设时间吻合后无反证'],risk))
    for n,z in stats.items():
        groups=z['groups']
        main=groups['main']
        x,u=main['X'],groups['unknown']['X']
        a=groups['all']
        s=a['X']
        t=main['time']
        blocks=[]
        for k in GROUPS:
            g=groups[k]
            for i,b in zip(LABELS,['支持','反驳','不足']):
                vals=g['X']['matrix'][i]
                blocks.append([NAME[k],b,sum(vals),*vals,*g['D']['matrix'][i]])
        body.extend(['## '+WHEN[n]+' 年逐项对照',
             table(['来源','材料','条数','X 支持','X 反驳','X 不足','D 支持','D 反驳','D 不足'],blocks),
             f'主组 400 条。材料能给出与来源相符的明确方向共 {x["same"]} 条，X 同向 {x["backed"]} 条。'
             f'假设只缺明确时间的都吻合，分别改为 {t["same"]} 和 {t["backed"]}。'
             f'来源标为不足的 120 条中，当前材料也读为不足的有 {u["missing"]} 条。'
             f'X 对这部分保留不足 {u["stop"]} 条，对全部 120 条保留不足 {u["answer"]} 条。',
             f'本批 720 条按材料判向（含不足），X 与材料读法相同 {s["aligned"]} 条，D 为 {a["D"]["aligned"]} 条。'
             f'其中材料不足 {s["missing"]} 条，X 停下 {s["stop"]} 条，D 停下 {a["D"]["stop"]} 条。'
             '这里混有额外反例与来源不足，不能作总体准确率。按最阻碍判断的一个缺口分类，最后两列只看主组。',
             table(['主要缺口','总数','X 停下','D 停下','真例 X 反驳','反例 X 反驳'],
                   [[v,*z['gaps'][k]] for k,v in GAP.items()]),
             '### 两次阅读和日期口径',
             '上轮只看抽到的 72 条，先拆必要事实再读材料。这次直接判断整句。'
             f'重复题有 {sum(v for k,v in z["repeat"].items() if k[0]==k[1])}/72 条两次方向相同。'
             f'此次共 {z["quotes"]} 个逐字锚点。隐去疑似联系方式等的材料有 {z["masked"]} 题，模型读原文。'
             '下表比较原始材料相同的重复题，可能存在遮盖差异，两次意见都保留。',
             table(['初次 / 再读','支持','反驳','不足'],[[v,*[z['repeat'].get(i+j,0) for j in LABELS]]
                                           for i,v in zip(LABELS,['支持','反驳','不足'])]),
             '记录年按题库的日期字段取得。另用四位阿拉伯数字 1900–2099 后接“年”匹配原句，'
             '没有区分事件、回顾、引用或预测年份。没有出现记录年不能直接认定标错。'
             '下表两项停下数都以材料不足为条件，范围包括主组、额外反例和来源不足。'])
        extra=[]
        for k,v in [('all','全部'),('all_new','未被首次抽到'),*COHORT.items()]:
            a=groups[k]
            extra.append([v,a['X']['n'],a['X']['missing'],a['X']['stop'],a['D']['stop']])
        body.append(table(['范围','总数','材料不足','X 停下','D 停下'],extra))
        subset=[]
        for k,v in [('main','主组'),('main_new','未被首次抽到'),('unmasked','没有遮盖'),
                    ('same_pairs','一对两题都只写记录年')]:
            g=groups[k]
            x=g['X']
            subset.append([v,x['n'],x['answer'],x['backed'],x['FP'],g['D']['FP'],x['FA'],x['FN']])
        body.append(table(['主组子集','总数','X 答对','X 有依据答对','X 真判假','D 真判假','X 假判真','X 未检出'],subset))
    body+=['日期子集仍有同样的缺证据现象。真判假的相对差距对选取哪部分题比较敏感，'
           '分组后样本和题材分布均会改变。不要据此删题后重新验收。模型预训练、检索库及正文日期均未按历史时点隔离。',
           '[返回研究报告](REPORT.md) · [逐题匿名数据](grounds.json) · [全部交叉表](scope.json) · [计算程序](../../record_study/scope.py)']
    return ('\n\n'.join(body)+'\n').encode('utf8')


def run(create):
    records,proof=collect()
    stats={n:summarize(y) for n,y in records.items()}
    return stamp(RUN/'exports'/'scope.json',dict(code=code('scope.py','whole.py','census.py','audit.py'),
                 inputs=proof,records=save(OUT/'grounds.json',records,create),
                 summary=save(OUT/'scope.json',stats,create),
                 sheet=write(OUT/'SCOPE.md',report(stats),create)),create)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=['create','verify'])
    print(run(p.parse_args().mode=='create'))
