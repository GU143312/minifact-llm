"""Compose an offline summary from replayable anonymous decisions. No raw text is inserted."""
import json
from pathlib import Path

from .shared import T, F, U, ROOT, OUT, require, read
from .outcomes import PANELS
from .stats import summarize

LABELS = dict(
              both='用词检查与参照年核对', scope='只检查用词和单位', direction='只核对参照年', rules='仅用规则查表',
              flat='一次选操作', split='分开问三个问题', forward='只用正序选项',
              reverse='只用逆序选项', unchecked='跳过范围检查', B='逐项核对原表', route='读不懂时回到直判', first='只看第一个条件',
              presence='只找数字是否出现', V='按发布日期核对', first_issue='只读第一份材料',
              latest='只看最新一期', either='有一期支持就放行', C='原组合分类器', local='局部核对器', adapt='仅重新拟合旧信号', score='引文评分版',
              verify='要求引文的查证版', anchor='只看引文判断', frozen='初始推断器＋开发阈值',
              joint='句子和词共同训练', plain='只训练句子判断', ledger='严格字段核对',
              parsed='先理解再查表', value_only='只比数字', native='原始推断器',
              E='追加 · 支持与反证分开看', loose='追加 · 不比较不足分',
              matched_epoch='只训句子 · 与联合版同轮', same_gate='同轮同阈值 · 只训句子')
TEMPLATE = ROOT / 'alignment_study/reader.html'


def moves(rows, method):
    x, y = [r['main']['D'] for r in rows], [r['main'][method] for r in rows]
    truth = [r['truth'] for r in rows]
    def new_old(fn):
        change = [(fn(a, t), fn(b, t)) for a, b, t in zip(x, y, truth)]
        return [change.count((False, True)), change.count((True, False))]
    win, lose = new_old(lambda a, t: a == t)
    return [win, lose, new_old(lambda a, t: a == T and t == F),
            new_old(lambda a, t: a != F and t == F), new_old(lambda a, t: a == F and t == T)]


def ratio(a, b):
    return f'<b>{a} / {b}</b>（{a/b:.1%}）' if b else '无样本'


def details(tag, m, scores):
    if tag=='coverage':
        d = scores['details'][m]
        g = d['groups']
        group = d[scores['family']]
        lines = [f"缺少关键行时保留不足 {ratio(d['gap']['retained'],2*g)}。"
                 f"限定一部分人或时段时保留不足 {ratio(d['narrow']['retained'],g)}。"
                 f"仍是整个地区时给出支持 {ratio(d['whole']['true_hit'],g)}。",
                 f"每个地区，普通真假句、两次缺行、额外限定五项都正确 {ratio(d['five'],g)}。"
                 f"再加整体强调和两句改写，八项都正确 {ratio(d['eight'],g)}。"]
        if 'exact' in group:
            lines.append(f"本页 168 句查对全部字段 {ratio(group['exact'],group['n'])}。"
                         f"读错字段却碰巧判对 {group['accidental']} 句。"
                         f"八项全对且包含的字段也正确 {ratio(d['eight_exact'],g)}。")
        lines.append("八项全对至少需要 76 个地区。两页共用同一批地区，不能相加。")
        return lines
    if tag=='slots':
        d = scores['details'][m]
        a, b, c = d['gap'], d['restricted'], d['pairs']
        lines = [f"缺关键记录时，保留不足 {ratio(a['retained'], a['n'])}。"
                 f"多出范围限制时，保留不足 {ratio(b['retained'], b['n'])}。",
                 f"同一问题的两种说法均判对 {ratio(d['both'],c)}。"
                 f"再要求两次缺项和一次范围限制都处理正确，剩下 {ratio(d['five'],c)}。"]
        if 'exact' in d:
            lines.append(f"材料齐全时，所有查询字段都读对 {ratio(d['exact'],a['n'])}。"
                         f"读错操作却碰巧答对的有 {d['accidental']} 句。")
        return lines
    if tag == 'real':
        add, swap = scores['extra']['counts'][m], scores['altered'][m]
        return [f"另测 {add['f']} 条反例，假判真 {ratio(add['strict'], add['f'])}，"
                f"含弃答未检出 {ratio(add['missed'], add['f'])}。",
                f"只换掉主组引文后，{swap['U']} 条保留不足，{swap['T']} 条仍给出支持判断，"
                f"{swap['F']} 条给出反驳判断。替换材料按实词不重合构造。",
                "对照方法需要指出引文时，只能把所选片段视作待检查的依据。"]
    if tag in ('news', 'reserve'):
        tri, twins = scores['all'][m], scores['twins']
        notes = [f"全部 {tri['n']} 份摘要做三分类，答对 {ratio(tri['correct'], tri['n'])}。"
                 f"只含无依据内容的 {tri['u']} 份中，保留不足 {tri['retained']} 份，误判冲突 {tri['u_to_false']} 份。",
                 f"同篇原文下，一真一错的两份摘要都判对 {ratio(twins['both'][m], twins['n'])} 对。"]
        if m in scores['positions']:
            x = scores['positions'][m]['F']
            msg = f"明确冲突中，判对且指中出错句段 {ratio(x['segment'], x['problems'])}。"
            if x['tag'] is not None:
                msg += f"最高风险词元与人工标记重合 {ratio(x['tag'], x['problems'])}。"
            notes.append(msg)
        return notes
    if tag == 'table':
        s = scores['all'][m]
        return [f"拿掉关键行后，{ratio(s['gap']['retained'], s['gap']['n'])} 保留不足。",
                f"完整、缺项、补回三次都答对 {ratio(s['triple'], s['main']['n'])}。"
                f"整组 12 次都答对 {ratio(s['whole'], s['groups'])}。",
                "同一份原始统计表编写的对照句，严格字段规则事先知道允许的表达形式。"]
    if tag == 'reword':
        group = scores['axes']['all']
        gap, limited = group['gap'][m], group['restricted'][m]
        notes = [f"缺项时保留不足 {ratio(gap['retained'], gap['u'])}。",
                 f"附加原表不含的限制后，{ratio(limited['retained'], limited['u'])} 停在不足，"
                 f"另有 {limited['u_to_true']} 条仍判支持。"]
        if m == 'parsed':
            notes.append(f"模型选择运算且所有字段正确 {ratio(group['operands'], group['n'])}。")
        return notes
    extra = scores['extra']['counts'][m]
    return [f"数字组另有 {extra['f']} 条反例，严格漏检 {ratio(extra['strict'], extra['f'])}，"
            f"含弃答未检出 {ratio(extra['missed'], extra['f'])}。",
            "旧题已经看过答案和部分模型结果，不能据此声称在新题上复现。"]


def supplement(pages, rows, metrics):
    from .support_analysis import classify
    # Threshold lines are only contextual on the two external consistency tasks.
    for i, tag in enumerate(['claims_test','news_test','news_reserve','focus_test']):
        page = pages[i]
        is_focus = tag=='focus_test'
        linked = metrics['support'][tag]
        if is_focus:
            counts = linked['modes']['key']['E']
            ci = None
            source = rows[tag]['rows']
        else:
            counts = linked['paired']['counts']['E']
            ci = linked['paired']['vs_D']['E']['pair']['delta_ci95']['accuracy']
            source = [r for r in rows[tag] if (not r['extra'] if i==0 else r['paired'])]
        overlay = []
        for r in source:
            view = 'key' if is_focus else 'main'
            label = classify(rows['support'][tag][r['id']][view])['E']
            overlay.append(dict(r, main=dict(r[view], E=label)))
        require(summarize(overlay,'E')==counts,'Unpaired E comparison')
        page['options'].append('E')
        page['moves']['E']=moves(overlay,'E')
        page['totals']['E']=counts
        if ci:
            page['ci']['E']=ci
        note = ['追加对照。先检查每段是否得到支持，再检查同一处是否有反证。'
                '支持不足且冲突信号未达到要求时保留不足。']
        if i==0:
            reviewed = {r['id']:r['relation'] for r in rows.get('basis', [])}
            if reviewed:
                reviewed.update({r['id']:r['review']['relation'] for r in source if 'review' in r})
                require({r['id'] for r in overlay}==reviewed.keys(), 'Unpaired packet readings')
                useful = [r for r in overlay if reviewed[r['id']]==r['truth']]
                poor = [r for r in overlay if reviewed[r['id']]==U]
                def right(part, key):
                    return sum(r['main'][key]==r['truth'] for r in part)
                for m in page['options']:
                    describe = note if m=='E' else page['details'][m]
                    describe.insert(0,
                        f"整包依据与参考同向的 {len(useful)} 条中，当前方法答对 {right(useful,m)} 条，"
                        f"3B 直判答对 {right(useful,'D')} 条。材料不足的 {len(poor)} 条中，"
                        f"有 {right(poor,m)} 条仍对上参考答案。按单个 Agent 先读 60 条、事后补读 244 条统计。")
            if 'headroom' in metrics and 'decision_bounds' in metrics:
                guess = metrics['headroom']['scenarios']
                bound = metrics['decision_bounds']
                risk = bound['comparison']['core']
                max_fp, max_miss, _ = bound['risk_caps']
                page['details']['score'].insert(1,
                    f"若把现有同向依据上的 {guess['aligned']['fixed']} 条错题都改对，其余判断不变，"
                    f"理想结果为 {guess['aligned']['correct']}/{len(source)}。这是按已知答案推算的情形。")
                if 'score_bounds' in metrics:
                    limit = metrics['score_bounds']['signed']['best_correct']
                    page['details']['score'].append(
                        f"单独检查两个原始分数。即使按已知答案调线性权重与门槛，"
                        f"这批题最多答对 {limit}/{len(source)}。不能据此限制其他方法。")
                page['details']['verify'].append(
                    f"只看六种方法的最终判断，同一组判断总是给同一答案。即使事先知道标签，"
                    f"要把未检出控制在 {max_miss} 条内，真判假也至少有 {risk['main_min_fp']} 条，"
                    f"超过上限 {max_fp} 条。此限制不适用于能重读原文或利用连续分数的方法。")
            added=linked['extra']['counts']['E']
            gap=linked['changed']['E']
            note.extend([f"追加反例中，假判真 {ratio(added['strict'],added['f'])}，"
                         f"含弃答未检出 {ratio(added['missed'],added['f'])}。",
                         f"换成无实词重合的引文，{ratio(gap['retained'],gap['n'])} 判为证据不足。"])
            case=metrics['rescue_test']['all']
            for m, part in case['methods'].items():
                if m in page['details']:
                    before, after = part['original'], part['extended']
                    page['details'][m].append(
                        f"另取 {case['n']} 条证据不足的声明补查，与作者标签一致的从 {before['correct']} 条变为"
                        f" {after['correct']} 条。补查后只有 {after['right_on_basis']} 条同时具有同向依据。")
        else:
            gap=linked['gap']['E']
            note.append(f"缺少依据时，保留不足 {ratio(gap['retained'],gap['u'])}，"
                        f"明确判反 {gap['u_to_false']} 条。")
            if is_focus:
                note.append(f"缺项和补回四个判断都对 {linked['grouped']['E']['all_four']} / 48 组。")
        page['details']['E']=note

    for domain, tag, source_name in [('news','报道改写','报道'),('ectsum','财报改写','业绩电话会')]:
        result=metrics['edits_test'][domain]
        part=[r for r in rows['edits_test'] if r['domain']==domain and r['pair']]
        explicit=result['explicit']
        options=['E','loose','local','C']
        notes={}
        for m in options:
            method=m if m in ('C','local') else 'M'
            flags=result['paired_screen']['counts'][method]
            start=result['paired_screen']['counts']['D']
            both=result['paired'][method]
            require(summarize(part,m)==explicit['counts'][m], 'Different strict denominator')
            notes[m]=[f"把证据不足也送复核，二分类答对 {ratio(flags['correct'],flags['n'])}，"
                      f"直判同口径为 {ratio(start['correct'],start['n'])}。",
                      f"同文两句都分对 {ratio(both['both'],flags['f'])} 对。"
                      f"按文章等权，筛查准确率为 {both['equal_article']:.1%}。",
                      "这些改写经过人工筛选。不相符还可能源于材料不足，不能直接当成新闻造假。"]
        pages.insert(len(pages)-1,dict(name=tag, title=f"{source_name}里改了一个细节，能查出来吗？",
            description=f"来自 {result['paired_articles']} 篇原文的配平改写。主图按三态严计，"
                        "相符须判支持，不相符须判反驳，证据不足计错。虚线仅作参照。",
            subtitle='若改为筛查是否需要复核', options=options, totals=explicit['counts'],
            unit='相连原文组', edit=True,
            ci={k:v['pair']['delta_ci95']['accuracy'] for k,v in explicit['vs_D'].items()},
            moves={m:moves(part,m) for m in options},details=notes))


def numerical_pages(pages, rows, metrics):
    from .bulletin_analysis import flatten
    controls = metrics['context_test']
    for m, info in pages[0]['details'].items():
        if m in controls['reviewed_insufficient']['near']:
            near = controls['reviewed_insufficient']['near'][m]
            blank = controls['interventions']['blank'][m]
            info.append(f"换成有共同词的引文，单个 Agent 认为材料不足的 {near['n']} 条中，"
                        f"有 {near['U']} 条保留不足，{near['T']} 条仍支持，{near['F']} 条判反。")
            info.append(f"把材料换成统一占位文字，原来答对的 {blank['initial']} 条中，"
                        f"有 {blank['previously_correct_unchanged']} 条仍给相同判断。不能据此认定找到证据。")

    def compare_page(name, title, description, probe, scores, part, opts, notes):
        table = {m:summarize(part,m) for m in ['D',*opts]}
        require(all(z==scores['counts'][m] for m,z in table.items()),'Inconsistent monthly results')
        pages.insert(len(pages)-1,dict(name=name, title=title, description=description,
                     subtitle=probe, options=opts, totals=table, unit='报告期',
                     ci={k:v['pair']['delta_ci95']['accuracy'] for k,v in scores['vs_D'].items()},
                     moves={m:moves(part,m) for m in opts}, details=notes))

    opts = ['B','route','first','presence','C']
    result = metrics['bulletin_test']
    part = flatten(rows['bulletin_test'])
    notes = {}
    for m in opts:
        pairs = result['pairs'][m]
        missing = result['gap'][m]
        preserved = result['conversion']['rewrite'][m]
        notes[m] = [
            f"原句与改动句都判对 {ratio(pairs['both'],pairs['n'])} 对。"
            f"再要求两句在缺项时都保留不足，四项全对 {ratio(pairs['all_four'],pairs['n'])} 对。",
            f"拿走整类指标后，保留不足 {ratio(missing['retained'],missing['u'])}。"
            f"把人数等价改为以千计，正确支持 {ratio(preserved['true_hit'],preserved['t'])}。",
            "两期开发，25 期测试。每页格式相近，有统计表才能使用这个程序。反例由项目构造。"]
    if 'ellipsis' in metrics:
        replay = metrics['ellipsis']['replay']['main']
        test = metrics['ellipsis']['archive']['main']
        notes['B'].append(
            f"另做省略句修复。已见题回放答对 {replay['expanded']['correct']}/{2*replay['pairs']}。"
            f"修复后才阅读的五期月报从 {test['B']['correct']} 增到 {test['expanded']['correct']}/{2*test['pairs']}，"
            f"仍有 {test['expanded']['missed']} 条错句未检出。两项均未并入上图。")
    compare_page('统计月报','同一句里的数量、地区和时间都对吗？',
                 '使用 Eurostat 真实月报中的 275 句。原句和改动句读取同一版表格，结果只适用于这个来源。',
                 '把单位改写，或拿掉对应指标',result['main'],part,opts,notes)

    opts = ['V','first_issue','latest','either','C']
    result = metrics['vintage_test']
    notes = {}
    def option(k):
        return 'first' if k=='first_issue' else k
    primary = result['paired']['forward']
    primary = dict(primary, counts={m:primary['counts'][option(m)] for m in ['D',*opts]})
    part = [dict(x,main={m:x['forward'][option(m)] for m in ['D',*opts]}) for x in rows['vintage_test']]
    for m in opts:
        b = result['behavior'][option(m)]
        reverse = result['paired']['reverse']['counts'][option(m)]
        notes[m] = [
            f"两份材料换序后，答对 {ratio(reverse['correct'],reverse['n'])}。"
            f"有 {b['order_changed']} 条改变判断。两种顺序都答对 {ratio(b['both_orders'],b['questions'])}。",
            f"只改指定的发布日期，正确跟随日期且不受材料顺序影响 {ratio(b['both_dates_orders'],b['switches'])} 组。"
            f"删去所问版本时，保留不足 {ratio(b['missing']['retained'],b['questions'])}。",
            "两套数据都来自真实发布页。只测给定版次与数字能否对应，不能说明哪一版更接近最终人数。"]
    compare_page('发布日期','同一个统计月，该用哪一次发布的数？',
                 '50 条人数原句，交叉两套数值与两个发布日期。主图按时间从早到晚提供两份表格。',
                 '只换顺序、改日期或拿掉指定版本',primary,part,opts,notes)


def build(rows, metrics):
    pages = []
    def add(key, tag, name, title, desc, probe, opts, unit, pred):
        subset = [r for r in rows[key] if pred(r)]
        scores = metrics[key]
        v = scores['main']
        times = {m: moves(subset, m) for m in opts}
        table = {m: summarize(subset, m) for m in ['D', *opts]}
        for m, result in table.items():
            require(result == v['counts'][m], 'Different dashboard denominator')
        pages.append(dict(name=name, title=title, description=desc, options=opts, totals=table, subtitle=probe,
                          unit=unit, ci={k: z['pair']['delta_ci95']['accuracy'] for k, z in v['vs_D'].items()},
                          moves=times, details={m: details(tag, m, scores) for m in opts}))

    add('claims_test', 'real', '真实声明', '能否核对真实的新闻声明？',
        '原句与核查材料配套，引文可能只是在转述传闻。按作者的支持和反驳标签计分。', '证据充分吗，换掉它会怎样',
        ['verify', 'score', 'adapt', 'anchor', 'C', 'local'], '匹配对', lambda r: not r['extra'])
    add('news_test', 'news', '新闻摘要', '摘要有没有歪曲原文？',
        '比较同篇新闻下的多份模型摘要。这里的支持只表示原标注没有指出错误。', '扩大到全部摘要',
        ['local', 'C', 'frozen', 'joint', 'matched_epoch', 'same_gate'], '相连文章', lambda r: r['paired'])
    add('news_reserve', 'reserve', '保留组复验', '换一批文章还能复现吗？',
        '从官方训练部分按文章组预先隔离。未用于训练或选门槛。', '保留组与错误位置',
        ['local', 'C', 'frozen', 'joint', 'matched_epoch', 'same_gate'], '相连文章', lambda r: r['paired'])
    add('records_test', 'table', '数字核对', '看到相同数字，能否找对那一行？',
        '主图给出同等条数且关键记录齐全的材料，每个地区组有四条受控声明。', '缺记录与补回记录',
        ['ledger', 'C', 'local'], '地区对', lambda r: True)
    add('wording_test', 'reword', '换种说法', '句式改变后还能保留限定吗？',
        '使用同一批统计事实重新表达。表中没有的子群体限定另外考查。', '给声明加上范围限制',
        ['parsed', 'ledger', 'C', 'value_only'], '地区对', lambda r: not r['limited'])
    add('legacy_check', 'legacy', '旧题回查', '在旧数字题上复查局部核对器',
        '使用上轮相同的三段检索结果，分数只作回归参考。', '检查原来的额外反例',
        ['local', 'C'], '发布来源', lambda r: r['panel'] == 'main')
    if 'focus_test' in rows:
        group = metrics['focus_test']
        methods = ['native', 'local', 'C']
        part = [{**r, 'main':r['key']} for r in rows['focus_test']['rows']]
        all_counts = {m:summarize(part,m) for m in ['D',*methods]}
        supplements = {}
        for m in ['D',*methods]:
            scores = group['methods'][m]
            d = scores['counts']
            require(d['key']==all_counts[m], 'Unpaired short claims')
            if m=='D':
                continue
            n = group['groups']
            p = scores['pairs']
            supplements[m] = [
                f"看全文时两句都判对 {ratio(p['full']['both'],n)} 组。"
                f"用自动节选时 {ratio(p['auto']['both'],n)} 组，只给关键句时 {ratio(p['key']['both'],n)} 组。",
                f"拿掉关键句，保留不足 {ratio(d['gap']['retained'],d['gap']['n'])}。"
                f"同组真假两句在缺项和补回时全部判对 {ratio(scores['all_four'],n)} 组。",
                f"自动节选含全部预标依据 {group['included']} / {group['n']} 条。"
                "没有选全时，也可能有其他有效依据。"]
        pages.insert(3,dict(name='一处改动', title='给出关键原句，能否发现只改了一处？',
            description='同一报道配一真一错两种说法。主图只给已核关键原句。由单个 Agent 选句并改写，'
                        '沿用摘要组报道，验收线仅作参照。', subtitle='同一句话，换几种材料',
            options=methods, totals=all_counts, unit='原文组', ci={},
            moves={m:moves(part,m) for m in methods}, details=supplements))
    if 'support' in rows:
        supplement(pages,rows,metrics)
    if 'bulletin_test' in rows:
        numerical_pages(pages,rows,metrics)
    if 'slots_test' in rows:
        for test, name, note, unit in [
            ('new','新地区复验','先固定读法，另选 144 个未使用的地区和新句式。','地区'),
            ('replay','改写复查','使用已见过得分的 576 个改写，作回归检查。','地区对')]:
            k = 'slots_' + test
            rows[k], metrics[k] = rows['slots_test'][test], metrics['slots_test'][test]
            add(k, 'slots', name, '范围、对象和口径分开问会更好吗？',
                note+'三问均只读主张，每问正反两种选项顺序。程序查表并计算。',
                '同一问题，五个判断', ['split','flat','C','forward','reverse','unchecked','ledger'],
                unit, lambda r:r['truth']!=U)
    if 'coverage' in rows:
        fresh = metrics['coverage']['fresh']
        for family, name, title, desc in [
                ('plain','限定复验','能否分清缺少资料和额外限定？',
                 '再取 84 个地区，按已知句式写真假句。表已给定。每个地区的其余六种输入在下面单列。'),
                ('rewrite','新句式复验','换种表达还能核对相同事实吗？',
                 '与限定复验共用 84 对事实。规则固定后再写另一种说法。题目由同一名 Agent 编写。')]:
            k = 'coverage_'+family
            rows[k] = [z for z in rows['coverage']['fresh'] if z['family']==family]
            metrics[k] = dict(main=fresh['trials'][family]['metrics'],family=family,details=fresh['details'])
            add(k, 'coverage', name, title, desc, '同一地区的八次判断',
                ['both','rules','split','scope','direction','unchecked','C'], '地区', lambda r:True)
    return dict(sets=pages, labels=LABELS)


def render(data):
    template = TEMPLATE.read_text(encoding='utf8')
    require(template.count('__ALIGNMENT_DATA__') == 1, 'Invalid HTML template')
    compressed = json.dumps(data, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
    return template.replace('__ALIGNMENT_DATA__', compressed.replace('<', r'\u003c')).encode('utf8')


def output(create=False):
    rows = {p: read(OUT / 'decisions' / (p + '.json')) for p in PANELS}
    metrics = {p: read(OUT / 'metrics' / (p + '.json')) for p in PANELS}
    rows['focus_test'] = read(OUT / 'decisions/focus_test.json')
    metrics['focus_test'] = read(OUT / 'metrics/focus_test.json')
    for name in ['support', 'edits_test', 'bulletin_test', 'vintage_test', 'context_test', 'slots_test', 'coverage']:
        rows[name] = read(OUT/'decisions'/(name+'.json'))
        metrics[name] = read(OUT/'metrics'/(name+'.json'))
    for name in ('rescue_test', 'headroom', 'decision_bounds', 'score_bounds', 'ellipsis'):
        metrics[name] = read(OUT/'metrics'/(name+'.json'))
    rows['basis'] = read(OUT/'decisions/basis.json')
    filename = OUT / 'inspection.html'
    data = render(build(rows, metrics))
    if create and not filename.exists():
        with filename.open('xb') as handle:
            handle.write(data)
    require(filename.read_bytes() == data, 'The interactive report differs')
    return len(data)


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('--create', action='store_true')
    print(output(p.parse_args().create))
