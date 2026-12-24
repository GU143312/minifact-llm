"""Post-outcome checks on source reuse and one-sided negative controls."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from hashlib import sha256
import json
import math

import numpy as np

from .crosscheck import OUT, X, Y, prior, decision, check
from .effects import COHORTS, read, merge_readings, rate, grid, interval
from .followup import serialize

SCOPES=('retrieved','inclusive')
LABELS={'pairs':'原配对','retrieved':'配对及检索网页','inclusive':'再连指定页'}
PROBES={'query':'只读原句','A':'原材料','A_testcut':'原材料 · 测试遮句','A_cut':'原材料 · 两边遮句',
        'J':'合读文字','J_testcut':'合读 · 测试遮句','J_cut':'合读 · 两边遮句'}
LEVELS=('全部','去开发重叠','再去判词和照录','再去共用页')


def validate(raw):
    check(raw['phase']=='posthoc' and raw['training']==1040 and
          raw['plan']==sha256((OUT/'DEPENDENCE_PLAN.md').read_bytes()).hexdigest(),'Screening rules')
    for k in SCOPES:
        groups=defaultdict(list)
        for g in COHORTS:
            rows=raw['groups'][g]
            check(len(rows)==720 and {v['id'] for v in rows}==set(range(1,721)),'Missing probe item')
            for r in rows:
                check(set(r)=={'id','cluster','scores'} and set(r['scores'])==set(PROBES) and
                      all(math.isfinite(v) for v in r['scores'].values()),'Check probe scores')
                u=r['cluster'][k]
                check(set(u)=={'component','block','linked','cross'} and
                      type(u['linked']) is type(u['cross']) is bool and type(u['component']) is int,
                      'Unexpected topology')
                groups[u['component']].append((g,u))
        check(set(groups)==set(range(1,len(groups)+1)),'Non-consecutive cluster indices')
        for members in groups.values():
            mixed=len({g for g,_ in members})==2
            check(all(v['linked']==(len(members)>1) for g,v in members) and
                  all(any(t==g and v['cross'] for t,v in members)==mixed for g in COHORTS),
                  'Page connections')
    left,right=SCOPES
    mapping={}
    for rows in raw['groups'].values():
        for r in rows:
            u,w=r['cluster'][left],r['cluster'][right]
            check(mapping.setdefault(u['component'],w['component'])==w['component']
                and all(not u[k] or w[k] for k in ('cross','linked')),'Nested partitions')


def panel(g,controls):
    primary=merge_readings(read(g),read('census')[g],read('reserve')[g],read('reference')[g])
    index={r['id']:r for r in controls}
    out=[]
    seen={}
    for r in primary:
        p=index[r['id']]
        for k in SCOPES:
            j=p['cluster'][k]['block']
            if r['part']=='balanced':
                check(type(j) is int and seen.setdefault((k,r['pair']),j)==j,'Split original pair')
            else:
                check(j is None,'Non-primary in resampling')
        out.append(dict(r,probe=p['scores'],cluster=p['cluster']))
    return out


def resample(rows,name):
    grouped=defaultdict(list)
    for r in rows:
        j=r['pair'] if name=='pairs' else r['cluster'][name]['block']
        grouped[j].append(r)
    data=[]
    for j,cases in sorted(grouped.items()):
        check(Counter(r['truth'] for r in cases)==dict(S=len(cases)//2,R=len(cases)//2)
             and len(cases)%2==0,'Imbalanced group')
        wins=sum(int(decision(r,Y)==r['truth'])-int(decision(r,X)==r['truth']) for r in cases)
        data.append([len(cases),wins])
    z=np.array(data,dtype=np.int32)
    n=len(z)
    samples=np.random.default_rng(42).integers(0,n,(10000,n),dtype=np.int32)
    counts=z[samples].sum(axis=1)
    deltas=counts[:,1]/counts[:,0]
    return dict(blocks=n,largest=int(z[:,0].max()),diff=int(z[:,1].sum()),rows=int(z[:,0].sum()),
                interval=np.round(np.quantile(deltas,[.025,.975],method='linear'),9).tolist())


def paired_risk(rows,strict):
    def harm(r,k):
        y=decision(r,k)
        return y=='S' if strict else y!='R'
    check(all(r['truth']=='R' for r in rows),'Risk cases only')
    n=len(rows)
    old={r['id'] for r in rows if harm(r,X)}
    new={r['id'] for r in rows if harm(r,Y)}
    a,b=len(new-old),len(old-new)
    limit=round(prior.largest(a,n)+prior.largest(n-b,n)-1,9) if n else None
    return dict(n=n,before=len(old),after=len(new),added=a,removed=b,limit=limit)


def screen(r):
    flags=r['flags']
    if flags['reference_reused'] or flags['overlap'] or any(r['reuse']['J'].values()):
        return 0
    if r['surface']['J']['hint'] or r['surface']['J']['copy']:
        return 1
    if r['cluster']['inclusive']['linked']:
        return 2
    return 3


def retained(rows,stage):
    pairs={r['pair'] for r in rows if r['part']=='balanced' and screen(r)<stage}
    return [r for r in rows if (r['pair'] not in pairs if r['part']=='balanced' else screen(r)>=stage)]


def evaluate(rows):
    main=[r for r in rows if r['part']=='balanced']
    risk=[r for r in rows if r['part']=='risk']
    negative=[r for r in main if r['truth']=='R']
    check(len(main)==2*len({r['pair'] for r in main})==2*len(negative),'Matching lost')
    base={}
    for k,side in [(X,'A'),(Y,'J')]:
        right=[r for r in main if decision(r,k)==r['truth']]
        base[k]=dict(n=len(main),correct=len(right),fp=sum(decision(r,k)=='R' and r['truth']=='S' for r in main),
                     supported=sum(r['read'][side]['answer']==r['truth'] for r in right))
    wins=sum(decision(r,Y)==r['truth'] and decision(r,X)!=r['truth'] for r in main)
    losses=sum(decision(r,X)==r['truth'] and decision(r,Y)!=r['truth'] for r in main)
    check(wins-losses==base[Y]['correct']-base[X]['correct'],'Delta')
    return dict(methods=base,wins=wins,losses=losses,extra=len(risk),
         risks={k:paired_risk(part,flag) for k,part,flag in [
           ('strict',negative,True),('missed',negative,False),('extra_strict',risk,True),
           ('extra_missed',risk,False)]})


def one_sided(rows,m):
    main=[r for r in rows if r['part']=='balanced']
    risk=[r for r in rows if r['part']=='risk']
    other=[r for r in rows if r['part']=='unknown']
    pairs=defaultdict(dict)
    def pred(r):
        return 'S' if r['probe'][m]>=0 else 'R'
    for r in main:
        pairs[r['pair']][r['truth']]=r['probe'][m]
    dif=[p['S']-p['R'] for p in pairs.values()]
    strict=sum(pred(r)=='S' and r['truth']=='R' for r in main)
    fp=sum(pred(r)=='R' and r['truth']=='S' for r in main)
    wrong=sum(pred(r)==decision(r,Y)!=r['truth'] for r in main)
    return dict(n=len(main),correct=len(main)-strict-fp,strict=strict,fp=fp,wrong=wrong,
           order=[sum(v>0 for v in dif),sum(v==0 for v in dif),sum(v<0 for v in dif)],
           extra=len(risk),extra_strict=sum(pred(r)=='S' for r in risk),
           unknown=len(other),u_s=sum(pred(r)=='S' for r in other),u_r=sum(pred(r)=='R' for r in other))


def calculate(rows):
    main=[r for r in rows if r['part']=='balanced']
    groups={k:dict(direct=sum(r['cluster'][k]['linked'] for r in rows),
                   cross=sum(r['cluster'][k]['cross'] for r in rows)) for k in SCOPES}
    intervals={k:resample(main,k) for k in LABELS}
    steps=[]
    probe={}
    previous=rows
    for step in range(len(LEVELS)):
        base=retained(rows,step)
        seen={r['id'] for r in base}
        cut=[r for r in previous if r['id'] not in seen]
        removed=evaluate(cut)
        kept=evaluate(base)
        steps.append(dict(kept=kept,removed=removed))
        if step in (0,len(LEVELS)-1):
            probe[str(step)]={k:one_sided(base,k) for k in PROBES}
        previous=base
    check(sum(t['removed']['methods'][X]['n'] for t in steps)+steps[-1]['kept']['methods'][X]['n']==400,
          'Removed rows counted twice')
    return dict(overlap=groups,blocks=intervals,screen=steps,probes=probe)


def fmt(v,keys,field):
    return ' → '.join(str(v[k][field]) for k in keys)


def document(out):
    related=[]
    effects=[]
    risks=[]
    probes=[]
    for g,title in COHORTS.items():
        v=out[g]
        for k,name in LABELS.items():
            n=v['blocks'][k]
            overlap=v['overlap'].get(k,dict(direct='—',cross='—'))
            related.append([title+' · '+name,overlap['direct'],overlap['cross'],n['blocks'],
                            n['largest'],n['diff'],interval(n['interval'])])
        for label,d in zip(LEVELS,v['screen'],strict=True):
            r,c=d['kept'],d['removed']
            a=r['methods']
            count=a[X]['n']
            effects.append([title+' · '+label,count,rate(a[X]['correct'],count),rate(a[Y]['correct'],count),
                        r['wins'],r['losses'],fmt(a,(X,Y),'fp'),fmt(a,(X,Y),'supported'),
                        c['methods'][X]['n'],c['wins']-c['losses']])
            def compare(q):
                b=q['limit']
                return '—' if b is None else f"{q['before']} → {q['after']}（{b*100:+.2f}）"
            risks.append([title+' · '+label,count//2,r['extra'],*[compare(b) for b in r['risks'].values()]])
        for step,results in v['probes'].items():
            for k,a in results.items():
                probes.append([title+' · '+('全' if step=='0' else '保留')+' · '+PROBES[k],
                   f"{a['correct']}/{a['n']}",rate(a['correct'],a['n']),a['strict'],a['fp'],
                   ' / '.join(map(str,a['order'])),a['wrong'],f"{a['extra_strict']}/{a['extra']}",
                   f"{a['u_s']} / {a['u_r']}"])
    return '\n\n'.join([
        '# 同一篇材料和单边线索能解释多少',
        '[主要结果](REPORT.md) · [检查范围与顺序](DEPENDENCE_PLAN.md) · '
        '[匿名分组和分数](dependence.json) · [复算明细](dependence_stats.json)',
        '这是已知主检验结果后的敏感性分析。所有正式判决保持不变。'
        '先问配对之间是否真的独立，再问排除已知重叠、判词或整句复现后，同题优势和漏检是否仍在。'
        '最后让简易分类器只见一边文字，检查可能存在的线索。',
        '## 共用来源会改变区间吗',
        '共用数按 720 题中有多少条与全体其余 1,439 题至少共用一行计。跨期是其中直接连到另一时段的题数。'
        '后四列限每期 400 题。先连上原配对，再将同一时段主组里共享库内网页行的题相连，按连通组整组重抽。'
        '检索页含 A 和 C 所选行，指定页指题库所列 H。最大组按题数计。区间为 Y 减 X 的准确率差，单位为百分点。',
        grid(['时期与连法','共用','跨期','组数','最大组','净多对','95% 区间'],related),
        '各行固定种子后分别从头抽取 10,000 次，每次按当次抽到的总题数算差。'
        '正式配对区间先完成真假分层抽样，因此随机数序列可能与这里略有不同。'
        '这里按库内行识别重叠，同一事件可有多篇报道，同文转载也可能在不同的行，无法确认样本完全独立。',
        '## 逐层排除，保留完整配对',
        '第一层排除和开发资料有已知重叠的题。第二层再排除 J 出现预定提示词或照录原句的题。'
        '最后排除与任何其他新题直接共用检索页或指定页的题。一方被排除，另一方也不进入主组。'
        '下表“改对”和“改错”只算仍保留的题。有据答对要求题库、判决和核读方向三者一致，对 X 查原材料，对 Y 查合读。'
        '最后两列只算这一步额外移去的主组题及其原来贡献的答对数差。',
        grid(['范围','主组','X','Y','改对','改错','真判假 X→Y','有据答对 X→Y','移去题数','移去净差'],effects),
        '### 保留题的两种漏检',
        '两种分母分别为主组反例与额外反例数。每格给 X → Y 个数，括号内为同题风险差的保守单侧 95% 上界，'
        '单位为百分点。额外反例独立排除。筛选会改变组成，不能把剩余题当成新验收集。',
        grid(['范围','主反例','额外反例','主假判真','主未检出','额外假判真','额外未检出'],risks),
        '## 只读题面或只读材料能猜中多少',
        '沿用[旧程序](../../record_study/shortcut.py)的字符组合与核岭回归，仅以原 520 对拟合。'
        '“全”指同一时期的原分组，“保留”指三次排除后。测试遮句在预测时遮去带判词的句子，两边遮句还将旧拟合材料做相同处理。'
        '遮去的句子可能也包含有用事实。只读材料仍然能看到按原句检索返回的文字。',
        '这些读者只答支持或反驳。假判真数也就是全部未检出数。高 / 平 / 低按原配对比较真例与反例的支持分。'
        '同错为在主组与 Y 错成同一方向的题数。原生不足单列强制选支持 / 反驳的题数。'
        '这些模型不具备暂停机制，不能与正式 Y 直接互换或据此推算 Y 用了多少捷径。',
        grid(['时期与输入','主组答对','准确率','假判真','真判假','高 / 平 / 低','同错','额外假判真','不足强选'],probes),
    ])+'\n'


def main(create):
    raw=read('dependence')
    validate(raw)
    out={g:calculate(panel(g,raw['groups'][g])) for g in COHORTS}
    data=(json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode('utf8')
    md=document(out).encode('utf8')
    serialize(OUT/'dependence_stats.json',data,create)
    serialize(OUT/'DEPENDENCE.md',md,create)
    print('Verified paired screening, exposure and seven one-sided readers')


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=('create','verify'))
    main(p.parse_args().action=='create')
