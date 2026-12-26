"""Rebuild the offline reader and dated-source appendix from the compact release."""
import argparse
from datetime import date
import json
from pathlib import Path
from urllib.parse import urlsplit

from direct_study.common import read, require
from .core import OUT
from .coverage import selected_both, separate
from .outcomes import public
from .records import LABEL
from .supplement import opened
from .trace import period_end

TEXT = {'S': '支持', 'R': '反驳', 'I': '证据不足', 'A': '歧义', '-': '无效'}
POINT = {'N': '数值', 'U': '单位或口径', 'Y': '时间', 'D': '另查错放'}
TEMPLATE = Path(__file__).with_name('reader.html')


def verified(link):
    p = urlsplit(link)
    require(p.scheme == 'https' and p.hostname and not p.username and not p.password and
            not any(c in link for c in ('"', "'", '<', '>', '\\', '\n', '\r', ' ', '\t')),
            'Unsafe bibliography entry')
    return link


def cards(dated):
    prompts = read(OUT/'questions.json')
    require({x['record']['card']['id'] for x in dated} == prompts.keys(), 'Question list changed')
    out = []
    for row in dated:
        z = row['record']
        card = z['card']
        items = []
        for c in card['citations']:
            early = period_end(c['date']) < date.fromisoformat(z['cutoff'])
            items.append(dict(c, url=verified(c['url']), early=early,
                              dated_by=verified(c['dated_by']) if c.get('dated_by') else None))
        require(sum(v['early'] for v in items) == z['n'], 'Citation count drift')
        out.append(dict(card, prompt=prompts[card['id']], citations=items, truth=LABEL[row['truth']], cutoff=z['cutoff'],
                        category=z['point'], basis=z['basis'], n=z['n'], batch=z['batch'],
                        pred={m: {a: LABEL[row['pred'][m+a]] for a in 'OHPXZ'} for m in 'DC'}))
    return sorted(out, key=lambda q: ('NUYD'.index(q['category']), q['id']))


def describe_moves(r):
    x, z = r['replaced'], r['masked']
    a = r['all']
    return [str(a[k]['match']) for k in 'OXZ'] + [
        f"{x['changed']}/{x['n']}", f"{z['changed']}/{z['n']}",
        str(a['X']['original_matches_in_unresolved']), str(a['X']['agrees_with_dated_direction'])]


def md_table(header, rows):
    line = lambda cells: '| ' + ' | '.join(map(str, cells)) + ' |'
    require(all(len(r) == len(header) for r in rows), 'Bad table width')
    return '\n'.join([line(header), line(['---'] + ['---:'] * (len(header)-1)),
                      *[line(v) for v in rows]])


def bibliography(items, report):
    n = report['numeric']
    table = []
    for label, key in [('数值', 'number'), ('单位或口径', 'unit'), ('时间', 'year'),
                       ('三类合计', 'numeric'), ('另查错放', 'other')]:
        r = report[key]
        table.append([label, r['n'], r['dated'], *[r['grade']['counts'][t] for t in 'SRIA'],
                      r['conditional']['direct'], r['conditional']['agree']])
    lines = [
        '# 36 条旧错题的材料核对和数字遮盖',
        '**35 条找到截点前的相关材料，6 条足以按完整原句给出方向，其中 5 条与原标签同向。** '
        '另 23 条仍缺具体依据，7 条存在影响判断的歧义。补充假设后 22 条可给出方向，其中 19 条与原标签一致。'
        '这些结果不能当作原标签正确率。所有判断由同一 Agent 在已知旧标签和错误的情况下完成。',
        '## 1　可判与不可判',
        md_table(['组别', '条数', '可换包', '支持', '反驳', '不足', '歧义', '条件读法可判', '其中同向'], table),
        '首批含 13 条旧清单及 3 条另查错放，第二批补齐其余 23 条。'
        '两批合计有 61 个来源条目，58 个符合日期要求。重复引用同一资料不增加独立证据。'
        '日期按[首批规则](../../docs/RETRIEVAL_RECORDS.md)与[补查规则](../../docs/RETRIEVAL_REMAINDER.md)。'
        'P 为核查稿网址日期，M 为上游元信息日期，截点当天不计。仅有年月取月末，仅有年份取年末。'
        '历史文档按原记录日期，网站可能后来存档。日期可核不等于已知当事人发言日或确实使用过该记录。',
        '按字面读法与原标签冲突的是 [590146](#r590146)。该题的乘法等号与近似金额需要单独裁决。'
        '条件读法另涉及 [52b4b4](#r52b4b4) 和 [a338e6](#ra338e6)，两条都依赖选定的时间窗或版本。'
        '这些题只标记分歧，不改参考答案。',
        '## 2　替换材料和遮掉数字',
        'O 沿用原材料，X 用截点前可用的英文事实简述替换，Z 在 X 中只遮掉半角数字串。'
        '同时遮住年份和日期，英文数字词和原主张不变。没有合时摘记的 5ea544 两次都沿用 O。'
        '前三列数值为符合上游二元标签的条数，分母为该组全部题。改判计任意输出变化，包括弃答，只按确实替换的题统计。',
        md_table(['组别和判决器', 'O', 'X', 'Z', 'O→X 改判', 'X→Z 改判',
                  'X 在未决题中命中旧标签', 'X 符合完整核读方向'], [
                    [f'{title} · {m}', *describe_moves(report[key]['effects'][m])]
                    for key, title in [('numeric', '36 条'), ('other', '另 3 条')] for m in 'DC']),
        '最后一列以完整核读可判方向为准，分母分别为 6 和 1。前一列的分母为 30 和 2。'
        'C 的原题全部选自错误，改对数没有扣除其他题可能新增的错误。摘记经过人工式整理，长度与表达也改变了。'
        '数字遮盖的变化能显示判决对这些字符敏感，无法直接证明进行了正确运算。完全不变也可能由主张数字仍可见或其他文字已够判断引起。',
        md_table(['36 条', '转向旧标签', '离开旧标签', '真例判假', '假例判真', '判不足', '无效'],
                 [[f'{m} {a}→{b}', fx[t]['to_original_label'], fx[t]['away_from_original_label'],
                   fx['all'][b]['rejected_true'], fx['all'][b]['released_false'],
                   fx['all'][b]['insufficient'], fx['all'][b]['invalid']]
                  for m, fx in n['effects'].items() for a, b, t in [('O', 'X', 'replaced'), ('X', 'Z', 'masked')]]),
        f"这一组有 {n['supported']} 条真例和 {n['refuted']} 条假例。表中后四列为变换后的全组计数。"
        '完整转移方向、分批和仅替换题的统计见[数据表](records.json)。',
        '## 3　逐条依据',
        '中文问题是便于理解的简述。模型接收原始主张和英文材料，未见中文问题和这些判断。'
        'D 是 3B 直判，C 是冻结组合。每行按 O / X / Z 排列。'
        'S 支持，R 反驳，I 证据不足，A 歧义，短横线为无效。条件读法仅供解释。'
        '每条后面的链接对应核读用的原始材料。标为未给模型的条目仅供核对。']
    prev = None
    for c in items:
        p, k = c['category'], c['id']
        if p != prev:
            lines.append('### ' + POINT[p])
            prev = p
        lines.append(f'<a id="r{k}"></a>\n\n#### {k}　{c["title"]}')
        lines.append('核对问题　' + c['prompt'])
        lines.append(f"截点 {c['cutoff']}（{c['basis']}）。原标签 {TEXT[c['truth']]}，"
                     f"完整核读 **{TEXT[c['grade']]}**，条件读法 {TEXT[c['conditional']]}。"
                     + '　'.join(m + ' ' + ' / '.join(c['pred'][m][a] for a in 'OXZ') for m in 'DC'))
        lines.append(c['summary'] + f" [查看英文摘记](inspection.html#r{k})")
        ref = []
        for v in c['citations']:
            extra = '，未给模型' if not v['early'] else ''
            link = f" · [日期依据]({v['dated_by']})" if v.get('dated_by') else ''
            ref.append(f"- [{v['name']}]({v['url']}){link}（{v['date']}{extra}）")
        lines.append('\n'.join(ref))
    lines.append('[返回主报告](REPORT.md) · [交互查阅英文摘记](inspection.html#records) · '
                 '[首批摘记](sources.json) · [追加摘记](sources_remainder.json)')
    return '\n\n'.join(lines) + '\n'


def evidence_grid(data):
    from .binding_score import check, score
    check(data)
    stats = score(data)['all']
    items = []
    for v in read(OUT / 'key_pairs.json'):
        pair = data['cases'][v['id']]
        groups = {s: {m: {k: LABEL[values[s][m]] for k, values in pair.items()}
                      for m in 'DC'} for s in ('X', 'AB', 'BA')}
        items.append(dict(source=v['id'], keys=v['keys'], values=v['values'], title=v['title'],
                          kind=v['kind'], results=groups))
    return dict(items=items, tables={a: stats[a] for a in ('X', 'AB', 'BA')})


def payload(rows, dated, score, cross, bounds, cov, prefixes, probes):
    from . import references, pair_read
    panels = separate(rows)
    pairs = selected_both(panels['binary'])
    notes = read(OUT/'pair_read.json')['cases']
    strata = references.score(pairs)['n1']
    recheck = {str(k): pair_read.subset(pairs, notes, k)[0] for k in (2, 3)}
    intervals = {}
    for group in ('main', 'binary', 'extra'):
        intervals[group] = {}
        for key, val in score[group]['primary'].items():
            z = val['pair']
            intervals[group][key] = dict(group=z['delta_ci95'], row=z['delta_ci95_per_row'])
        if group != 'extra':
            for key, val in score[group]['joint'].items():
                require(val['evidence_and_right'] + val['right_without_match'] ==
                        score[group]['methods'][key]['correct'], 'Wrong joint count')
    return dict(cards=cards(dated), probes=evidence_grid(probes),
                voting=strata, recheck=recheck, intervals=intervals,
                limits={g: {a: {k: z[k] for k in ('upper', 'min_fp', 'safe_upper')}
                            for a, z in items.items() if a != 'dual'}
                        for g, items in read(OUT/'score_limits.json').items()
                        if g in ('main', 'binary')},
                joint={g: {k: val['evidence_and_right'] for k, val in score[g]['joint'].items()}
                       for g in ('main', 'binary')},
                metrics={key: score[key]['methods'] for key in ('main', 'extra', 'binary')},
                nei=score['nei'],
                labels={group: [{k: LABEL[p] for k, p in x['pred'].items()} |
                                {'y': LABEL[x['truth']]} for x in seq] for group, seq in panels.items()},
                passed=dict(main=score['news_numeric_pass'], binary=score['climate_numeric_pass']),
                prefix={k: {LABEL[t]: [e['top'].get('R', 0) for e in d.values()]
                            for t, d in v.items()} for k, v in prefixes.items()},
                mix={k: {m: {s: v[s] for s in ('n', 'original', 'as_labeled', 'all_four', 'calls')}
                         for m in 'DC' for v in [cross[k][m]['whole']]} for k in ('0', '2', '3')},
                bounds={g: {k: bounds[g]['ranges']['three'][k]['any_right'] for k in ('D', 'C', 'DC')}
                        for g in ('main', 'binary')},
                hits=dict(main=[cov['news']['arms'][a]['all']['aligned'] for a in 'OHP'],
                          binary=[cov['climate']['actual'][a]['all']['hit'] for a in 'BHP']))


def html(data):
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(',', ':'))
    safe = raw.replace('&', r'\u0026').replace('<', r'\u003c').replace('>', r'\u003e')
    template = TEMPLATE.read_text(encoding='utf-8')
    require(template.count('@@PAYLOAD@@') == 1, 'Missing payload')
    return template.replace('@@PAYLOAD@@', safe)


def emit(name, source, create):
    path = OUT/name
    if create:
        with path.open('xb') as stream:
            stream.write(source.encode('utf-8'))
    require(path.read_bytes() == source.encode('utf-8'), 'Unexpected report bytes: ' + name)


def build(create=False):
    data = payload(public(), opened()[0], *(read(OUT / (key + '.json')) for key in
                   ('metrics', 'crossed', 'ranges', 'coverage', 'prefix', 'binding_cases')))
    emit('RECORDS.md', bibliography(data['cards'], read(OUT/'records.json')), create)
    emit('inspection.html', html(data), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    build(cli.parse_args().create)
