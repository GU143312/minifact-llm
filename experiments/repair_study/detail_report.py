"""Rebuild numeric interventions and key-position diagnostics from the public rows."""
from argparse import ArgumentParser
from collections import Counter

from .effects import COHORTS, OUT, check, grid, read


METHODS={'D':'3B 直接核查','X':'原方案 X','Y':'本轮 Y','four_direct':'4B 核支持',
         'four_match':'4B 找反驳','nine_direct':'9B 核支持','nine_match':'9B 找反驳',
         'table':'定格式读表'}
VARIANTS={'original':'原文','convert':'等价换算','magnitude':'改增幅','unit':'错单位',
          'year':'错年','period':'错期间','entity':'换对象','delete_false':'缺反证',
          'delete_true':'缺支持','wrong_year':'只有异年'}
AXES={'year':'年份','period':'期间','entity':'指标'}
TRUTHS=dict(zip(VARIANTS,'SSRRRRRUUU',strict=True))


def paircheck(rows,key,first,second):
    ret=Counter()
    for r in rows:
        values=[]
        for mode in (first,second):
            w=r['cases'][mode]
            check(w['truth']==TRUTHS[mode],'Unexpected target for '+mode)
            values.append(w['pred'][key]==w['truth'])
        ret[tuple(values)]+=1
    return [ret[True,True],ret[True,False],ret[False,True],ret[False,False]]


def numeric(numbers,signal,swap,stats):
    check(len(numbers['items'])==len(signal['items'])==len(swap['items'])==114,'Monthly pairing')
    tab=numbers['table']['methods']
    ids=[[(r['id'],r['release']) for r in xs['items']] for xs in (numbers,signal,swap)]
    check(ids[0]==ids[1]==ids[2] and len(set(ids[0]))==114,'Pair order')
    check(all(set(x['cases'])==set(VARIANTS) for x in numbers['items']),'Conditions')
    results=[]
    units=[]
    stop=[]
    switched=[]
    for k,name in METHODS.items():
        c=tab[k]['conditions']
        for v in VARIANTS:
            counts=Counter(r['cases'][v]['truth']+r['cases'][v]['pred'][k] for r in numbers['items'])
            check(counts==c[v]['table'] and counts[TRUTHS[v]*2]==c[v]['correct']
                  and {p[0] for p in counts}=={TRUTHS[v]},'Treatment counts')
        results.append([name,*[c[v]['correct'] for v in VARIANTS],tab[k]['all']])
        units.append([name,*paircheck(numbers['items'],k,'convert','unit'),c['convert']['table'].get('SR',0),
                      c['convert']['table'].get('SU',0)])
        z=signal['verdicts'][k]
        full=paircheck(numbers['items'],k,'original','magnitude')[0]
        cut=paircheck(numbers['items'],k,'delete_true','delete_false')[0]
        a=Counter(''.join(r['cases'][v]['pred'][k] for v in
                 ('original','magnitude','delete_true','delete_false')) for r in numbers['items'])
        check([full,cut,a['SRUU']]==[z[t] for t in ('full','removed','both')],'Stop counts')
        stop.append([name,full,cut,a['SRUU'],sum(v for p,v in a.items() if p[2:]=='RR'),a['SRRR']])
        right=[]
        for ax in AXES:
            data=swap['summary'][ax]
            check(Counter(r['axes'][ax]['pred'][k] for r in swap['items'])==
                  data['full']['methods'][k]['patterns'],'Exchange')
            right.extend([data[b]['methods'][k]['all'] for b in ('full','before','after')])
        switched.append([name,*right])
    sign=[]
    for mode,t in zip(('empty','full','removed','effect'),('空材料','完整','撤行','完整减撤行'),strict=True):
        scores=signal['summary']['logprob'][mode]
        p=scores['point']['clauses']
        u=scores['total']['clauses']
        sign.append([t,f"{p['mean']:+.4f}",f"{p['median']:+.4f}",p['up'],p['zero'],p['down'],
                     scores['point']['months']['up'],f"{u['mean']:+.4f}",scores['total']['months']['up']])
    flip=[]
    for ax,name in AXES.items():
        data=swap['summary'][ax]
        p=data['full']['logprob']
        flip.append([name,data['before']['n'],data['after']['n'],f"{p['first']['mean']:+.4f}",
                     f"{p['second']['mean']:+.4f}",f"{p['difference']['mean']:+.4f}",p['both']])
    return '\n\n'.join([
        '# 数字、单位和参照期分别检验',
        '[结果](REPORT.md) · [中文月报方案](NUMERIC_PLAN.md) · [拿走关键行](FOCUS_PLAN.md) · '
        '[交换试验](SWAP_PLAN.md) · [逐项判决](numbers.json) · [交换明细](swap.json)',
        '## 一个正确换算和一个错误单位，能同时认出来吗',
        '保留金额含义、改写数值和单位，应该继续支持。只改单位而不改数字，应该反驳。'
        '本轮 Y 在后者 114 条全部答对，但在前者反驳了 80 条，另有 15 条判不足。'
        '同一片段同时通过两种检查的只有 19 条，少于 X 的 25 条。'
        '4B 的核支持问法认出了 114 个正确换算，却没有检出任何错单位。把同一 4B 改问找反驳，'
        '两项都对的有 100 条。这里没有把表现好的单项问法替换进新闻系统。',
        grid(['方法','两项都对','仅识别换算','仅识别错单位','两项都错','换算判反驳','换算判不足'],units),
        '前四列互斥，合计 114。最后两列拆解对正确换算的误判。这项交叉计数是事后的补充描述。'
        '原文用亿元，换算按十进制精确改为万元或万亿元，错单位则只把亿元换成万元。'
        '两种修改涉及的字面变化不同，不能据此直接推断内部用的是哪套算法。',
        '## 十种输入各答对多少',
        '同一批 114 个片段，各给十种输入。每列分母都是 114。前两列应支持，随后五列在实际数据中均应反驳，'
        '最后三种材料都不够。十项全对按片段计。给每种方法的材料一致。',
        grid(['方法',*VARIANTS.values(),'十项全对'],results),
        '## 撤掉依据后能否停下来',
        '同一片段做四次。资料完整时，支持原文且反驳改数才算全对。删掉核对该增幅的唯一一行后，两句都应改判不足。'
        '最后两列数的是两句都被判为反驳的片段。仍认为两句都错，和检测到其中一个数字被改动是两回事。',
        grid(['方法','完整时两句都对','撤行时两句都停','四项全对','撤行后都反驳','其中完整时都对'],stop),
        '## 为什么不能直接用词元概率判断真假',
        '用 4B 计算原文相对改数的对数概率差，单位为自然对数。首差指两句首个不同的词元，'
        '它们前面已经看到的文字、词元完全相同。正值偏向原文。整句指词元对数概率求和再作差。'
        '月均为正按 19 份月报计，每份六个片段。空、全、撤行分别给同一对原句计算。',
        grid(['资料','首差均值','中位数','正','零','负','首差正月数','整句均值','整句正月数'],sign),
        '撤行后原文优势接近零，完整减撤行的均值在每个月都为正。114 对词元等长，同前缀读数的最大偏差为 '
        +str(signal['summary']['max_drift'])+'。模型的这项读数能响应特定行。'
        'Y 在完整材料上两句都答对的 107 组里，撤行后只有 1 组做到两句都停。'
        '概率对证据有反应和最终判决会克制，是两个需要各自测量的问题。',
        '## 两个数字都在，只交换它们所在的行',
        '这是模拟表。原句和改数句只说第一项指标。把目标同比和改写的同比同时放在表里，'
        '第二版只交换两行的值。数字和字的总集都不变。第一版应支持原句、反驳改数句，第二版应相反。'
        '每轴 114 组。下表的“在前、在后”表示目标行与对照行的位置，均为样本量。偏好是首差均值。',
        grid(['交换轴','目标在前','目标在后','第一版偏好','第二版偏好','两版差','两版方向都对'],flip),
        '下表每个轴分别列四次判决都正确的总数及其位置分布。只识别原数字有没有出现，无法解释这样的双向翻转。'
        'Y 对按年份交换的题有一组没做全，对期间与指标交换的题都做全了。'
        '此处表格完整、句子经过截短，不能由此断言它在开放新闻里能正确识别年份或发现证据缺失。',
        grid(['方法',*[x+' · '+b for x in AXES.values() for b in ('总计','在前','在后')]],switched),
        '## 数据范围',
        '使用[国家统计局月报索引](official.json)和[原始页面摘要](official_hashes.json)。'
        '2024 年的 10 份用于开发和提供对照。2025、2026 年保留 19 份。'
        '正文与表格单独提取。下表每个片段两个金额、两个同比，按公布精度核对，'
        '没有从前后两期金额反推同比。定格式读表程序与生成器共享版式和口径，'
        '覆盖这组格式不代表能解析任意新闻。所有干预均不进入新闻准确率，也不把同月或同一段的变化当作独立事件。',
        grid(['年份','月报','预期片段','取到','表文一致','数值位置'],
             [[y,*[d[k] for k in ('pages','expected','found','matched','cells')]] for y,d in stats.items()]),
    ])+'\n'


def relative(items):
    """Within the original matched pairs, use no threshold, no fitting and no new grouping."""
    pairs={}
    for r in items:
        if r['part']!='balanced':
            continue
        p=pairs.setdefault(r['pair'],{})
        check(r['truth'] in ('S','R') and r['truth'] not in p,'Repeated direction in pair')
        p[r['truth']]=r['qa']
    check(pairs and all(set(p)=={'S','R'} for p in pairs.values()),'Unpaired')
    counts=[]
    for key in ('empty','given','difference'):
        dif=[p['S'][key]-p['R'][key] for p in pairs.values()]
        counts.append([sum(v>0 for v in dif),sum(v==0 for v in dif),sum(v<0 for v in dif)])
    return counts


def signals(news,overview,withdraw,items):
    coverage=[]
    exact=[]
    probs=[]
    marks=[]
    relative_rows=[]
    deletions=[]
    for g,title in COHORTS.items():
        v=news[g]['summary']
        overall=v['all']
        c=overall['counts']
        totals=Counter()
        for r in news[g]['items']:
            totals.update(r['coverage'])
        check(c==totals and overall['n']==len(news[g]['items'])==200,'Anchor aggregates')
        coverage.append([title,c['anchors'],c['complete'],c['anchors']-c['complete']-c['missed'],c['missed'],
                         overall['all_marked'],overall['none_marked'],f"{c['both']}/{c['manual']}",
                         f"{c['both']}/{c['marked']}"])
        for k,label in [('A','原材料'),('C','补查'),('J','合读')]:
            entry=overall['found'][k]
            d=Counter(entry['cases'])
            check(sum(d.values())==200 and entry['matched']==sum(r['hits'][k] for r in news[g]['items']),
                  'Surface totals')
            exact.append([title+' · '+label,entry['matched'],
                         *[' / '.join(str(d[level+'_'+t]) for t in 'SRU') for level in ('full','some','none')]])
        m=overview[g]['logprob']
        for k,label in [('main','全部主组'),('S','其中真例'),('R','其中反例'),('extra','额外反例'),('unknown','原生不足')]:
            b=m[k]
            probs.append([title+' · '+label,b['items'],b['tokens'],
                          *[f"{b[t][kind]:+.4f}" for kind in ('by_statement','by_token')
                            for t in ('empty','given','difference')]])
        for sub,label in [('all','抽查全部'),('positive','主组真例'),('negative','主组反例'),('extra','额外反例'),
                          ('unknown','原生不足'),('U_S','不足转支持'),('U_R','不足转反驳'),('U_U','仍不足')]:
            for k,name in [('focus','画线'),('other','其余')]:
                b=v[sub]['logprob'][k]
                def val(t,kind='sentence'):
                    x=b[t][kind]
                    return '—' if x is None else f'{x:+.4f}'
                marks.append([title+' · '+label+' · '+name,b['n'],b['words'],
                              *[val(t) for t in ('empty','A','C','J','diff')],val('diff','token')])
        for label,counts in zip(('空材料','合读','合读减空材料'),relative(items[g]),strict=True):
            check(sum(counts)==200,'Matched total')
            relative_rows.append([title+' · '+label,*counts])
        d=withdraw['groups'][g]['all']
        cuts=Counter(d['keyed']['within'])
        ctrl=Counter(d['placebo']['within'])
        check(sum(cuts.values())==sum(ctrl.values())==d['agreed'],'Intervention denominator')
        deletions.append([title,sum(withdraw['eligible'][g].values()),d['n'],d['changed'],d['agreed'],
                         cuts['same'],cuts['opposite'],cuts['pause'],ctrl['pause'],d['both']])
    return '\n\n'.join([
        '# 画线、引文、对数概率和删句',
        '[结果](REPORT.md) · [初抽读法](BLIND_PLAN.md) · [位置计划](FOCUS_PLAN.md) · [逐条记录](focus.json) · '
        '[删句计划](WITHDRAW.md) · [删句结果](withdraw.json)',
        '## 哪些关键信息能被自动规则找到',
        '每个时期按散列顺序取主组 80 对，另加 20 道额外反例、20 道原生不足。'
        '同一 Agent 先只看原句，画出影响判断的词或短语，再看材料。程序按原文核对每处起止位置与引文，重复词须区分位置。'
        '这 1,372 处标记包含对象、事件或多个限定条件，未逐句穷举所有独立事实。'
        '因此能判断位置和已标内容的覆盖，不能据此估计独立事实提全率。',
        grid(['时段','画线段','全命中','部分','全漏','每段都全中题数','每段全漏题数','交集 / 画线词元','交集 / 规则词元'],coverage),
        '自动规则查时间、量值、其他数字和语气等特征。覆盖按词元与画线字符区间相交计算，同题同一词元只数一次。'
        '画线段全命中要求其所有词元都被标出。两期合看，自动标出的 3,740 个词元有 3,636 个与画线相交，'
        '但画线本身涉及 6,659 个词元。仅 337 处画线全中，另有 619 处完全没碰到。'
        '规则擅长定位一部分条件，未覆盖内容仍可能进入其他模型特征。',
        '## 检索文本能否找到画线原话',
        '每格依次是核读为支持 / 反驳 / 不足的题数。短语须在一个连续原文片段内逐字出现，拼接文字、附加说明不能替代。'
        '原材料 A 与补查 C 各自给两段，合读 J 合并已有材料并按规则去重。',
        grid(['时段与材料','找到画线段','全部找到','部分找到','一处也未找到'],exact),
        '合读逐字找全了 46 题，其中 10 题读出反驳，7 题仍不足。完全没有找到的 33 题中，有 4 题仍读出支持。'
        '原话是否出现与语义上能否核实，需要分开查。',
        '## 有材料时，原句更容易被预测吗',
        '4B 逐词元读入原句。数值为下一个实际词元的自然对数概率，包含首词元，不含结束词，越高表示越容易预测。'
        '先列逐题取平均，再列按词元合并。提升均为合读减空材料。真例、反例按题库标签区分。',
        grid(['时段与分组','题数','词元数','空 · 题均','合读 · 题均','提升 · 题均','空 · 词均','合读 · 词均','提升 · 词均'],probs),
        '观察真假两组都可能受益后，追加同年、同领域的原配对比较。对每对直接比较两句各自的词均值。'
        '第三行比较两句分别加材料后的增量。使用匿名记录中已舍入的数值，每个时段 200 对。'
        '没有学习分界，也没有把较大值用于实际分类。两句主题或话题仍可能不同。',
        grid(['时段与读数','真例较高','相同','反例较高'],relative_rows),
        '## 同一句从原材料变为合读',
        '只在原先抽查的同一句上比较，三种资料下的分词和空资料分数已核对。'
        '空、A、C、J 和第一列变化均按题平均，最后一列按词元汇总。没有该类位置的题不进对应行。'
        '后三种转变按核读方向选题，不限于哪一种题库标签，均以原材料读为不足为起点。',
        grid(['时段与位置','题数','词元数','空','A','C','J','J−A · 题均','J−A · 词均'],marks),
        '补入资料后，原本读不出的支持与反驳都可能令画线内容更好预测。'
        '提高可预测性本身不提供真假方向。[数字干预](NUMBERS.md)用同一前缀只换一个数，进一步检查这一点。',
        '## 撤去被引用的句子，系统能否及时改判不足',
        '候选为 A 不够、合读有方向的题。47 题中 15 题找不到可单独删的关键句，1 题缺合适对照句。'
        '31 题各删一次关键句和一次长度相近的对照句。两版再由同一 Agent 乱序核读。'
        '“确有差别”要求删关键句读为不足、删对照仍为原方向。随后只看 Y 原来也给该方向的题。',
        grid(['时段','候选','可成对','确有差别','Y 原也同向','删关键仍同向','改反向','转不足','删对照转不足','两次都符合预期'],deletions),
        '最后五列的分母为两期共 11 题。关键句撤去后，9 题保持方向，1 题改为反向，1 题停判。'
        '删对照时这 11 题都保留原方向。题量很小，删句也改变长度，其他位置可能重复同一事实。'
        '核读者接触过相同事件，不能把该小组的比例推及全部新闻或当成模型内部因果机制的证明。',
    ])+'\n'


def render(create=False):
    focus=read('focus')
    docs={'NUMBERS':numeric(read('numbers'),focus['numeric'],read('swap'),read('tables')),
          'SIGNALS':signals(focus['news'],read('news'),read('withdraw'),{g:read(g) for g in COHORTS})}
    for name,s in docs.items():
        raw=s.encode('utf8')
        p=OUT/(name+'.md')
        if create and not p.exists():
            with p.open('xb') as out:
                out.write(raw)
        check(p.read_bytes()==raw,'Article mismatch '+name)
        print(name,'OK',len(raw),'bytes')


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('action',choices=['create','verify'])
    render(p.parse_args().action=='create')
