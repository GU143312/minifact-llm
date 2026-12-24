"""Export compact diagnostic artifacts and readable tables after the strict audit."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from next_eval.common import now, read, require, sha, write_new
from scripts.relation_semantic import same_or_new
from relation_semantic_diagnostic import LABEL_MAP

NAMES = {'supports': '支持', 'contradicts': '反驳', 'unresolved': '证据不足',
         'SUPPORTED': '支持', 'REFUTED': '反驳', 'NOT_ENOUGH_INFO': '证据不足'}
DIMENSIONS = {'entity': '主体', 'time': '时间', 'quantity_unit': '数量/单位',
              'negation': '否定', 'scope': '范围', 'attribution': '归因'}


def fraction(item):
    return f'{item["correct"]}/{item["total"]}' if item['total'] else '不适用'


def export(directory, destination):
    reg, run, metrics = (read(directory/name) for name in ('registration.json', 'run.json', 'metrics.json'))
    require(metrics['run_sha256'] == sha(directory/'run.json'), 'Run hash mismatch')
    require(metrics['registration_sha256'] == sha(directory/'registration.json'), 'Registration hash mismatch')
    require(metrics['audit_counts']['generation_calls'] == 368, 'Incomplete audit')
    for name in ('registration.json', 'metrics.json'):
        same_or_new(destination/name, read(directory/name))
        require(sha(destination/name) == sha(directory/name), 'Export bytes differ')
    same_or_new(destination/'inputs.json', reg['inputs'])
    same_or_new(destination/'expectations.json', reg['expectations'])
    refs = {r['id']: r for r in reg['expectations']}
    lookup = {r['id']: r for r in reg['inputs']}
    primary = [r for r in metrics['ledger'] if r['kind'] == 'primary']
    lines = ['# 关系检查语义诊断', '',
        '本轮回答：当前关系卡是否会随证据的关键差异改变，以及这种改变能否传递给最终判定。', '',
        f'冻结时间（UTC）：`{reg["created_at_utc"]}`；完成时间（UTC）：`{run["completed_at_utc"]}`。',
        f'分支：`codex/pipeline-repair-20261130`；冻结模型：`{reg["model"]["model_id"]}`，revision `{reg["model"]["model_revision"]}`。',
        'FP16/eager，greedy，seed 42；映射上限 64 token，最终判定上限 16 token。', '',
        '24 条主样例来自 8 组虚构记录，每组固定同一个主张，分别给支持、反驳、证据不足的证据；'
        '另有 8 条中性措辞变化和 8 条证据顺序变化，共 40 条输入、368 次调用。'
        '预期答案由 Agent 在运行前编写并冻结，未经过独立人工裁决，不能作为真实新闻准确率。', '',
        'D 是直接判定；C 是通用关系卡；R 是带关系检查清单的关系卡。'
        'R1/R2 仅轮换提示词中三种关系的列举顺序。'
        'L0/L1/L2 只输出关系，并明确解释三种关系含义；它们同时改变了任务复杂度和提示词，不能隔离为单一机制的改进。', '',
        '## 1. 是否识别证据与主张的关系', '',
        '| 条件 | 支持正确 | 反驳正确 | 证据不足正确 | 三条全对的组 | 输出分布 |',
        '|---|---:|---:|---:|---:|---|']
    for arm, item in metrics['primary'].items():
        if arm == 'D':
            continue
        scores = [fraction(item['relation_by_class'][r]) for r in LABEL_MAP]
        distribution = '、'.join(f'{NAMES[k]} {v}' for k, v in item['relation_distribution'].items())
        lines.append(f'| {arm} | '+ ' | '.join(scores)+f' | {fraction(item["complete_triplets"])} | {distribution} |')
    lines += ['', '三条全对要求同一主张在三种证据下都判对，恒定输出同一种关系得 0/8。', '',
        '## 2. 是否标出关键条件', '',
        '仅统计每条样例预先指定的关键维度。部分缺失信息允许多个合理状态，见 `expectations.json`；'
        '“主体/时间不匹配”可能意味着证据不足，并不自动意味着主张错误。', '',
        '| 关键维度 | C 可接受 | R 可接受 |', '|---|---:|---:|']
    for dim, label in DIMENSIONS.items():
        lines.append(f'| {label} | {fraction(metrics["primary"]["C"]["critical_checks_by_dimension"][dim])} | '
                     f'{fraction(metrics["primary"]["R"]["critical_checks_by_dimension"][dim])} |')
    lines += ['', '此项衡量条件检查，不是主张抽取的事实召回率或引文位置正确率。', '',
        '## 3. 最终判定与关系卡是否一致', '',
        '| 条件 | 支持正确 | 反驳正确 | 证据不足正确 | 卡与判定冲突 | 卡对但判定错 | 卡错但判定对 |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for arm in ('D', 'C', 'R', 'R1', 'R2'):
        item = metrics['primary'][arm]
        scores = [fraction(item['final_by_class'][r]) for r in LABEL_MAP]
        extras = [str(item[k])+'/24' if arm != 'D' else '不适用' for k in
                  ('card_final_conflicts', 'correct_card_wrong_final', 'wrong_card_correct_final')]
        lines.append(f'| {arm} | '+' | '.join(scores+extras)+' |')
    lines += ['', '这些是行为一致性计数，不能单凭一致或不一致断言最终判定是否因果性地使用了卡片。', '',
        '## 4. 稳定性与选项顺序', '',
        '| 扰动 | 条件 | 关系不变 | 关系两次都对 | 判定不变 | 判定两次都对 |',
        '|---|---|---:|---:|---:|---:|']
    for kind, items in metrics['invariance'].items():
        for arm, item in items.items():
            values = [fraction(item[k]) if k in item else '不适用' for k in
                      ('relation_unchanged', 'relation_both_correct', 'verdict_unchanged', 'verdict_both_correct')]
            lines.append(f'| {"中性改写" if kind == "paraphrase" else "证据换序"} | {arm} | '+' | '.join(values)+' |')
    lines += ['', '中性改写保留了关键证据句的原文，仅改变外层措辞与无关句；不能外推为任意同义改写鲁棒性。', '',
        '| 控制组 | 三个顺序都一致 | 三个顺序都正确 | 各顺序选择首个选项 |', '|---|---:|---:|---|']
    for arm, item in metrics['order_controls'].items():
        lines.append(f'| {arm} | {fraction(item["all_orders_agree"])} | {fraction(item["all_orders_correct"])} | '
                     + ' / '.join(str(x) for x in item['first_listed_option_selected'])+'（各 24 条） |')
    lines += ['', '顺序依次为：支持→反驳→证据不足；反驳→证据不足→支持；证据不足→支持→反驳。'
        '只改变提示中的枚举顺序，语法允许集合及 token ID 保持不变。', '',
        '## 5. 独立验收项', '', '| 验收项 | 结果 |', '|---|---|']
    for name, passed in metrics['diagnostic_gates'].items():
        lines.append(f'| {name} | {"达到" if passed else "未达到"} |')
    lines += ['', '不合成一个通过率；稳定但错误的输出不会被解释为理解正确。', '',
        '## 6. 日志、成本与分数', '',
        f'已审计 {metrics["audit_counts"]["generation_calls"]} 次调用；'
        f'{metrics["audit_counts"]["grammar_and_first_step_audited"]} 次映射完成语法路径和首 token 分数检查。'
        '逐次核验提示词隔离、tokenizer 回放、EOS、生成上限、原始日志、分数均值、冻结哈希。'
        '这些检查不等于独立重算全部模型 forward。', '',
        '| 条件 | 实际调用 | 生成耗时/秒 | 平均 logprob |', '|---|---:|---:|---:|']
    costs = {}
    for result in run['results']:
        for arm, value in result['arms'].items():
            item = costs.setdefault(arm, {'calls': 0, 'seconds': 0, 'logprobs': []})
            item['calls'] += len(value['calls'])
            item['seconds'] += value['elapsed_seconds']
            item['logprobs'].extend(t['raw_logprob'] for c in value['calls'] for t in c['generation']['token_trace'] if not t['special'])
    for arm in ('D', 'C', 'R', 'R1', 'R2', 'L0', 'L1', 'L2'):
        item = costs[arm]
        lines.append(f'| {arm} | {item["calls"]} | {item["seconds"]:.1f} | {sum(item["logprobs"])/len(item["logprobs"]):.4f} |')
    lines += ['', '平均 logprob 按该条件所有实际生成的非特殊 token 加权，包含关系卡与最终判定。'
        '不同条件输出长度和任务不同，这个分数不是准确率，也不是经过校准的事实概率。'
        '耗时仅累加生成阶段，不包含加载、读写与审计。', '',
        f'原始日志和完整 token trace：`{directory.as_posix()}`。',
        '仓库仅保存小型协议、输入、预期、指标和报告；未包含共享计划文档或私人核对原件。', '',
        '## 7. 逐组检查', '']
    final_values = [value['verdict'] for result in run['results'] for arm, value in result['arms'].items()
                    if not arm.startswith('L')]
    lines.insert(lines.index('## 7. 逐组检查'),
                 f'最终判定可解析：{sum(v is not None for v in final_values)}/{len(final_values)}。\n')
    for group in dict.fromkeys(r['group'] for r in primary):
        subset = [r for r in primary if r['group'] == group]
        lines += [f'### {group}', '', lookup[subset[0]['id']]['text'], '',
            '| 预期 | 关键证据 | R 关系 | R 关键检查 | R 判定 | D 判定 | L0 关系 |',
            '|---|---|---|---|---|---|---|']
        for row in subset:
            outputs = row['outputs']
            values = [NAMES[row['relation']], row['target_answer'], NAMES[outputs['R']['relation']],
                      row['critical_dimension']+': '+outputs['R']['card']['checks'][row['critical_dimension']],
                      NAMES.get(outputs['R']['verdict'], '解析失败'), NAMES.get(outputs['D']['verdict'], '解析失败'),
                      NAMES[outputs['L0']['relation']]]
            lines.append('| '+' | '.join(v.replace('|', '\\|') for v in values)+' |')
        lines += ['', '证据不足项依据：'+subset[-1]['rationale'], '']
    probe_case = next(r for r in run['results'] if r['id'] == 'sem-01-1')
    lines += ['## 8. 原始分数例子', '',
        '主张说 Aster archive 在 Lume，证据明确说它在 Varo、而不在 Lume。'
        '预期为反驳。下表只比较三个候选关系的首 token 原始 logprob；'
        '不是完整标签序列概率，各标签分词长度也不同。', '',
        '| 条件 | 输出关系 | supports 首 token | contradicts 首 token | unresolved 首 token |',
        '|---|---|---:|---:|---:|']
    token_ids = read(directory/'session.json')['relation_token_ids']
    for arm in ('R', 'R1', 'R2', 'L0', 'L1', 'L2'):
        result = probe_case['arms'][arm]
        probe = result['calls'][0]['generation']['first_step_probe']['raw_logprobs']
        scores = [f'{probe[str(token_ids[r][0])]:.5f}' for r in LABEL_MAP]
        lines.append(f'| {arm} | {NAMES[result["relation"]]} | '+' | '.join(scores)+' |')
    lines += ['', '这里只确认实际选择符合允许 token 中的 greedy 最大值。'
        '不能仅凭这个例子将所有偏差归因于分词长度、模板模仿或某一层实现。', '']
    # Exploratory analysis of already registered outputs, not an extra acceptance
    # criterion. The final judge never sees the differing mapper prompt.
    matched = []
    for result in run['results']:
        if refs[result['id']]['kind'] != 'primary':
            continue
        for left, right in (('R', 'R1'), ('R', 'R2'), ('R1', 'R2')):
            a, b = result['arms'][left], result['arms'][right]
            card_a, card_b = a['relation_card'], b['relation_card']
            if card_a['relation'] == card_b['relation']:
                continue
            if {k:v for k,v in card_a.items() if k != 'relation'} != {k:v for k,v in card_b.items() if k != 'relation'}:
                continue
            message_a = json.loads(a['calls'][-1]['generation']['messages'][1]['content'])
            message_b = json.loads(b['calls'][-1]['generation']['messages'][1]['content'])
            message_a['untrusted_relation_card'].pop('relation')
            message_b['untrusted_relation_card'].pop('relation')
            require(message_a == message_b, 'Matched final payload differs outside relation')
            require(a['calls'][-1]['generation']['messages'][0] == b['calls'][-1]['generation']['messages'][0],
                    'Matched final system prompt differs')
            matched.append({'id': result['id'], 'arms': [left, right],
                            'relations': [card_a['relation'], card_b['relation']],
                            'finals': [a['verdict'], b['verdict']], 'changed': a['verdict'] != b['verdict']})
    supplemental = {'analysis': 'Exploratory post-registration analysis; not a frozen acceptance gate.',
                    'run_sha256': sha(directory/'run.json'), 'matched_final_payload_pairs': matched,
                    'eligible_pairs': len(matched), 'final_changed': sum(x['changed'] for x in matched)}
    same_or_new(destination/'supplementary.json', supplemental)
    lines += ['## 9. 下游是否受首行关系影响：探索性核对', '',
        '本项在运行开始后增加，仅分析已注册的调用，不增加模型调用，也不加入验收门槛。'
        '在 R/R1/R2 的两两对照中，仅保留最终判定的全部输入完全相同、唯独卡片 relation 不同的配对。'
        '映射器提示词不会传给最终判定器；其他字段不同的配对排除。', '',
        f'符合这个条件的配对有 {len(matched)} 对（来自 {len({x["id"] for x in matched})} 条样例），'
        f'其中 {sum(x["changed"] for x in matched)} 对的最终判定发生变化。'
        '每条样例最多贡献三对，不能把这些配对当作独立样本。', '',
        '这能检查首行关系对这些固定输入的判定影响；即使输出不变，也不能证明模型从未读取卡片、'
        '其他检查字段没有作用，或所有新闻上都不存在影响。详见 `supplementary.json`。', '']
    report = '\n'.join(lines)+'\n'
    target = destination/'REPORT.md'
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        require(target.read_text(encoding='utf-8') == report, 'Existing report differs')
    else:
        target.write_text(report, encoding='utf-8', newline='\n')
    return target


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory', required=True, type=Path)
    parser.add_argument('--destination', required=True, type=Path)
    args = parser.parse_args()
    print(export(args.directory, args.destination))
