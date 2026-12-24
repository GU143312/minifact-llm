"""Tables without source text and a separate local reader. The latter has no scripts or links out."""
from html import escape
from .core import need
from .hide import hide

YEARS={'recent':'2023–24','earlier':'2022','fit':'拟合','cal':'开发'}
PART={'balanced':'主组','risk':'额外反例','unknown':'原生不足'}
WORDS={'S':'支持','R':'反驳','U':'不足','X':'不清','-':'未匹配'}
ROLES={'opposite':'补长后与标签反向','number':'反例仍缺数量依据','counter':'合读或补长补出反证'}
ISSUES={'L':'解释方向与标签相反','Q':'解释不明确','A':'对象或范围','T':'时点','N':'数量或口径',
        'V':'事件、归属或限定','P':'缺直接依据','C':'冲突或歧义','K':'同向且暂无额外疑点'}


def table(title,values):
    def row(cells):
        need(len(title)==len(cells),'Column count')
        return '| '+' | '.join(map(str,cells))+' |'
    return '\n'.join(row(r) for r in [title,['---']*len(title),*values])


def report(stats,records):
    reviews=stats['review']
    q=reviews['total']
    def details(caption,summary):
        return [caption]+[summary[k] for k in ('n','a_same','a_other','a_open','b_same','b_other','b_open')]
    # The prose describes this specific release. Refuse to reuse it on changed results.
    expect=[(35,0,12,23,31,4,0),(23,0,0,23,23,0,0),(11,3,0,8,11,0,0)]
    parts=[details(ROLES[k],reviews['roles'][k]) for k in ROLES]
    need([tuple(r[1:]) for r in parts]==expect and q['overlap']==4,'Check narrative counts')
    for k,ids,min_diff in [('recent',[280,464,629,661,703],5),('earlier',[57,442,538],11)]:
        for r in stats['sensitivity'][k].values():
            need(r['flags']==ids and r['bounds']['vsD'][0]==min_diff,'Check sensitivity narrative')
    issues='、'.join(f"{ISSUES[k]} {reviews['issues'].get(k,0)}" for k in ISSUES)
    body=['# 题库标签、证据摘录、解释能否对上',
        '**发现值得复核的冲突，但它们无法解释真判假超标。** 两批主组内有 5 和 3 条标签与明确结尾相反。'
        '不论这些题沿用标签还是改按结尾计分，同一题给所有系统同一答案，X 比同材料 D 仍至少多误判 5 和 11 条真例。'
        '以下均为事后诊断。[正式结果](REPORT.md)及[验收约定](GOALS.md)不变。',
        '## 先检查最有疑问的 69 条',
        '按[选题规则](EXPLANATION_PLAN.md)从[合读分析](POOL.md)选出三组。'
        '同一 Agent 首先只看作者完整证据摘录及原句，保存意见后再看上游标签和解释。'
        '表中同向和反向都相对原标签。摘录的方向按严格时间要求，解释的方向只问其文字想表达什么。'
        '已知此前汇总并可能记得事件。这批题集中在有争议的地方，不能由此推断题库错误率。',
        table(['选取原因','题数','摘录同向','反向','不足','解释同向','反向','不确定'],parts+[details('合计',q)]),
        f"在这 {q['n']} 题中，{q['long']} 段指定摘录超过 600 字。"
        f"复核了摘录 {q['excerpt_quotes']} 处、解释 {q['explanation_quotes']} 处引文的逐字位置。"
        '这里查的是题库作者指定的原始字段。主检验中 X 和同材料 D 都只看到两段检索结果。'
        '完整摘录可能比先前的窗口长，也可能比多份材料合在一起短。',
        '每题只选一个解释回查重点。'+issues+'。'
        '23 条数字缺口的原始摘录单读仍全部不足，尽管解释都认为应反驳。'
        '例如，给出一个较低下限并不能排除更高下限成立，需要同范围的确数或上界。'
        '另有 11 条新得到反证的题，只读指定摘录可反驳 3 条，其余 8 条还需要其他上下文。'
        '该差异本身不能证明新增的依据可靠或解释有错。',
        '## 再检查固定版本的全部解释末句',
        '看到上述 4 条之后另记[文本规则](ENDING_PLAN.md)。用固定末句检查全部行。严格版须带“因此”，宽版还接受省去这一前缀、以及末尾为“不准确的”的特定句式。'
        '支持、反驳、原生不足简写为 S、R、U。S→R 表示标签支持而结尾反驳，反向类推。原生不足单列。'
        '未匹配不能当作一致。命中也可能涉及引语、指代或结论错误。分组包含在全库内。']
    for mode,caption in [('strict','严格'),('wide','宽')]:
        scan=stats['scan'][mode]
        allrows=scan['all']
        binary=allrows['SR']+allrows['RS']
        unknown=allrows['US']+allrows['UR']
        body.append(f"**{caption}口径**共识别 {allrows['found']:,} 句。"
                    f"在有二类结尾且标签为 S 或 R 的 {allrows['found']-unknown:,} 句中，{binary} 句方向相反。"
                    f"另有 {unknown} 句原生不足给出了二类结尾。")
        def name(code):
            if code=='all':
                return '全库'
            k,part=code.split('_')
            return YEARS[k]+' '+PART[part]
        idx=['all']+[k+'_'+p for k in YEARS for p in PART if k+'_'+p in scan]
        body.append(table(['样本','题数','匹配','同向','S→R','R→S','U→S','U→R','未匹配'],
               [[name(k)]+[scan[k][j] for j in ('n','found','same','SR','RS','US','UR','absent')] for k in idx]))
    body.extend(['拟合数据中已经有方向冲突。分类器学习过原有标签，以下事后变动无法模拟改标后重新拟合。'
                 '不把全库中其余冲突或未匹配的记录一概判为标签错误。',
                 '## 主组中具体是哪几题'])
    flags=[]
    for k,rows in records.items():
        for r in rows:
            if r['part']!='balanced' or r['strict'] in ('-',r['truth']):
                continue
            a=r.get('review')
            flags.append([YEARS[k],r['id'],r['truth'],r['strict'],
                          a['verdict'] if a else '未入选',a['direction'] if a else '未入选'])
    body.extend([table(['批次','题号','标签','末句','先看摘录','再读解释'],flags),
       f"两种末句规则在主组找到同样的题。其中 {q['overlap']} 条在最初 69 题内，不能重复相加。"
       '这 4 条的摘录、解释和 X 都指向同一个答案，原标签恰好相反。'
       '另外 4 条来自末句筛查，未加入前面的 69 题。查阅时用批次及题号匹配本机页面。'
       '例如，近期 #464 涉及承担一小部分责任能否叫作主要责任，早期 #538 涉及温度比较的方向。'
       '这些是文字一致性问题，未经独立裁定。',
       '**为什么不能照解释自动改标？** 筛查后查看个案，近期 #629 问食品检测，解释谈体操比赛。'
       '结尾虽然写了支持，却在回答另一件事。近期 #703 的摘录写的是十月，原句问五月，'
       '数字相同也无法直接移用。原生不足的近期 #508 把计划与实际发生混在一起，'
       '解释从未确认推到了错误。这些举例仅说明末句信号的局限，不增加事前核读样本。',
       '## 假设冲突题采用另一种读法',
       '每批固定原来的 400 题。每次只变更用于临时计算的答案，不删题，不改变模型预测，额外反例和原生不足均不动。'
       'L 是词项 D，D 是相同材料 D。所有正确数的分母都是 400。假判真包含在未检出里，两项分母均为当行的假例数。'
       '真判假分母为当行真例数。原计数线只适用于原抽样。'])
    numbers=[]
    ranges=[]
    for k,v in stats['sensitivity'].items():
        same=v['strict']
        for choice,caption in [('original','原标签'),('substitute','全按末句')]:
            outcomes=same[choice]
            for alg in ('X','D','L'):
                score=outcomes[alg]
                numbers.append([YEARS[k],caption,alg,outcomes['den']['S'],outcomes['den']['R'],
                    score['hit'],score['pass_as_true'],score['missed'],score['false_alarm']])
        def span(metric):
            a,b=same['bounds'][metric]
            return f'{a} 至 {b}'
        ranges.append([YEARS[k],len(same['flags']),2**len(same['flags']),span('hits'),span('vsD'),span('vsL')])
    body.extend([table(['批次','冲突题读法','系统','真例','假例','正确','假判真','未检出','真判假'],numbers),
       '最后允许逐条任选原标签或末句。给每题的正确数、两种真判假计数差分别取最小和最大贡献并相加。'
       '匿名复算另行遍历所有组合。差为正表示 X 比对照误判了更多真例。各列的极值未必能同时达到。',
       table(['批次','冲突题','组合数','X 正确','真判假 X 减 D','真判假 X 减 L'],ranges),
       '即便每题都挑对 X 最有利的读法，仍无法消除与同材料 D 的差距。这里只包括指定句式的明确冲突，'
       '不能排除未匹配措辞、事件归属、证据缺失、评价标准等其他偏差。应保留原版分数和可疑项，另作独立裁定。',
       '## 核对顺序与文件',
       '以下为本机 UTC 时间，按主结果导出、选题、摘录意见保存、解释意见保存排列。时间仅作本地审计线索。',
       '\n'.join('- '+t for t in stats['utc']),
       '[匿名编号](ending.json) · [汇总与范围](ending_stats.json) · [复算](REPLAY.md)。'
       '本机另有 label_review.html，可对照本批核读及检验组的末句差异。含材料及裁决，不能作盲卷发送。'])
    return '\n\n'.join(body)+'\n'

def marked(s,quotes):
    # Render positions on the same, length-preserving redaction as in the review.
    safe=hide(s)
    at=0
    html=[]
    for t in sorted(quotes,key=lambda r:(r['start'],r['end'])):
        i,j=t['start'],t['end']
        need(0<=i<j<=len(safe) and safe[i:j]==t['quote'],'Unverifiable highlight')
        if j<=at:
            continue
        i=max(i,at)
        html.extend([escape(safe[at:i]),'<mark>',escape(safe[i:j]),'</mark>'])
        at=j
    html.append(escape(safe[at:]))
    return ''.join(html)


def local_page(listings):
    head="""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>MiniFact · 题库回查</title><style>
*{box-sizing:border-box}body{margin:auto;max-width:72rem;font:16px/1.7 system-ui,sans-serif;color:#172e38;padding:1.2rem;background:#f4f6f6}
h1{font-size:clamp(1.5rem,3vw,2.2rem);margin:0}h2{font-size:1.24rem;margin-top:1.8rem;scroll-margin-top:1rem}
h3{margin-top:0}b,a,small{color:#075f65}small{font-weight:700}a{display:inline-block;margin:0 .8rem .4rem 0;text-underline-offset:4px}
summary{cursor:pointer;display:list-item;font-weight:630;padding:.9rem;overflow-wrap:anywhere}
summary:focus-visible,a:focus-visible{outline:3px solid #007570}details{background:white;border:1px solid #d1dedd;margin:0 0 .65rem;border-radius:.6rem}
details[open]{border-color:#4e8887}.inner{padding:0 1rem 1rem}.grid{display:grid;grid-template-columns:1.45fr 1fr;gap:1.2rem}
section,.inner{min-width:0;overflow-wrap:anywhere}p{margin:.6rem 0 1rem}.copy{white-space:pre-wrap}mark{color:#2c3309;background:#fbe8a8}
.note{background:#f0f7f7;padding:.75rem;border-radius:.35rem}h3{font-size:1rem}.alert{color:#9a420e}
@media(max-width:760px){body{padding:.85rem}.grid{display:block}.inner{padding:0 .8rem .8rem}}
</style><body><main id="top"><small>MINIFACT　/　本地核对　/　含答案与原文，请勿转发</small>
<h1>题库的结论与依据能对上吗？</h1>
<p>点开一题，先读原句和左侧摘录，再看解释。黄色标记来自已登记的 Agent 引文。宽口径末句只匹配特定句式，无法决定真实对错。手机上两栏依次排列。</p>"""
    sections={'diff':'标签与末句方向相反','unknown':'原生不足有明确结尾',**ROLES}
    contents={s:[] for s in sections}
    for k,r,row,src,record in sorted(listings,key=lambda z:(z[0]!='recent',z[1]['id'])):
        t=r['truth']
        q=r.get('review')
        code=('unknown' if t=='U' else 'diff') if r['wide'] not in (t,'-') else q['role']
        label=f"{YEARS[k]}　#{r['id']}　{PART[r['part']]}"
        title=escape(hide(src['claim'].strip()))
        verdict=f"原标签 {WORDS[t]}　严格末句 {WORDS[r['strict']]}　宽口径末句 {WORDS[r['wide']]}"
        if q:
            first,second=record[2:]
            aa,ab=first['citations'],second['citations']
            intro=ROLES[q['role']]+' · '+ISSUES[q['issue']]
            m=f"单读摘录为{WORDS[q['verdict']]}。{escape(first['reason'])}"
            n=f"解释倾向{WORDS[q['direction']]}。{escape(second['reason'])}"
        else:
            aa,ab=[],[]
            intro='只做末句筛查，未纳入 69 题核读'
            m=n='没有登记逐题意见。'
        x=row['pred']['aligned']
        panel=f"""<details id="{k}-{r['id']}"><summary><b>{label}</b>　{title}</summary><div class="inner">
<p class="alert">{verdict}</p><p>{intro}。相同材料下 D 判{WORDS.get(x['D'],'无效')}，X 判{WORDS.get(x['X'],'无效')}。</p>
<div class="grid"><section><h3>原始证据摘录</h3><p class="note">{m}</p>
<p class="copy">{marked(src['evidence'].get('text') or '',aa) or '未提供摘录'}</p></section>
<section><h3>作者解释</h3><p class="note">{n}</p>
<p class="copy">{marked(src['explanation'],ab)}</p></section></div></div></details>"""
        contents[code].append(panel)
    count=sum(len(v) for v in contents.values())
    nav=''.join(f'<a href="#{k}">{value} · {len(contents[k])}</a>' for k,value in sections.items())
    body=''.join(f'<h2 id="{k}">{value} · {len(contents[k])}</h2>'+''.join(contents[k])+
                 '<a href="#top">回到目录 ↑</a>' for k,value in sections.items())
    return (head+f'<p>合计 {count} 题。已在解释末句差异中列出的题不再重复。疑似私人字段已尽量遮盖。</p>'
            +'<nav>'+nav+'</nav>'+body+'</main></body></html>\n')
