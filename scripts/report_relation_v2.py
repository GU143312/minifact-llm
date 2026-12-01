"""Publish compact evidence for the frozen format and classification gates."""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from next_eval.common import read, require, sha, write_new


def public_report(directory, output):
    metrics = read(directory/'metrics.json')
    registration = read(directory/'registration.json')
    historical = read(ROOT/'reports/relation_check_20261201/verification.json')
    historical_path = directory.parent/'relation_check_20261201/development.run.json'
    require(sha(historical_path) == historical['run_sha256'], 'Historical trace hash differs')
    original = {r['id']:r['arms']['D']['generation'] for r in read(historical_path)['results']}
    records = metrics['ledger']
    require(len(records) == len({r['id'] for r in records}) == 120, 'Incomplete ledger')
    require(sum(r['agent_guard'] for r in records) == 14 and sum(r['opportunity'] for r in records) == 13,
            'Diagnostic strata differ')
    baseline_differences = []
    for row in records:
        previous = original[row['id']]
        current = read(directory/'development'/row['id']/'D/result.json')['generation']
        for field in ('messages','prompt_input_ids','generated_token_ids','mean_label_token_logprob'):
            if current[field] != previous[field]:
                baseline_differences.append([row['id'],field])

    counts = {}
    for arm in ('D','C','R'):
        counts[arm] = {
            'correct_samples':sum(r[arm] == r['gold'] for r in records),
            'false_negatives_supported':sum(r[arm] == 'SUPPORTED' and r['gold'] == 'REFUTED' for r in records),
            'missed_errors_including_abstentions':sum(r[arm] != 'REFUTED' and r['gold'] == 'REFUTED' for r in records),
            'false_positives':sum(r[arm] == 'REFUTED' and r['gold'] == 'SUPPORTED' for r in records)}
        require(all(metrics['arms'][arm][k] == v for k,v in counts[arm].items()), 'Classification recount differs')
    paired = metrics['paired']['R-D']
    repaired = [r['id'] for r in records if r['R'] == r['gold'] and r['D'] != r['gold']]
    harmed = [r['id'] for r in records if r['R'] != r['gold'] and r['D'] == r['gold']]
    require(paired['candidate_only_correct'] == len(repaired) and paired['baseline_only_correct'] == len(harmed),
            'Paired count differs')
    traces = {}
    for stage, expected_calls in [('synthetic',96),('development',600)]:
        journals = sorted((directory/stage).glob('*/*/call_*.json'))
        require(len(journals) == expected_calls, 'Unexpected call count')
        traces[stage] = {p.relative_to(directory/stage).as_posix():sha(p) for p in journals}
    checked = {'recount':counts, 'paired_corrected':repaired,'paired_harmed':harmed,
               'historical_D_trace_differences':baseline_differences}
    guard_binary = [r['id'] for r in records if r['agent_guard'] and r['R'] in ('SUPPORTED','REFUTED')]
    require(guard_binary == metrics['guard_binary'], 'Guard recount differs')
    r, d, c = [counts[a] for a in ('R','D','C')]
    checks = {'net_correct_at_least_6':r['correct_samples']-d['correct_samples'] >= 6,
              'R_strictly_more_accurate_than_C':r['correct_samples'] > c['correct_samples'],
              'at_most_2_correct_cases_harmed':len(harmed) <= 2,'zero_binary_on_14_guard_cases':not guard_binary,
              'false_negative_rate_no_increase':r['false_negatives_supported'] <= d['false_negatives_supported'],
              'missed_error_rate_including_abstentions_no_increase':r['missed_errors_including_abstentions'] <= d['missed_errors_including_abstentions'],
              'false_positive_rate_no_increase':r['false_positives'] <= d['false_positives']}
    require(all(metrics['decision']['checks'][k] == v for k,v in checks.items()), 'Gate recount differs')
    checked['all_seven_accuracy_gates_recounted'] = True
    checked['guard_binary'] = guard_binary
    require(metrics['counts']['tokenizer_replayed_calls'] == 600 and
            metrics['format_gate']['counts']['tokenizer_replayed_calls'] == 96,'Token replay incomplete')

    # Publish both requested dimensions of the experiment: mechanics and decisions.
    require(not output.exists(), 'Output exists')
    write_new(output/'registration.json', registration)
    write_new(output/'format_gate.json', metrics['format_gate'])
    write_new(output/'metrics.json', {k:v for k,v in metrics.items() if k != 'ledger'})
    write_new(output/'predictions.json', records)
    write_new(output/'verification.json', checked)
    write_new(output/'call_hashes.json', traces)
    gate = metrics['decision']
    format_counts = metrics['citations']
    sections = [
        '# MiniFact 关系卡格式修复与重新实验', '',
        f"在 24 个合成样例中，两种方法各交付 24 张有效关系卡，48 次最终裁决均成功解析。"
        f"随后在已曝光的 120 条新闻主张上重跑 D、C、R。通用关系卡 C 有 {format_counts['C']['valid']}/120 张有效，"
        f"详细核对 R 有 {format_counts['R']['valid']}/120 张有效。", '',
        '本次将语法约束用于关系卡生成。模型依次选择证据关系、最多四个已有 QA 编号及六个检查结果，程序将这些选择转为带字段名的 JSON。'
        '最终裁决仍使用原始完整证据。24 个合成输入由八种虚构主张模式和三种证据数量交叉构成，衡量格式传输。', '',
        '| 方法 | 正确 / 120 | 准确率 | 严格漏报 / 60 | 含弃答未检出 / 60 | 误报 / 60 | 二元覆盖 | 调用数 | 生成耗时 |',
        '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for a in ('D','C','R'):
        v = metrics['arms'][a]
        cost = metrics['costs'][a]
        sections.append(f"| {a} | {v['correct_samples']} | {v['accuracy']:.1%} | {v['false_negatives_supported']} | "
                        f"{v['missed_errors_including_abstentions']} | {v['false_positives']} | {v['binary_coverage']:.1%} | "
                        f"{cost['generation_calls']} | {cost['total_elapsed_seconds']:.1f} 秒 |")
    sections += ['', '严格漏报指将错误主张判为真。含弃答未检出涵盖所有未判为假的错误主张。误报指将正确主张判为假。'
                 '整条准确率的分母包含所有弃答。', '',
                 '| 比较 | 净增正确数 | 准确率差（百分点） | 配对 95% 区间（百分点） |',
                 '|---|---:|---:|---:|']
    for key,v in metrics['paired'].items():
        sections.append(f"| {key} | {v['candidate_only_correct']-v['baseline_only_correct']:+d} | "
                        f"{100*v['accuracy_gain']:+.2f} | [{100*v['ci95'][0]:+.2f}, {100*v['ci95'][1]:+.2f}] |")
    opp_fixed = sum(r['opportunity'] and r['corrected'] for r in records)
    sections += ['', '配对区间采用按真假类别分层的 bootstrap，重复 10,000 次，seed 42。', '',
                 f'R 相对 D 修复 {len(repaired)} 条，改坏 {len(harmed)} 条。此前 Agent 指出的 13 个候选修复点中，'
                 f'有 {opp_fixed} 条转为正确。14 条原先因缺证据或歧义而弃答的样本中，有 {len(guard_binary)} 条被 R 改判为真假。', '',
                 f'R 与 C 有 {sum(r["R"] != r["C"] for r in records)} 条最终判决不同。'
                 f'R 在 {format_counts["R"]["valid"]} 张有效卡中有 {format_counts["R"]["empty"]} 张未引用具体 QA。'
                 f'C 的相应数字为 {format_counts["C"]["empty"]}/{format_counts["C"]["valid"]}。'
                 '引用编号的有效性由解码规则保证，引用能否证明结论仍需结合原文判断。', '',
                 '| 验收条件 | 结果 |', '|---|---|']
    titles = {'net_correct_at_least_6':'R 比 D 净增至少 6 条','R_strictly_more_accurate_than_C':'R 准确率高于 C',
              'at_most_2_correct_cases_harmed':'最多改坏 2 条','zero_binary_on_14_guard_cases':'14 条受观察弃答均保留',
              'false_negative_rate_no_increase':'严格漏报不增加','missed_error_rate_including_abstentions_no_increase':'含弃答未检出不增加',
              'false_positive_rate_no_increase':'误报不增加','baseline_reproduced':'D 复现历史判决',
              'development_format_stable':'新闻样本两臂格式有效率均至少 95%'}
    for k,v in gate['checks'].items():
        sections.append(f"| {titles[k]} | {'通过' if v else '未通过'} |")
    relation_labels = {'supports':'SUPPORTED', 'contradicts':'REFUTED', 'unresolved':'NOT_ENOUGH_INFO'}
    sections += ['', '| 方法 | 有效卡 | 卡面关系命中数据标签 | 最终判决与卡面关系一致 | 最终判决与 D 不同 |',
                 '|---|---:|---:|---:|---:|']
    for a in ('C','R'):
        valid = [row for row in records if row['cards'][a] is not None]
        card_correct = sum(relation_labels[row['cards'][a]['relation']] == row['gold'] for row in valid)
        follows = sum(relation_labels[row['cards'][a]['relation']] == row[a] for row in valid)
        changed = sum(row[a] != row['D'] for row in records)
        sections.append(f'| {a} | {len(valid)} | {card_correct} | {follows} | {changed} |')
    sections += ['', '上表按实际生成的关系统计。两次输出一致可能来自同一模型对同一证据的相似判断，因果归因还需要单独对照。']
    sections += ['', '| 关系卡 | supports | contradicts | unresolved |', '|---|---:|---:|---:|']
    for a in ('C','R'):
        freq = [sum(bool(row['cards'][a]) and row['cards'][a]['relation'] == choice for row in records)
                for choice in relation_labels]
        sections.append(f'| {a} | {freq[0]} | {freq[1]} | {freq[2]} |')
    if all(row['cards'][a] and row['cards'][a]['relation'] == 'supports' for row in records for a in ('C','R')):
        sections += ['', '**240 张新闻卡全部选择 supports。** 关系字段在样本间没有变化。'
                     'C 与 R 的引用和六项检查仍可变化。最终裁决同时读取完整 QA 和卡片，'
                     '这次比较无法把净增的正确答案归因于关系字段。词面偏好、逐 token 约束和提示措辞各自的影响有待区分。']
    samples = {row['id']:row for row in read(ROOT/'data/pipeline_repair_v1/test.inputs.json')}
    for category, ids in [('修复',repaired),('改坏',harmed)]:
        if ids:
            row = next(r for r in records if r['id'] == ids[0])
            source = samples[row['id']]
            sections += ['', f"按冻结顺序取第一条{category}案例 **{row['id']}**。原句为 “{source['text']}”。"
                         f"基准标签为 {row['gold']}，D 判为 {row['D']}，R 判为 {row['R']}。"]
            card = row['cards']['R']
            if card:
                refs = ', '.join(card['evidence_ids']) or '空'
                sections.append(f"R 卡面给出 {card['relation']}，引用编号为 {refs}。")
    sections += ['',f"开发验收{'通过，可准备新的 200 条验证' if gate['passed'] else '未通过，本次实验在开发阶段结束'}。"
                 f"R 距 80% 准确率目标还需 {max(0,96-counts['R']['correct_samples'])} 条净改善。", '',
                 '本轮在固定 Qwen2.5-3B-Instruct 上使用约束解码。所有语法合法的位置仍由模型选择，引用内容和语义判断可能有误。'
                 '可比较同预算 C 与 R 来估计详细清单对这批样本的影响。此前用这批样本诊断过错误，独立新样本上的效果仍待检验。', '',
                 '逐条输出保留每张卡的引用编号与六项具名检查。运行指标包括六个维度各自的输出频数、空引用数、'
                 '标签平均 log-probability、token 数和显存。事实召回、限定保留的语义正确性以及字符位置需要单独评估。', '',
                 '[逐条卡片与判决](predictions.json) · [指标](metrics.json) · [复算](verification.json) · '
                 '[冻结登记](registration.json) · [实验协议](../../docs/RELATION_FORMAT_V2.md)', '']
    (output/'REPORT.md').write_bytes('\n'.join(sections).encode('utf-8'))
    write_new(output/'publication.json', {'artifacts_sha256':{p.name:sha(p) for p in sorted(output.iterdir())},
              'report_script_sha256':sha(__file__), 'raw_run_sha256':metrics['development_sha256']})


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('directory',type=Path)
    p.add_argument('output',type=Path)
    args = p.parse_args()
    public_report(args.directory, args.output)
