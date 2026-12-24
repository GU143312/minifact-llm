"""Account for the exact cost of withholding a refutation, without choosing another system."""
from argparse import ArgumentParser
from collections import Counter
from itertools import combinations
from .core import OUT, need, read, save, write

PERIODS={'recent':'2023–2024','earlier':'2022'}
REASONS={'E':'其他事件','A':'范围对象','N':'数量口径','T':'缺时间偏支持',
         'D':'缺时间偏反驳','V':'语气因果','P':'并列行为','C':'歧义冲突'}
RULES={'original':'原 X','check':'触发补查','positive':'D 给支持',
       'switch':'按需补查不再反驳','agree':'D 支持且补查不再反驳',
       'unsure':'材料不足','no_R':'没有明确反证','time':'假定日期吻合仍无反证'}
FIELDS=('safe','main','extra','kept')


def group(z):
    if z['part']=='balanced':
        return 'safe' if z['truth']=='S' else 'main'
    return 'extra' if z['part']=='risk' else 'kept'


def veto(row,note):
    """Selection never consults the reference direction, split or group."""
    if row['pred']['aligned']['X']!='R':
        return set()
    d=row['pred']['aligned']['D']=='S'
    a=row['pred']['add']['X']!='R'
    return {k for k,on in dict(check=row['flags']['screened'],positive=d,switch=a,
        agree=d and a,unsure=note['verdict']=='U',no_R=note['verdict']!='R',
        time=note['assume']!='R').items() if on}


def budget(x,limits,minimum):
    return dict(required=max(0,x['fp']-limits['fp']),correct_room=x['correct']-minimum,
        risk_room=limits['missed']-x['missed'],main=min(x['correct']-minimum,limits['missed']-x['missed']),
        extra=limits['extra_missed']-x['extra_missed'])


def after(x,counts):
    return dict(correct=x['correct']-counts['main'],strict=x['strict'],
        missed=x['missed']+counts['main'],fp=x['fp']-counts['safe'],
        extra_strict=x['extra_strict'],extra_missed=x['extra_missed']+counts['extra'],
        unknown_kept=x['unknown_kept']+counts['kept'])


def score(rows,grounds,gate):
    x=gate['metrics']
    limits=gate['limits']
    room=budget(x,limits,gate['required'])
    need(min(room['main'],room['extra'])>=0 and
         all(x[k]<=limits[k] for k in ('strict','extra_strict')),'Other constraints already failed')
    signals={k:Counter() for k in RULES}
    counts={k:Counter() for k in REASONS}
    for i,(r,z) in enumerate(zip(rows,grounds,strict=True),1):
        need(i==r['id']==z['id'] and (r['truth'],r['part'])==(z['truth'],z['part'])
            and all(z[k]==r['pred']['aligned'][k] for k in ('X','D')),'Misaligned records')
        f=group(z)
        for rule in veto(r,z):
            signals[rule][f]+=1
        if z['verdict']=='U' and z['X']=='R':
            counts[z['category']][f]+=1
    need(sum(counts.values(),Counter())==signals['unsure'],'Unclassified abstention')
    return dict(budget=room,results={k:after(x,c) for k,c in signals.items()},
                withheld={k:{j:c[j] for j in FIELDS} for k,c in signals.items()},
                reasons={k:{j:c[j] for j in FIELDS} for k,c in counts.items()})


def bounds(groups):
    """Use all subsets for a feasibility question. Do not return a chosen subset."""
    limits=[r['budget'] for r in groups]
    def loss(r,kept,f):
        return sum(r['reasons'][c][f] for c in kept)
    def fits(costs,kind):
        return all(c<=b[kind] for c,b in zip(costs,limits,strict=True))
    eligible=feasible=unchanged=total=0
    minima=dict(main=None,extra=None,with_extra=None)
    for n in range(len(REASONS)+1):
        for sub in combinations(REASONS,n):
            total+=1
            if any(loss(r,sub,'safe')<r['budget']['required'] for r in groups):
                continue
            eligible+=1
            m=[loss(r,sub,'main') for r in groups]
            e=[loss(r,sub,'extra') for r in groups]
            feasible+=fits(m,'main') and fits(e,'extra')
            unchanged+=sum(m)+sum(e)==0
            for k,v in [('main',sum(m)),('extra',sum(e)),('with_extra',sum(m))]:
                if k=='with_extra' and not fits(e,'extra'):
                    continue
                if minima[k] is None or v<minima[k]:
                    minima[k]=v
    return dict(total=total,eligible=eligible,feasible=feasible,unchanged=unchanged,minimum=minima)


def calculate():
    notes=read(OUT/'grounds.json')
    groups={name:score(read(OUT/(name+'.json')),notes[name],read(OUT/(name+'_statistics.json'))['gate'])
            for name in PERIODS}
    limits={name:bounds([g]) for name,g in groups.items()}
    limits['both']=bounds(list(groups.values()))
    return dict(groups=groups,limits=limits)

def report(stats):
    def table(head,items):
        def line(row):
            return '| '+' | '.join('无解' if v is None else str(v) for v in row)+' |'
        return '\n'.join([line(head),line(['---']*len(head)),*map(line,items)])
    limits=[]
    samples=[]
    categories=[]
    screens=[]
    for n,g in stats['groups'].items():
        label=PERIODS[n]
        b=g['budget']
        limits.append([label,b['required'],b['correct_room'],b['risk_room'],b['main'],b['extra']])
        for k,o in g['results'].items():
            w=g['withheld'][k]
            samples.append([label,RULES[k],w['safe'],w['main'],w['extra'],o['correct'],o['fp'],o['strict'],
                         o['missed'],o['extra_strict'],o['extra_missed'],o['unknown_kept']])
        for k,w in g['reasons'].items():
            categories.append([label,REASONS[k],w['safe'],w['main'],w['extra'],w['kept']])
    for n,t in stats['limits'].items():
        cost=t['minimum']
        screens.append([PERIODS.get(n,'两批同一选择'),t['total'],t['eligible'],t['feasible'],t['unchanged'],
                       cost['main'],cost['extra'],cost['with_extra']])
    lines=['# 如果材料不够就暂停判假',
        '**减少一次真判假和多答对一道题有区别。** 暂停时，把 X 的反驳改为不足，原来就没答对的真例仍得零分。'
        '撤下已经命中的反例会多漏一条。捡回一个正确答案，需要补到支持依据并作出正确判断。'
        '本页按[事后方案](PAUSE_PLAN.md)回放原预测，用原有计数要求检查这一种操作的可行性。'
        '不重跑模型，也不把任何一行当作新的参赛成绩。',
        '## 允许的变化有多大',
        '两批都从 332/400 开始，主组下限均为 321。主组、额外组各有 200 反例，各自未检出最多 30。'
        '下表的主组可损失数取正确数和未检出两种余量中小的一个。如果还要求相对 X 本身不多漏，两个分组的可损失数都变成 0。',
        table(['记录年','至少要减少的真判假','正确数余量','未检出余量','主组最多损失','额外最多损失'],limits),
        '## 哪些暂停信号会伤到反例',
        '“减少误判”计原真判假改为不足。新增漏检分别列主组和额外反例组。'
        '后三项规则依赖单个 Agent 对原两段的阅读意见。'
        '“没有明确反证”也撤下材料偏支持的反驳。“假定日期吻合仍无反证”中，仅缺日期且倾向反驳的题可以保留原反驳。'
        '保留不足专指 120 条上游不足，不参加主组计分。其他五项风险各用 200 为分母。',
        table(['记录年','暂停条件','减少误判','主组新增漏检','额外组新增漏检','答对 /400','真判假','假判真','未检出',
               '额外假判真','额外未检出','保留不足'],samples),
        '即便只听取按需补查后不再反驳的信号，也仅能撤下 4、5 条真判假，分别还差 3、7 条。'
        '把 D 的支持当成否决理由会新增 48、61 条主组未检出。材料不足就暂停能撤下的真判假更多，但两批主组只剩 272、248 条正确。'
        '这些选择都只暂停反驳，全套替换材料后的判决另见[补查结果](RECHECK.md)。',
        '## 只对特定缺口暂停行不行',
        '假设能准确复现这次材料核读的主要缺口。下表对某一类全部暂停，每题只计最主要的一项。'
        '以数量口径为例，两批各少判错 11、7 个真例，但额外反例中各多漏 18、10 条，均超过 9 条的余量。',
        table(['记录年','仅暂停这一类','减少误判','主组新增漏检','额外组新增漏检','多保留原生不足'],categories),
        '遍历八类的全部子集，只对两段材料不足且原先判反驳的题操作。'
        '“真例满足”要求减少的误判数达到第一张表的要求。“计数全满足”另要求两组反例损失在各自余量以内。'
        '“不多漏”从真例满足的选择中再要求两个反例组都不增加未检出。末三列也都先满足真例线，再分别求最小值。'
        '最后一列还要求额外反例不超限。末行要求两批用同一方案，各自都达标。末行损失数只为显示代价而相加，不能拆借余量。',
        table(['适用范围','子集数','真例满足','计数全满足','不多漏','最少主组新增漏检','最少额外组新增漏检','额外过线时最少主组新增漏检'],screens),
        '早期批次单独看就已遇到限制。要至少撤下 12 条真判假，最少也要损失 19 条主组检出、14 条额外检出，'
        '分别超过 7、9 条的余量。两个最小值分别计算。近期能满足计数的 2 个组合也是看过答案才知道，不能推广。'
        '结论只约束按缺口整类暂停反驳的方式。对同一类题逐条找可区分的依据、补到新的记录、校对争议标签，仍可单独检验。',
        '[主报告](REPORT.md) · [原验收](NEWS.md) · [材料核读](SCOPE.md) · [各项计数](pause.json) · '
        '[回放](../../record_study/pause.py) · [独立计数](../../record_study/pause_check.py)']
    return ('\n\n'.join(lines)+'\n').encode('utf8')


def run(create):
    stats=calculate()
    value=save(OUT/'pause.json',stats,create)
    write(OUT/'PAUSE.md',report(stats),create)
    print('Replayed veto counts',value)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify'))
    run(cli.parse_args().mode=='create')
