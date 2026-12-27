"""Summarize the locked thresholds, paired comparisons and small reading checks."""
from argparse import ArgumentParser
from math import comb
from .effects import COHORTS, OUT, check, grid, interval, read


D={'literal.D':'词项 D','aligned.D':'原材料 D'}
NEG={'strict':'主组假判真','missed':'主组未检出','extra_strict':'额外假判真','extra_missed':'额外未检出'}
X='aligned.X'


def equality(a,b):
    """Conditional, two-sided equal-tail test for zero risk difference on matched data."""
    check(type(a) is type(b) is int and min(a,b)>=0,'Nonnegative counts only')
    n=a+b
    return min(1.,2*sum(comb(n,i) for i in range(min(a,b)+1))/2**n)


def delta(r):
    return f"{100*r['limit']:+.2f}"


def agreement(tags):
    return sum(n for k,n in tags.items() if k[0]==k[1])


def paired(news):
    rows=[]
    detail=[]
    for g,t in COHORTS.items():
        p=news[g]['primary']
        for k,method in {**D,X:'原方案 X'}.items():
            v=p['comparators'][k] if k!=X else news[g]['prior']
            b=v['confidence'] if k!=X else v['delta']
            risks=v['risks']
            rows.append([t+' · '+method,b['delta'],interval(b['stratified']),interval(b['pairs']),
                         *[delta(risks[z]) for z in NEG]])
            for z,label in {**NEG,'fp':'主组真判假'}.items():
                q=risks[z]
                a,c=q['added'],q['removed']
                check(q['n']==200 and q['after']-q['before']==a-c and
                      abs(q['change']-(a-c)/200)<1.e-8,'Risk counting')
                if k==X:
                    detail.append([t+' · '+label,q['before'],q['after'],a,c,q['after']-a,
                                   f"{100*q['change']:+.2f}",delta(q),f'{equality(a,c):.5f}'])
    return [grid(['Y 相对谁','多答对','分层增量 95%','整对增量 95%','主假判真上界','主未检出上界',
                  '额外假判真上界','额外未检出上界'],rows),
            '## 同题新增与消除',
            '一行只看一个风险。新增表示 X 没有此类错误、Y 有，消除则相反。共同表示两者都犯这一项错误。'
            '例如较晚主组假判真，X 原有 12 个，Y 消除 3 个又新增 6 个，因此剩下 15 个。'
            '较晚主组未检出净减 2 个，仍有 5 个新增，不能只看总数。',
            grid(['时段与错误','X','Y','新增','消除','共同','差值','上界','双侧 p'],detail),
            '最后一列是揭晓后为区分“不能排除上升”和“有证据上升”补算的精确 McNemar 检验。'
            '假设题间独立且两种方向翻转的机会相等，给定新增与消除之和，新增数服从成功概率二分之一的二项分布。'
            '把较小方向及其更极端结果的概率乘二，上限为 1。没有翻转记为 1。'
            '这是对零差值的双侧检验，不能证明风险相等。未校正多次比较，不参与验收。'
            '八项漏检比较均不足以单独证明风险确已上升或下降。真判假原要求为计数下降，另列的上界和双侧检验只帮助读数。']


def restrictions(gaps,limits):
    rows=[]
    hold=[]
    viable=[]
    for g,t in COHORTS.items():
        for k,label in [('gained','仅补查新增依据'),('readable','合读全部同向依据'),
                        ('relaxed','再假定时间能对齐')]:
            z=gaps[g][k]
            d=z['best']
            rows.append([t+' · '+label,d['correct'],d['fp'],*[d[m] for m in NEG],
                         '是' if z['both']['counts_possible'] else '否',
                         '是' if z['both']['numeric_possible'] else '否'])
        for k,label in [('evidence_A','原材料 A'),('evidence_J','合读 J'),('assume_J','合读且假定时间对齐')]:
            z=gaps[g][k]
            d=z['current']
            lo=z['both']['lower_with_risk']
            hold.append([t+' · '+label,d['correct'],200-d['missed'],200-d['extra_missed'],
                         z['base']['short']['correct'],z['base']['short']['missed'],z['base']['short']['extra_missed'],
                         lo['main'],lo['main_false'],lo['extra_false']])
    for g,t in {**COHORTS,'shared':'共用'}.items():
        for k,label in [('fixed','只动方向'),('free','三个都动')]:
            b=limits['limits'][g][k]['tests']
            for z,level in [('base','D'),('both','D 与 X')]:
                a,c=b[z]['counts'],b[z]['bounded']
                def num(x):
                    return f'{x:+d}' if x is not None else '无解'
                viable.append([t+' · '+label,level,num(a['fp_overrun']),num(a['room']['none']),
                    num(c['fp_overrun']),num(c['room']['none']),'是' if c['all_tests'] else '否'])
    return ['## 限定能纠正哪些错误',
            '先给一个极乐观的假设。Y 已答对的都不动。对符合各行条件且答错的全部改对。'
            '最后两列要求同时对照两套 D 与 X。这里只回答在相应条件下有没有机会达标。'
            '先找出错题需要知道答案，不能把修改表当作复核系统的成绩。',
            grid(['时段与可改范围','答对','真判假','主假判真','主未检出','额外假判真','额外未检出',
                  '计数能过','加区间能过'],rows),
            '## 反过来，若要求每次判对都能找到同向依据',
            '按照首次核读，只在有与题库同方向的依据时给正确答案，其余都判不足。'
            '此时原来判对但没有读出同向依据的题也会被扣分。'
            '允许假定日期对齐的行，只对核读时标明唯一缺口是时间的题放宽。'
            '这是假设已知题库答案的上限，依赖核读口径，不能当作材料蕴含性的客观上限。',
            grid(['时段与依据','主组可对','主组有反证','额外有反证','基础缺主组','其中缺反证','额外缺反证',
                  '再比 X 至少缺主组','其中反证','额外反证'],hold),
            '基础只按计数，含两种 D 和绝对要求，主组至少 321 答对，主组和额外反例分别至少 170 个反驳。'
            '最后三列再加 X 和配对漏检上界，各取相应的必要下限，不能解释为已经构造出一套同时过线的纠错方法。'
            '主组缺口已包含其中所需的反证，额外反例另计。',
            '## 保持分数不变，把所有分界都试过',
            '沿用 Y 的打分、可用性与同分规则，假设提前知道答案，分别只改两个方向界限，或连不足界限也改。'
            '共用要求两个时段使用同一切法。先满足四种漏检限制，列剩下的最小真判假超额。'
            '正值表示至少还多错几条真例，负值表示有余量。准确余量还须让真判假达标，再算答对数最多比要求多几条。'
            '未另外规定原生不足保留量，最后一列再加入准确率重抽条件。各列的最优切法可能不同。',
            grid(['作用范围','对照','超额 · 计数','准确余量','超额 · 加上界','准确余量','含重抽有解'],viable),
            '两批真实配对中，有 13、12 对的真例支持分低于反例，另有较晚 1 对至少一边不可用。'
            '统一界限不能让这些配对两边都正确。即使每组各找一套界限都可以过计数，两批统一仍过不了与 X 的计数要求。'
            '结论只针对这里规定的规则族。没有据此替换 Y 的分界。']


def repeats(initial,census,reserve,reference):
    out=[]
    for g,title in COHORTS.items():
        def add(name,d,tags,directions):
            check(sum(d[tags].values())==d['n']==sum(d[directions].values()),'Repeat sample')
            out.append([title+' · '+name,d['n'],agreement(d[directions]),agreement(d[tags])])
        add('初抽混入',initial[g]['repeat'],'tag','direction')
        for t in 'AJ':
            add('补足主组 '+t,census[g]['order']['repeat'][t],'tag','answer')
        for s,label in [('left','第一遍'),('right','第二遍')]:
            for t in 'AJ':
                add('其他组 '+label+' '+t,reserve[g]['repeat'][s][t],'category','direction')
        add('指定正文 H',reference[g]['repeat'],'tag','answer')
    return ['## 同一 Agent 再读完全相同的材料',
            '三种方向为支持、反驳和不足。细分类另区分不足的主要缺口。这些重复不进入主组分母。'
            '各行混入方式不同，分开计。没有把自洽性当作人与人之间的一致率。',
            grid(['时段与重复材料','重读数','方向相同','细分类相同'],out)]


def sensitivity(rows,override=False):
    chosen=[]
    for r in rows:
        verdict=r['keyed']['direction']
        if override and (r['group'],r['id'])==('early',405):
            check(verdict=='R','Check recorded deletion contrast')
            verdict='U'
        if verdict=='U' and r['placebo']['direction']==r['judgment']:
            chosen.append(r)
    baseline=[r for r in chosen if r['estimate']==r['judgment']]
    passed=sum(r['keyed']['prediction']=='U' and r['placebo']['prediction']==r['estimate']
               for r in baseline)
    return len(chosen),len(baseline),passed


def article():
    s=read('omissions')
    check(sensitivity(s)==(13,11,1) and sensitivity(s,True)==(14,12,1),'Withdrawal sensitivity')
    v={r['id']:r for r in read('reference')['late']['items']}
    check(v[75]['H']['tag']=='N' and v[75]['repeat']['tag']=='T' and
          v[169]['H']['tag']=='R','Reference sensitivity')
    d=read('boundary')
    return '\n\n'.join([
        '# 准确率差值、风险与核读稳定性',
        '[主要结果](REPORT.md) · [要求](GOALS.md) · [同题比较](news.json) · [理想纠错](GAP_PLAN.md) · '
        '[界限计划](BOUNDARY_PLAN.md) · [界限结果](boundary.json)',
        '## 主组准确率增量与四项漏检差上界',
        '主组分母各 400，反例各 200。多答对是条数。两个增量区间和四个风险差上界用百分点。'
        '准确率以 10,000 次重抽分别按真假分层和按同年同领域的一真一假整对计算，要求两者下限都大于零。'
        '两套 D 都参与验收。另单列与强对照 X 的比较。两期不合并。',
        '对反例逐题看错误的新增和消除。分别对新增率取单侧 97.5% 二项上界，对消除率取单侧 97.5% 二项下界。'
        '两者相减是风险差的保守单侧 95% 上界，要求不大于零。每项单算，未给跨指标的联合置信保证。',
        *paired(read('news')),*restrictions(read('gaps'),d),
        *repeats(read('readings'),read('census'),read('reserve'),read('reference')),
        '## 已知记录问题与不改动原件的复核',
        '- 较晚第 75 题，指定正文 H 的重复记录把一项统计量缺口标成只缺日期。若按所填理由统一，'
        '该组细分类相同从 30/36 变成 31/36。两次正式方向均为不足，36/36 不变。假定时间对齐的统计使用首次判断，未采用重复记录。\n'
        '- 较晚第 169 题，H 理由中的连续取胜应理解为连续未败，引用与反驳方向保留。\n'
        '- 较早第 405 题，撤关键句后把随后逐步关闭生产基地理解为否定当时已经停产。'
        '两个过程可能同时成立，谨慎读法可以选不足。原记录保留反驳。若只将这次复读视作不足，'
        '有差别的删句对从 13 增至 14，Y 原来同向的从 11 增至 12，相应两次都符合预期从 1/11 变为 1/12。'
        '不影响新闻准确率、模型预测、原标签或候选选择。[删句明细](omissions.json)',
    ])+'\n'


def render(create):
    p=OUT/'CHECKS.md'
    raw=article().encode('utf8')
    if create and not p.exists():
        with p.open('xb') as f:
            f.write(raw)
    check(p.read_bytes()==raw,'Mismatch in checks')
    print('Checks',len(raw),'bytes')


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=['create','verify'])
    render(cli.parse_args().mode=='create')
