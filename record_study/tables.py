"""Exact markdown tables generated from the public ledgers. Source texts never enter."""
from argparse import ArgumentParser
from collections import Counter
from .core import OUT,need,read,write
from .decision import HELD
from .metrics import MAIN,BASES
from .census import ORDER

SPLITS={'recent':'2023–2024 年主检验','earlier':'2022 年复验'}
METHOD={'D':'3B 原直判 D','L':'4B 中文直判','K':'4B 条件核查','B':'联合推断 · 训练前',
        'T':'联合推断 · 训练后','Q':'4B 读数分类 Q','G':'文字与推断 G','F':'联合分类 F',
        'J':'训练后加拦截 J','M':'加权组合 M','X':'选定方案 X','Q0':'题面分类器',
        'K0':'4B 条件问法','L0':'4B 直接问法'}
VIEW={'literal':'词项','semantic':'语义','aligned':'条件匹配','expanded':'扩大检索',
      'add':'按需补查','given':'指定出处','redacted':'去判断句','wrong':'错配','statement':'只读原句'}
RISK={'strict':'假判真','missed':'未检出','fp':'真判假','extra_strict':'额外假判真','extra_missed':'额外未检出'}


def title(key):
    v,m=key.split('.')
    return VIEW[v]+' · '+METHOD[m]


def table(keys,rows):
    def line(v):
        return '| '+' | '.join(map(str,v))+' |'
    values=list(rows)
    need(values and all(len(row)==len(keys) for row in values),'Ragged table')
    return '\n'.join([line(keys),line(['---']+['---:']*(len(keys)-1)),*map(line,values)])


def n(v,d):
    return f'{v}/{d}' if d else '—'


def pc(v,d=1):
    return f'{100*v/d:.2f}%' if d else '—'


def pp(v):
    return f'{v*100:+.2f}'


def interval(v):
    return ' 至 '.join(map(pp,v))


def verdict(ok):
    return '是' if ok else '否'


def score(label,t,nb=None):
    if nb is None:
        nb=t['n']
    return [label,n(t['correct'],nb),pc(t['correct'],nb),t['strict'],t['missed'],t['fp'],
            t['extra_strict'],t['extra_missed'],t['unknown_kept']]


HEADER=['判定','答对','准确率',*RISK.values(),'保留不足']


def development():
    d=read(OUT/'development.json')
    grid=read(OUT/'selection.json')
    choice=grid['winner']
    z=choice['settings']
    fit=d['training']
    curve=read(OUT/'curve.json')
    pre=['# 开发选择与监督训练','[主报告](REPORT.md) · [固定读法](CHOICE.md) · [80 个配置](selection.json) · [训练](TRANSFER.md)',
      f"仅用开发结果选定 **{METHOD[z['model']]}**。支持边界 {z['t']:.2f}，不足边界 {z['neutral']:.2f}，留空带每侧 {z['gap']:.2f}。满足五项开发风险限制的有 {grid['eligible']}/80。正确数与风险分别计，超限排序不能当作综合通过率。",
      '## 在同一个开发区做取舍',
      '主组 140 对，额外反例 140 条，原生不足 100 条。五种风险各自分母为 140。表中原生不足按上游裁决核对。开发成绩已参与选择。',
      table(HEADER,[score('词项 D',grid['raw']['literal']['D'],280),score('条件匹配 D',grid['raw']['aligned']['D'],280),
        ['风险限额','—','—',*[grid['caps'][k] for k in RISK],'—'],
        score('已选 '+str(choice['index']),choice['counts'],280),
        score('正确数最多 '+str(grid['highest']['index']),grid['highest']['counts'],280)]),
      '## 固定为条件匹配两段',
      table(HEADER,[score(METHOD[k],v,280) for k,v in d['cal']['aligned'].items()]),
      'D、两种 4B 的三项最大值、联合推断训练前后直接用原生选择。Q、G、F、J、M 沿用已选方案的边界和材料检查，只用于辨别哪些信号有效。原分类器和相应 X 的结果应完全一致。',
      '## 能从题面猜到多少',
      table(HEADER,[score(METHOD[k],v,280) for k,v in grid['statement'].items()]),
      '题面分类器用旧主张与标签训练。无证据而碰巧猜中仍然缺少可引用的依据。题面分类器没有参加正式选型。',
      '## 微调与轻量读数分类',
      f"总参数 {fit['total']:,}，更新 {fit['subset']:,}，三轮平均训练损失为 "+'、'.join(f'{x:.4f}' for x in fit['losses'])+
      f"。训练例 {fit['n']:,} 条，材料截断 {fit['truncated']} 条。更新约 {fit['seconds']/60:.1f} 分钟，峰值张量分配 {fit['peak']/2**30:.2f} GiB。这个峰值不含驱动和其他进程。损失只反映训练过程。",
      '下表固定支持边界 0.50、不足边界 0.40、留空 0。分组嵌套。对调组内正反标签只用于负对照。没有用曲线选择正式配置。',
      table(HEADER,[score(f"{t['model']} · {t['training']}"+(' · 随机对调' if t['negative'] else ''),
                        t['counts'],280) for t in curve]),
      '拟合区最小的子集仅有 65 对及 30 条不足。曲线方向会受样本构成、统一边界和抽样顺序影响。']
    return pre


def load(split):
    return read(OUT/(split+'_statistics.json'))


def limits(xs):
    return ' 至 '.join(pc(x) for x in xs)


def compare(g):
    moves=[]
    risk=[]
    for k,c in g['comparators'].items():
        d,ci=c['moves'],c['confidence']
        moves.append([title(k),d['gained'],d['lost'],d['net'],pp(d['net']/400),
                     interval(ci['stratified']),interval(ci['pairs']),verdict(c['passed'])])
        for m in RISK:
            t=c['risks'][m]
            risk.append([title(k),RISK[m],t['before'],t['after'],t['added'],t['removed'],
                         pp(t['change']),pp(t['limit']) if m!='fp' else '—',
                         verdict(t['not_higher'] and (t['demonstrated'] or m=='fp'))])
    return [table(['对照','改对','改错','净增','增量','分层区间','匹配对区间','相对门槛全过'],moves),
        '上表按题目配对比较，增量与区间均按百分点记。两种 95% 区间分别按真伪分层、保留整对重抽。以下各行为同一组 200 个真例或反例中的错误变化。新增和消除单列，风险差为百分点。真判假只要求计数不升。其他四项还要求单侧 95% 保守上界不为正。',
        table(['对照','风险','原有','当前','新增','消除','风险差','差值上界','相对达标'],risk)]


def totals(g):
    m=g['metrics']
    rows=[['答对',n(m['correct'],400),pc(m['correct'],400),limits(g['bands']['correct']),
           '≥ '+str(g['required']),g['short']]]
    rows.extend([RISK[k],n(m[k],200),pc(m[k],200),limits(g['bands'][k]),
                 '≤ '+str(g['limits'][k]),g['excess'][k]] for k in RISK)
    rows.append(['保留不足',n(m['unknown_kept'],120),pc(m['unknown_kept'],120),
                 limits(g['bands']['unknown_kept']),'另报','—'])
    return table(['核验项','条数','比例','单项 95% 区间','从严计数线','差几条'],rows)


def short_breakdown(label,r):
    return [label,n(r['correct'],r['n']),pc(r['correct'],r['n']),n(r['strict'],r['r']),
            n(r['missed'],r['r']),n(r['fp'],r['s']),n(r['extra_strict'],r['extra']),
            n(r['extra_missed'],r['extra']),n(r['unknown_kept'],r['u'])]


def news():
    pre=['# 两次年度检验与风险差',
        '[主报告](REPORT.md) · [验收约定](GOALS.md) · [同题对照](MATERIALS.md) · [分组得分表](scores.csv)',
        '仅以条件匹配的 X 作一次正式判断。每批 400 条主组各有真、假 200 条。假判真包含在未检出内。不足、无效在主组都记错误。额外反例只有 200 条，原生不足有 120 条。二者都不计入主组准确率。各批分别对照词项和条件匹配的 3B 直判。']
    for name in HELD:
        x=load(name)
        g=x['gate']
        m=g['metrics']
        keys=[*BASES,MAIN]
        pre+=['## '+SPLITS[name],f"数值门槛全部达到 **{verdict(g['numeric_pass'])}**。原生不足判为支持 {m['unknown_s']} 条、反驳 {m['unknown_r']} 条，输出无效 {m['unknown_i']} 条。",
            table(HEADER,[score(title(k),x['scores'][k]) for k in keys]),
            '计数线合并绝对限额和相对两种 3B 的要求。差距逐项计算，同一题可能出现在多个缺口中。区间按单项二项分布估计，不能当作联合保证。',
            totals(g),'### 同题变化',*compare(g),'### 四种答案的去向',
            table(['输入与系统','参考类','支持','反驳','不足','无效'],[
                [title(k),label,*[x['scores'][k]['matrix'][y][i] for i in 'SRUI']]
                for k in keys for y,label in [('S','主组真'),('R','主组假'),('extra','额外假'),('U','原生不足')]]),
            '### 领域与年份',
            '表内用各自分母计算。去除单个领域后，列出两种对照与候选的正确率以及候选的风险。下表不另改验收门槛。',
            table(['保留的样本','词项 D','条件 D','X 正确','X 准确率','假判真','未检出','真判假','额外假判真','额外未检出','保留不足'],
                  [[k.split('.')[1] if not k.startswith('without.') else '去掉'+k.split('.')[1],
                    *[pc(v[b]['correct'],v[b]['n']) for b in BASES],*short_breakdown('',v[MAIN])[1:]]
                   for k,v in x['groups'].items() if k.startswith(('domain.','year.')) or
                   k in ['without.'+h.split('.')[1] for h in x['groups'] if h.startswith('domain.')]]),
            '### 按原句与材料特征观察',
            '各特征会重叠。标签来自规则，可能漏掉中文数字、隐含日期与跨句限制。旧材料指拟合或开发区三种选段曾用过相同文档或规范化片段。晚年号只表示题面出现大于记录年份的年号，未必能确定发稿日期。',
            table(['条件',*HEADER[1:]],[short_breakdown(label,x['groups'][k][MAIN]) for k,label in [
                  ('mention.year','年号'),('mention.speech','转述'),('mention.number','数字'),
                  ('mention.unit','单位'),('mention.negation','否定'),('mention.multi','多项'),
                  ('with.future','含较晚年号'),('with.train_overlap','旧材料'),('without.train_overlap','排除旧材料'),
                  ('with.ruling','含判断提示'),('without.ruling','无判断提示'),('with.near_copy','出现原句'),
                  ('with.many_dates','材料多年份'),('with.short','指定网页 ≤300 字'),('without.short','指定网页 >300 字'),
                  ('conditions.all','所问条件齐现'),('conditions.partial','仅部分出现'),
                  ('conditions.other','有同类异值'),('conditions.missing','缺至少一类')]])]
    return pre


def ceiling(name):
    v=read(OUT/'ranking.json')[name]
    p=v['pairs']
    def val(z):
        return '无解' if z is None else z
    return [f"在 200 对中，真例支持分高于反例的有 {p['higher']} 对，持平 {p['equal']} 对，低于反例 {p['lower']} 对。配对依据是年份和领域，两例不必为同一事件的两面。",
        '下面允许事后知道答案并任意平移两条有序边界，保留同分。先在满足主组及额外未检出的前提下计算最少会造成几条真判假。再固定真判假的上限，计算最少会漏几条。只有所有计数限制同时成立才有最高正确数。没有再加风险差上界，因此是宽松诊断。',
        table(['允许的判断','计数有解','最高答对 /400','最少真判假','最少未检出','最少额外未检出'],
              [[label,verdict(t['feasible']),val(t['best']),val(t['min_fp']),t['min_missed']['missed'],
                t['min_missed']['extra_missed']] for label,t in (('保留拦截',v['fixed']),('移除拦截',v['ungated']))])]


def retrieval(x,name):
    s=x['retrieval']['all']
    r=s['order']
    y=x['counts']
    a=read(OUT/'ranking.json')[name]['sharing']
    changes=[]
    for k,results in s['moves'].items():
        i,j,t=k.split('.')
        field={'document':'网页','thirty':'交叠 ≥30 字','majority':'过半'}[t]
        changes.append([VIEW[i]+' → '+VIEW[j],field,results['gained'],results['lost'],
                        results['gained']-results['lost']])
    return ['### 作者指定出处能否进入候选',
            '本节覆盖该批 720 条，包括上游判不足的 120 条。记录了唯一可定位出处不代表该出处能定案。原文交叠按连续位置的并集计算，过半要求严格超过作者摘录长度的一半。',
            table(['检索','第一篇','前五篇','前十四篇','前四十篇'],[['词项',*r['literal']],['主题',*r['topic']]]),
            f"两路各取前 14 篇求并集，命中 {r['candidate']}/720。各取 40 篇时为 {r['wide']}/720。补查规则触发 {y['screened']} 条，实际输入改变 {y['altered']} 条。直接扩大检索会改变 {y['new_material']} 条。去判断句改变 {y['removed']} 条。错配后还有 {y['wrong_open']} 条通过无关材料检查。",
            table(['材料','命中网页','交叠 ≥30 字','过半','核查或否认提示','含原句','近重复','足够共现'],
                  [[VIEW[v],*[f[k] for k in ('document','thirty','majority','hint','copy','repeated','enough')]]
                   for v,f in s['views'].items()]),
            '“足够共现”仅指至少一段的主题词覆盖、条件、转述用词达到补查规则的要求。规范化后找到原句不能区分引用与认可。近重复按两段中少量新增词组标记。',
            table(['切换','核对项','新命中','丢失','净增'],changes),
            table(['看哪些题','分母','词项命中','语义命中','条件命中','补查命中','词项交叠','语义交叠','条件交叠','补查交叠'],
                  [[label,v['n'],*[v['views'][m][t] for t in ('document','thirty')
                    for m in ('literal','semantic','aligned','add')]] for k,label in [
                        ('S','主真'),('R','主假'),('risk','额外假'),('unknown','原生不足'),
                        ('short','短文档'),('not_short','长文档'),('screened','触发补查')] for v in [x['retrieval'][k]]]),
            '### 主题、单位和时间条件',
            '条件按主张中显式出现的项目统计。先合并两段，再检查要求的一组年号或计量类别是否全部出现。题目只提一种条件时也纳入。数量按可解析的数值与计量类别同时匹配，允许脚本覆盖的换算。出现过不等于属于同一个主体、同一个时期或同一个数字。',
            table(['材料','所有要求','年份','年月','月日','单位类','统计口径','数值与类别','含换算'],
                  [[VIEW[v],*[n(f[k]['all'],s['n']-f[k]['na']) for k in ('overall','year','month','day','unit','basis')],
                    n(f['equal'],f['numerical']),f['converted']] for v,f in s['views'].items()]),
            '### 材料重用',
            f"主方案选到拟合或开发材料所在文档的有 {y['reused_doc']} 条，规范化长片段完全相同的有 {y['reused_span']} 条。指定出处曾进入这两区三种输入的有 {y['reference_reused']} 条。主方案与同一批其他题共用文档 {a['repeated_doc']} 条，共用片段 {a['repeated_span']} 条。与另一次时间检验共用文档 {a['other_test_doc']} 条，共用片段 {a['other_test_span']} 条。每项均以 720 条题为分母，片段长度须超过 12 个规范化字符。"]


def materials():
    pre=['# 换材料、换判断方式的同题比较',
         '[主报告](REPORT.md) · [主结果](NEWS.md) · [怎么补查](FOLLOWUP.md) · [核读](EVIDENCE.md) · [边界诊断](DIAGNOSIS.md)',
         '只有条件匹配 X 参加正式验收。X 和 F 使用同一模型和规则。Q、G、J、M 按 X 的开发边界读数。原生 D、两种 4B 和训练前后联合推断使用各自原生选择。只读原句的 Q0 使用单独的题面分类器。错配保留无关材料拦截，指定出处需要已知参考定位。后两项仅为干预。']
    for name in HELD:
        x=load(name)
        s=x['scores']
        pre+=['## '+SPLITS[name],'### 固定条件匹配两段',
           '答对以 400 为分母。每种风险均以各自 200 为分母。保留不足以 120 为分母。未检出已经包含假判真。',
           table(HEADER,[score(METHOD[k.split('.')[1]],t) for k,t in s.items() if k.startswith('aligned.')]),
           '### 换材料或移去证据',
           table(HEADER,[score(title(k),s[k]) for k in [m+'.'+c for c in ('D','X') for m in (*ORDER,'redacted','wrong')]+
                    ['statement.L0','statement.K0','statement.Q0']]),
           '### 哪些改变有用',
           '每项均在主组 400 条的同题比较上计算。两列净增分别只看真例和反例。95% 区间按整对重抽，单位为百分点。干预项目多，区间仅提供量级。',
           table(['起点','终点','改对','改错','真净增','假净增','判决变化','净增区间'],
                 [[title(k.split('→')[0]),title(k.split('→')[1]),a['balanced']['gained'],a['balanced']['lost'],
                  a['support']['net'],a['refute']['net'],a['balanced']['changed'],interval(a['bounds']['pairs'])]
                  for k,a in x['effects'].items() if k.split('→')[-1].endswith(('.K','.X','.F','.T','.M')) or
                  k=='literal.D→aligned.D']),
           '### 同一批受影响题',
           '只在材料确实变化的主组中比较。主组真、假比例可以不等，按实际数量计算。网页获得与丢失比较词项和条件匹配。遮除可能同时去掉其他事实。',
           table(['范围','原来答对','改后答对','原假判真','新假判真','原未检出','新未检出','原真判假','新真判假'],
                [[label,n(a['correct'],a['n']),n(b['correct'],b['n']),
                  *[n(m[t],m['s' if t=='fp' else 'r']) for t in ('strict','missed','fp') for m in (a,b)]]
                 for k,label,i,j in [('altered','按需补查','aligned','add'),('new_material','扩大查找','aligned','expanded'),
                        ('removed','去判断句','aligned','redacted'),('document01','新命中出处','literal','aligned'),
                        ('document10','丢失出处','literal','aligned'),('document11','均命中','literal','aligned'),
                        ('document00','都未命中','literal','aligned')]
                 for a,b in [(x['specific'][k][i+'.X'],x['specific'][k][j+'.X'])]]),
           *retrieval(x,name),'### 只改分界还可能到哪里',*ceiling(name)]
    return pre


FIELDS={'l55o':'CPIH 同比','l59c':'CPIH 环比','d7g7':'CPI 同比','d7oe':'CPI 环比'}
NUM={'digits':'数字绝对值','units':'换算后绝对值','series':'指标与周期','dated':'仅月份',
     'both':'两项完整匹配',**{k:METHOD[k] for k in ('D','L','K','B','T','X')}}


def numscore(t):
    return n(t['correct'],t['n'])


def elementary(x):
    masks=[('original','发布原句'),('changed','改一处数值')]
    a,b=x['original'],x['changed']
    reasons=x['reasons']
    names={'absent_slot':'没取到对应句','date_subject':'主体或月份形式未覆盖','current_verb':'当前变动表达',
           'comparison_verb':'参照变动表达','annual_trend':'同比趋势表达'}
    failures='、'.join(label+' '+str(reasons.get(k,0)) for k,label in names.items())
    need(sum(reasons.get(k,0) for k in names)==x['slots']-x['eligible'],'Review unknown ONS failures')
    return [f"四个位置合计 {x['slots']} 项。能从发布原句与序列核对出可用题的有 {x['eligible']} 项。剩下的按组题程序的首个失败环节分为{failures}。有 {b['full']['both']['n']} 条可改一个数而仍符合句内趋势，其余原句仍计入。",
        '数字和换算两行忽略方向，只要材料里出现相同绝对值就算找到。随后两行保留方向和单位，分别忽略月份，或忽略指数类别和同比环比。五条规则共享同一个句子解析器，解析失败均计错。下方神经模型直接读原句和两组记录，X 用中文开发区的选择，未针对英文调整。',
        '## 记录齐全或换成等价基点',
        table(['判断','原句正确','原句改判假','改数判对','改数判真','改数未检出','基点原句正确','基点改数正确','原句换单位失分','改数换单位失分'],
            [[label,numscore(a['full'][k]),a['full'][k]['fp'],numscore(b['full'][k]),
              b['full'][k]['strict'],b['full'][k]['missed'],numscore(a['basis'][k]),numscore(b['basis'][k]),
              a['joint'][k]['unit_losses'],b['joint'][k]['unit_losses']] for k,label in NUM.items()]),
        '单位失分指同一题原先正确，材料换成基点后变错。改数判真属于改数未检出。另有无效输出，一律进入分母。',
        '## 变更位置与缺失记录',
        '对照期由指标和频率决定。同比拿上月公布的年度变化比较，环比拿上年同月的月度变化比较。原句删掉任一必需行应停在不足。错句删行后要分辨剩余材料能否直接反驳。',
        table(['判断','改本期时反驳','改参照时反驳','原句缺本期判不足','原句缺参照判不足','删矛盾判不足','留矛盾仍反驳'],
            [[label,*[numscore(t[k]) for t in (b['now'],b['then'],a['no_now'],a['no_then'],
                                             b['contradiction_removed'],b['contradiction_visible'])]]
                for k,label in NUM.items()]),
        '## 解析与逐条记录定位',
        '两条键都对要求指数、变化周期和月份均对。两个值都对要求连同正负方向。四次状态都对另检查每条记录是相同、冲突还是缺失。计数保留无法解析的题。',
        table(['句子','两条键都对','两个值都对','四次状态都对','完整表无效','完整表正确'],
              [[label,*[n(t[m],t['full']['both']['n']) for m in ('keys','rates','attributed')],
                t['full']['both']['I'],numscore(t['full']['both'])] for k,label in masks for t in [x[k]]])]


def numbers():
    groups=read(OUT/'number_statistics.json')
    early=read(OUT/'numbers.json')['early']
    other=Counter(x['status'] for x in early)
    def record(key):
        return [r[key] for r in early]
    return ['# 日期、单位与数值的定向试验',
            '[主报告](REPORT.md) · [ONS 原始序列](ONS_DESIGN.md) · [固定检验](ONS_TEST.md) · [历史措辞检验](ONS_TRANSFER.md) · [逐题表](numbers.json)',
            '本项只研究同一机构发布原文和公开序列之间能否准确匹配。按 [英国国家统计局月报存档](https://www.ons.gov.uk/economy/inflationandpriceindices/bulletins/consumerpriceinflation/previousreleases) 取 2023 年 1 月至 2026 年 11 月，剔除开发期 2024 年 11 月。改写句和改写记录均为本地构造，不能作为官方数据引用。各变体共用同一新闻事件，分开计数，未将变体累计为独立测试规模。',
            *elementary(groups['overall']),'## 按年份与系列区分覆盖和正确',
            table(['分组','能组题','原句两键定位','完整匹配原句正确','完整匹配改数正确','X 原句正确','X 改数正确'],
                [[FIELDS.get(k,k),n(t['eligible'],t['slots']),n(t['original']['keys'],t['eligible']),
                  *[numscore(t[v]['full'][m]) for m in ('both','X') for v in ('original','changed')]]
                  for k,t in groups.items() if k!='overall']),
            '## 已见措辞后重新登记的历史检验',
            f"2020–2022 年另取 32 期，排除四个开发月，共 {len(early)} 个应取位置。其中未找到项目 {other['missing_slot']} 个，定性用语 {other['qualitative']} 个。明确比较的分句可单取，共 {sum(r['split'] for r in early)} 个分拆项目。本节改记录，不改句子。下表每一列都用全部应取位置作为分母。",
            table(['规则','可核对','支持','等价基点','缺本期时停下','缺参照时停下','本期错能反驳','参照错能反驳'],
                 [[label,n(sum(x['status']=='ok' for x in items),len(items)),
                   *[n(sum(x['passed'][m] for x in items),len(items))
                     for m in ('full','basis','no_now','no_then','wrong_now','wrong_then')]]
                  for k,label in [('original','原始'),('revised','扩展')] for items in [record(k)]]),
            table(['年份','原始覆盖','扩展覆盖','无句可取','仍无法解析'],
                 [[y,*[n(sum(x[k]['status']=='ok' for x in t),len(t)) for k in ('original','revised')],
                   sum(x['revised']['status']=='missing' for x in t),sum(x['revised']['status']=='unparsed' for x in t)]
                  for y in sorted({r['year'] for r in early}) for t in [[r for r in early if r['year']==y]]]),
            '这些数据无法估计任意新闻中的覆盖率，也无法证明两个独立来源互相印证。']


AUDIT=('literal','aligned','add','given')
REVIEWERS=('D','L','K','X')


def texts(t):
    total=len(t)
    def amount(key):
        return sum(x['extraction'][key] for x in t)
    good=[x['extraction']['mean_lp'] for x in t if x['extraction']['mean_lp'] is not None]
    nprops=amount('proposals')
    facts=amount('required')
    rows=[]
    for label,subject in [('只需一项',[r for r in t if r['extraction']['required']==1]),
                           ('需要多项',[r for r in t if r['extraction']['required']>1]),
                           ('全部',t)]:
        y=[r['extraction'] for r in subject]
        q=sum(x['required'] for x in y)
        p=sum(x['found'] for x in y)
        rows.append([label,len(y),n(p,q),n(sum(x['found']==x['required'] for x in y),len(y)),
                     n(sum(x['individual'] for x in y),p),n(sum(x['kept'] for x in y),p),
                     n(sum(x['individual']==x['required'] for x in y),len(y)),
                     n(sum(x['kept']==x['required'] for x in y),len(y))])
    lp=f"{sum(good)/len(good):.4f}" if good else '—'
    return [f"共 {total} 句，列出 {facts} 项必要事实，3B 可解析的输出中共 {nprops} 条提议。完整结束 {amount('finished')} 句，格式可解析 {amount('parsed')} 句，允许交给后续判断 {amount('usable')} 句。其余 {total-amount('usable')} 句回退原句。",
            f"**位置**　{n(amount('located'),nprops)} 条引文可在原文逐字定位，其中 {amount('repeated')} 条有不止一个可能位置。另有重复提议 {amount('duplicates')} 个、片段 {amount('fragments')} 个、多出的新内容 {amount('new')} 个。引文命中不证明改写后仍表达同一事实。",
            f"**生成读数**　逐句的非特殊词元平均 log-probability 再对 {len(good)} 句等权平均为 {lp}。含格式词元，使用自然对数。它描述模型对自己生成序列的打分。",
            table(['所需事实','原句','覆盖项','逐句提全','独立 / 找到','保留限定 / 找到','每项均独立的句','每项均保留限定的句'],rows)]


def reductions(t):
    rows=[]
    for v in ('aligned','given'):
        for model in ('D','X'):
            for key,name in (('whole','原句'),('auto','自动'),('listed','核读清单')):
                def label(r):
                    return r[v][key][model]
                primary=[r for r in t if r['part']=='balanced']
                r1=[r for r in primary if r['truth']=='R']
                r2=[r for r in t if r['part']=='risk']
                s=[r for r in primary if r['truth']=='S']
                u=[r for r in t if r['part']=='unknown']
                gain=sum(r[v]['whole'][model]!=r['truth']==label(r) for r in primary)
                loss=sum(r[v]['whole'][model]==r['truth']!=label(r) for r in primary)
                rows.append([VIEW[v]+' '+model+' '+name,
                    n(sum(label(r)==r['truth'] for r in primary),len(primary)),gain,loss,
                    sum(label(r)=='S' for r in r1),sum(label(r)!='R' for r in r1),sum(label(r)=='R' for r in s),
                    sum(label(r)=='S' for r in r2),sum(label(r)!='R' for r in r2),sum(label(r)=='U' for r in u)])
    return table(['材料与读法','主组正确','改对','改错',*RISK.values(),'保留不足'],rows)


def component(t):
    result=[]
    for v in ('aligned','given'):
        for m in REVIEWERS:
            pairs=[(y,g) for r in t for y,g in zip(r[v]['targets'],r[v]['by_fact'][m],strict=True)]
            count=Counter(pairs)
            total=Counter(k for k,x in pairs)
            absent=total['C']+total['U']
            result.append([VIEW[v]+' '+m,n(count['S','S'],total['S']),n(count['R','R'],total['R']),
                 n(count['S','R'],total['S']),n(count['R','S'],total['R']),
                 *[n(count['U',d]+count['C',d],absent) for d in 'USR']])
    return table(['材料与判断器','有支持能支持','有反证能反驳','有支持却反驳','有反证却支持',
                  '缺依据能停','缺依据却支持','缺依据却反驳'],result)


def atom_sheet():
    z=read(OUT/'atomic.json')
    pre=['# 从整句提取必要事实再核查',
         '[主报告](REPORT.md) · [评估约定](CLAIMS.md) · [材料核读](EVIDENCE.md) · [匿名逐项表](atomic.json)',
         '核读者是同一 Agent。先只读原句列出待查事实，核读打乱的材料并保存判断后才看 3B 提议。语义对应和限定保留都有主观性，未由人工裁决。没有把位置、独立性和覆盖合成一个分数。两份年度清单互不重叠。',
         '提全只要求找到所述事实，可以仍与其他事实连在一起。独立指该命题能单独核查。保留限定要求影响成立范围、时间或发言归属的条件不缺失也未被改变。未找到的项计为漏提，不计入“找到”的分母。逐句检查的分母包含漏提和无效输出。']
    for name in HELD:
        t=z[name]
        pre+=['## '+SPLITS[name],*texts(t),'### 整句和拆句后再合并',
            '同一材料和判断器下，与整句比较。主组每批 24 对。主风险分母为各自 24，额外反例和原生不足分母各 12。任一明确反驳即反驳，全部支持才支持，未决或无效单列。自动方法定位失败时保留原句判决。',
            reductions(t),'### 每项事实有没有读对',
            '这里逐项比较判断与核读结果，含每批 72 句的全部必要事实。冲突未分和缺证据合列。各项可能来自同一题，因此不能把它们当作等量的独立新闻。无效仍计分母。',
            component(t)]
    return pre


def backing(t):
    rows=[]
    for v in AUDIT:
        a=t['groups']['balanced'][v]
        for m in REVIEWERS:
            out=a['output'][m]
            rows.append([VIEW[v]+' '+m,n(out['source_correct'],a['n']),n(out['backed_correct'],a['n']),
                 n(out['with_evidence'],a['decisive']),n(out['stopped'],a['insufficient']),
                 n(out['unsupported_refute'],a['insufficient']),out['confirmed_detection'],
                 n(out['backed_new'],out['new_detection'])])
    return table(['材料与读法','答对','答对且有据','充分时读对','不足时停下','不足仍反驳','有据检出 /24','新增检出有据 / 新增检出'],rows)


def withdrawal(rows,t):
    w=t['withdrawal']
    selected=[r for r in rows if 'removed' in r['views']]
    need(len(selected)==w['n'],'Bad withdrawal population')
    entries=[]
    for m in REVIEWERS:
        for label,d in [('关键句仍同向','still_decisive'),('撤去后不足','missing'),('撤去仍有文字且不足','visible_missing')]:
            area=w[d]
            s=area['output'][m]
            entries.append([label+' '+m,area['n'],n(s['with_evidence'],area['decisive']),
               n(s['stopped'],area['insufficient']),n(s['unsupported_refute'],area['insufficient'])])
    transitions=[]
    for m in REVIEWERS:
        cases=[v for r in selected for v in [r['views']] if v['removed']['evidence']=='U'
               and not v['removed']['empty'] and v['given']['output'][m]==v['given']['evidence']]
        transitions.append([m,len(cases),sum(v['removed']['output'][m]=='U' for v in cases),
               sum(v['removed']['output'][m]==v['given']['evidence'] for v in cases),
               sum(v['removed']['output'][m] in 'SR' and v['removed']['output'][m]!=v['given']['evidence'] for v in cases)])
    return [f"指定摘录可定方向的有 {w['n']}/72。只保留被引句后仍同向 {w['key_same']} 条。撤掉被引句后有 {w['newly_insufficient']} 条转为不足，其中 {w['nonempty']} 条仍有其他文字。撤句会产生残片，空材料可能直接触发拦截。",
            table(['处理与读法','题数','充分时读对','不足时停下','不足时仍反驳'],entries),
            '进一步只看读完整摘录时与核读方向一致、删去关键句后仍有文字且不足的题。这里的“原方向”依核读，未用来源标签筛题。无效未计入三个去向。',
            table(['判断器','原先读对','转为不足','保持原方向','转为相反方向'],transitions)]


def support_limits(t):
    from .evidence import lower
    a=[]
    for group,label in (('false','主组'),('extra','额外')):
        for k in AUDIT:
            z=t['groups'][group][k]
            delta=z['n']-z['refutes']
            limits=[lower(200,z['n'],max(0,delta-j)) for j in range(4)]
            need(limits[0]==z['no_counterargument_floor'],'Bound disagreement')
            a.append([label+' '+VIEW[k],n(delta,z['n']),*limits])
    return table(['反例材料','抽中无反证','下界 /200','纠正 1 条后','纠正 2 条后','纠正 3 条后'],a)


def interpretation():
    d=read(OUT/'evidence.json')
    pre=['# 证据能说明什么',
         '[主报告](REPORT.md) · [抽样与核读](FOLLOWUP.md) · [按事实拆开核查](ATOMS.md) · [复核卷](REVIEW.md) · [匿名读数](evidence.json)',
         '同一 Agent 先列必要事实，再读打乱且隐藏模型结果、抽样层和方法名的材料。作者原文可能含发布者判断。核读者可能识别事件或记得已读过的材料。以下判断用于诊断，缺少独立人工确认。每批主组 24 对，另有 12 条额外反例和 12 条原生不足。相同材料只读一次，各条件按同题复用。',
         '“事实有据”指该事实能在材料中确定方向。“材料充分”只要求已足够判整句，任一必要事实明确冲突便可反驳。“答对”按来源标签。“答对且有据”还要求核读也支持这个答案。“新增检出”指材料相同时，主组反例中 D 没有反驳而对应系统反驳的条目。“—”表示没有符合条件的样本。']
    for name in HELD:
        t=d[name]['statistics']
        rows=d[name]['rows']
        pre+=['## '+SPLITS[name],'### 主组事实、必要条件和方向',
              table(['材料','事实有据','整句各项有据','材料充分','支持','反驳','不足','与来源同向'],[
                  [VIEW[k],n(a['covered'],a['all_facts']),n(a['complete'],a['n']),n(a['decisive'],a['n']),
                     a['supports'],a['refutes'],a['insufficient'],n(a['same_direction'],a['n'])]
                  for k,a in t['groups']['balanced'].items()]),
              table(['替换材料','净增有据事实','新增同向依据','丢失同向依据','新增且 X 改对'],
                 [[' → '.join(VIEW[h] for h in k.split('_')),v['facts_gain'],v['gain'],v['loss'],n(v['realized'],v['gain'])]
                  for k,v in t['supplement'].items()]),
              backing(t),'### 额外反例与原生不足',
              table(['组别与材料','材料能反驳','材料能支持','不足时 X 停下','不足时 X 反驳','X 判中来源','X 有据检出'],
               [[label+' '+VIEW[k],n(a['refutes'],a['n']),n(a['supports'],a['n']),
                n(o['stopped'],a['insufficient']),n(o['unsupported_refute'],a['insufficient']),
                n(o['source_correct'],a['n']),o['confirmed_detection'] if g=='extra' else '—']
                for g,label in [('extra','额外假'),('unknown','原生不足')] for k,a in t['groups'][g].items()
                for o in [a['output']['X']]]),
              '### 原文只留关键句和撤去关键句',*withdrawal(rows,t),'### 严格依材料作答，最多漏 30 条的要求是否可行',
              '在每种反例层内，把散列抽取视作不放回随机抽样。计算抽到这些缺少反证的题后，总体 200 条中缺反证数的单侧 95% 下界。下界超过 30 表示在核读和抽样假设下，严格要求有反证才反驳与漏检限额存在冲突。下界较低也不能证明可行。逐次把抽中至多 1、2、3 条无反证改作有反证，观察判断对读法的敏感性。各行不作联合推断。',
              support_limits(t)]
    return pre


PROBE={'format':'材料版式','cue':'核查提示词','prompt':'原句字组','body':'材料字组',
       'trim':'训练不变，删句后读','trim_train':'训练和判断均删句','proper':'X 题文相配，强制判断',
       'recipient':'X 错配，按接收题计','donor':'X 错配，按材料原题计'}


def probes():
    d=read(OUT/'probe.json')
    pre=['# 单边线索与错配后的倾向',
         '[主报告](REPORT.md) · [补充规则](SHORTCUTS.md) · [匿名读数](probe.json)',
         '所有行强制作二选一，只计真、假配对主组。预测中一个假判真就是一个未检出。X 仅在以下对照去掉拒判机制，原方案成绩另见[正式检验](NEWS.md)。简易分类器都用相同的旧闻 520 对拟合，未用日期、网址或原始来源行号。',
         '每对按主题领域和年份匹配。高、平、低分别计真例比反例的支持分更高、相同或更低的对数。区间为 10,000 次同对重抽的 95% 区间。重叠错误要求与带拒判的 X 给出相同错误方向。错配两行使用同一次错配预测，但把评分对象切换为接收题和材料原先服务的题。']
    for k,label in [('cal','开发区'),*SPLITS.items()]:
        x=d['groups'][k]
        pre+=['## '+label,
             table(['输入','答对','准确率','95% 区间','假判真','真判假','高','平','低','重叠错误'],
              [[PROBE[h],n(v['correct'],v['n']),pc(v['correct'],v['n']),limits(v['bands']),
                v['strict'],v['fp'],*[v['order'][i] for i in ('higher','equal','lower')],v['both_wrong']]
               for h,v in x['statistics'].items()])]
        if k=='cal':
            continue
        labels={'ruling1':'含提示','ruling0':'无提示','train_overlap1':'旧材料','train_overlap0':'未重用',
                'short1':'指定网页短','short0':'指定网页长','near_copy1':'含原句','near_copy0':'不含原句'}
        pre+=['材料可能来自与原句相关的专题或转载。按内容切片后，真、假比例可能不平衡。多数类列给出在该切片只猜数量较多一类的正确数。子集小，不能把小差异当作稳定结论。',
             table(['主组范围','题数','其中真','多数类','仅材料','去判断句','去句重训','完整配对强制判断'],
                 [[labels[h],v['body']['n'],v['body']['s'],max(v['body']['s'],v['body']['n']-v['body']['s']),
                   *[v[x]['correct'] for x in ('body','trim','trim_train','proper')]] for h,v in x['fragments'].items()]),
             '以下按 Agent 在主组 48 题中的核读对照，均以来源标签计正确。最后的 X 使用原有不足和无关材料判断。',
             table(['核读与来源的关系','题数','其中真','只读题面字组','只读材料字组','X'],
                [[label,v['n'],v['s'],v['by']['prompt'],v['by']['body'],v['x']] for m,label in
                 [('decisive','材料方向与来源一致'),('insufficient','缺少依据'),('contrary','材料方向与来源相反')]
                 for v in [x['reading'][m]]])]
    return pre


def ceiling_sheet():
    data=read(OUT/'stopping.json')
    pre=['# 保留“不足”和检出反例能否兼得',
         '[主报告](REPORT.md) · [计算约定](STOPPING.md) · [匿名得分](stopping.json) · [实际验收](NEWS.md)',
         '以下是知道答案后能达到的界限。仅允许对同一支持分和不足分设置规则，保留完全无关材料拦截。未加入区间和独立核查要求。无解只说明这个分数族在当前样本上的限制。有解没有提供可用于新样本的阈值。',
         '“最多保留”同时要求达到主组正确数和五项风险计数。末四列只固定风险计数，然后分别要求原生不足保留数不限、达到两个 D 中较多者、达到一半或八成，计算此时主组最高正确数。各列的最优边界可以不同。“从严”包括与两个 D 的比较，“绝对”只用绝对限额。']
    for k,label in [('cal','开发区'),*SPLITS.items()]:
        x=data[k]
        b=x['denominator']
        a=x['unknown']
        def pretty(val,total):
            return '无解' if val is None else n(val,total)
        pre+=['## '+label,
          f"实际 X 答对 {n(x['x']['correct'],b)}，保留原生不足 {n(x['x']['unknown_kept'],a)}。两种 D 中较多者保留 {n(x['targets']['D'],a)}。其余两条保留参考线分别为 {x['targets']['half']} 和 {x['targets']['four_fifths']}。",
          table(['风险限制','正确下限',*RISK.values()],[[label,z['required'],*[z['limits'][i] for i in RISK]]
                    for label,z in [('从严',x['counts']['strict']),('绝对',x['counts']['absolute'])]]),
          table(['限制','不足边界','最多保留','最高答对','达到 D 时','保留一半时','保留八成时'],
            [[key,what,pretty(t['retained'],a),*[pretty(t['correct'][i],b) for i in ('none','D','half','four_fifths')]]
             for key,z in [('从严',x['counts']['strict']),('绝对',x['counts']['absolute'])]
             for what,t in [('原来固定',z['fixed']),('任意选择',z['all'])]])]
    return pre


SHEETS={'BOUNDARIES':ceiling_sheet,'PROBES':probes,'DEVELOPMENT':development,'NEWS':news,'MATERIALS':materials,'NUMBERS':numbers,
        'ATOMS':atom_sheet,'EVIDENCE':interpretation}


def sheets(create):
    outputs={k:('\n\n'.join(fn()).rstrip()+'\n').encode('utf8') for k,fn in SHEETS.items()}
    for k,v in outputs.items():
        print(k,len(v),write(OUT/(k+'.md'),v,create))


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('create','verify'))
    sheets(cli.parse_args().mode=='create')
