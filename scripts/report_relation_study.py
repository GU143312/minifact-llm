"""Independently verify and publish a completed relation study, without inference."""
import argparse
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import relation_study as study
from accuracy_backend import decision_from_generation
from next_eval.common import read, sha, require, write_new, now
from next_eval.runner import order
from scripts.report_layer_study import public_paths


def verify(runtime):
    reg = read(runtime/'registration.json')
    run = read(runtime/'development.run.json')
    metrics = read(runtime/'development.metrics.json')
    rows = study.validate(reg)
    require(metrics['audit']['run_sha256'] == sha(runtime/'development.run.json'), 'Metrics/run binding differs')
    require(metrics['audit']['registration_sha256'] == sha(runtime/'registration.json'), 'Metrics/registration binding differs')
    require(reg['created_at_utc'] <= run['created_at_utc'] <= run['completed_at_utc'] <= metrics['created_at_utc'], 'Timing differs')
    gold = {r['id']: r['gold']['verdict'] for r in read(ROOT/reg['gold_file'])['samples']}
    prior = {r['id']: r['arms']['D'] for r in read(reg['prior_run'])['results']}
    reference = {r['id']: r for r in read(ROOT/(study.AUDIT+'summary.json'))['ledger']}
    guard = {i for i, r in reference.items() if r['outcome'] == 'abstention' and r['evidence_bucket'] in ('insufficient', 'ambiguous')}
    require(len(guard) == 14, 'Wrong guard census')
    tallies = {a: Counter() for a in study.ARMS}
    journal = runtime/'development.run.journal'
    session = read(journal/'session.json')
    require(all(run[k] == v for k, v in session.items()), 'Journal session differs')
    file_hashes = {'session.json': sha(journal/'session.json')}
    harms = []; guard_binary = []; corrections = []; mismatch = []
    index = 0; generations = 0; max_baseline_score_delta = 0.0
    fallback_calls = 0; fallback_token_mismatches = []
    require([r['id'] for r in run['results']] == [r['id'] for r in rows], 'Run census differs')
    require([r['id'] for r in metrics['ledger']] == [r['id'] for r in rows], 'Ledger census differs')
    for original, row, ledger in zip(rows, run['results'], metrics['ledger']):
        i = row['id']; label = gold[i]
        require(ledger['gold'] == label and ledger['historical_D'] == prior[i]['verdict'], 'Ledger labels differ')
        original_payload = {'statement': original['text'], 'context': original['context'],
                            'evidence': [{'id': f'E{k+1}', 'question': q['question'], 'answer': q['answer']}
                                         for k, q in enumerate(original['evidence'])]}
        require(list(row['arms']) == order(study.ARMS, index//3), 'Arm order differs')
        for a in row['arms']:
            r = row['arms'][a]; stats = tallies[a]
            folder = journal/f'arm_{index:03d}'
            require(read(folder/'binding.json') == {'index': index, 'id': i, 'arm': a}, 'Journal binding differs')
            require(read(folder/'result.json') == r, 'Journal result differs')
            paths = sorted(folder.glob('call_*.json'))
            require([p.name for p in paths] == [f'call_{k:03d}.json' for k in range(1 if a == 'D' else 2)], 'Call census differs')
            require({p.name for p in folder.iterdir()} == {'binding.json', 'result.json', *[p.name for p in paths]}, 'Unexpected journal artifact')
            times, peaks = [], []
            for k, p in enumerate(paths):
                stored = read(p); g = stored['generation']; role = stored['role']
                expected_role = 'feedback' if a != 'D' and k == 0 else 'decision'
                require(role == expected_role, 'Journal role differs')
                expected = decision_from_generation(g)['generation'] if role == 'decision' else g
                require(r['calls'][k] == {'role': role, 'generation': expected}, 'Raw journal call differs')
                request = json.loads(g['messages'][1]['content'])
                expected_request = dict(original_payload)
                if a != 'D' and role == 'decision' and r['relation_card']['valid']:
                    expected_request['untrusted_relation_card'] = r['relation_card']['card']
                require(request == expected_request, 'Full input/card projection differs')
                require(g['generation_params']['max_new_tokens'] == (64 if role == 'feedback' else 16), 'Call budget differs')
                times.append(stored['elapsed_seconds']); peaks.append(stored['peak_cuda_allocated_bytes'])
                stats['generation_calls'] += 1
                stats['prompt_tokens'] += len(g['prompt_input_ids'])
                stats['generated_tokens_including_eos'] += len(g['generated_token_ids'])
                stats['truncated_calls'] += not g['ended_with_eos']
                generations += 1
            require(math.isclose(sum(times), r['elapsed_seconds'], abs_tol=1e-9) and max(peaks) == r['peak_cuda_allocated_bytes'], 'Journal cost differs')
            require(ledger[a] == r['verdict'], 'Ledger prediction differs')
            p = r['verdict']; binary = p in ('SUPPORTED', 'REFUTED')
            stats['correct'] += p == label
            stats['binary'] += binary
            stats['fn'] += label == 'REFUTED' and p == 'SUPPORTED'
            stats['missed'] += label == 'REFUTED' and p != 'REFUTED'
            stats['fp'] += label == 'SUPPORTED' and p == 'REFUTED'
            for path in folder.glob('*.json'):
                file_hashes[path.relative_to(journal).as_posix()] = sha(path)
            index += 1
        d, r = row['arms']['D']['verdict'], row['arms']['R']['verdict']
        fixed, harmed = d != label and r == label, d == label and r != label
        require(ledger['corrected'] == fixed and ledger['harmed'] == harmed and ledger['agent_guard'] == (i in guard)
                and ledger['agent_opportunity'] == reference[i]['candidate_repair_opportunity'], 'Diagnostic ledger differs')
        if fixed: corrections.append(i)
        if harmed: harms.append(i)
        if i in guard and r in ('SUPPORTED', 'REFUTED'): guard_binary.append(i)
        current = row['arms']['D']['generation']; historical = prior[i]['generation']
        if any(current[k] != historical[k] for k in ('messages', 'prompt_input_ids', 'generated_token_ids', 'raw_response')):
            mismatch.append(i)
        x, y = current.get('mean_label_token_logprob'), historical.get('mean_label_token_logprob')
        if x is not None and y is not None:
            max_baseline_score_delta = max(max_baseline_score_delta, abs(x-y))
        for a in ('C', 'R'):
            candidate = row['arms'][a]
            if candidate['fallback_to_D']:
                fallback_calls += 1
                if candidate['generation']['generated_token_ids'] != current['generated_token_ids']:
                    fallback_token_mismatches.append({'id': i, 'arm': a})
    require(len(run['results']) == 120 and index == 360 and generations == 600, 'Incomplete run')
    require(len(list(journal.glob('arm_*'))) == 360 and not list(journal.rglob('*.pending')), 'Journal incomplete/extra arms')
    require(not list(journal.glob('failure_*.json')), 'Failure ledger requires explicit account')
    for a, t in tallies.items():
        m = metrics['arms'][a]
        for key, value in {'correct_samples': t['correct'], 'accuracy': t['correct']/120,
                           'binary_decisions': t['binary'], 'false_negatives_supported': t['fn'],
                           'missed_errors_including_abstentions': t['missed'], 'false_positives': t['fp'],
                           'false_negative_rate': t['fn']/60, 'missed_error_rate_including_abstentions': t['missed']/60,
                           'false_positive_rate': t['fp']/60}.items():
            require(m[key] == value, 'Independent classification mismatch: '+a+'/'+key)
        for k in ('generation_calls', 'prompt_tokens', 'generated_tokens_including_eos', 'truncated_calls'):
            require(metrics['costs'][a].get(k, 0) == t[k], 'Independent token/call cost mismatch')
    d, c, r = (tallies[a] for a in study.ARMS)
    independently_passed = (r['correct']-d['correct'] >= 6 and r['correct'] > c['correct'] and
                            len(harms) <= 2 and not guard_binary and
                            all(r[k] <= d[k] for k in ('fn', 'missed', 'fp')) and not mismatch)
    require(metrics['decision']['passed'] == independently_passed, 'Gate mismatch')
    require(metrics['harms'] == harms and metrics['guard_binary_ids'] == guard_binary, 'Harm/guard mismatch')
    require([r['id'] for r in metrics['reproduction_mismatches']] == mismatch, 'Reproduction mismatch list differs')
    historical_artifacts = 0
    for manifest in (ROOT/'reports').glob('*/publication.json'):
        if manifest.parent.name.startswith('relation_check_'):
            continue
        for name, digest in read(manifest).get('artifacts_sha256', {}).items():
            require(sha(manifest.parent/name) == digest, 'Historical published artifact changed')
            historical_artifacts += 1
    return {'passed': True, 'checked_at_utc': now(), 'cases': 120, 'arms': 360,
            'generations': generations, 'counts': tallies, 'corrected_ids': corrections,
            'harmed_ids': harms, 'guard_binary_ids': guard_binary,
            'baseline_reproduction_mismatch_ids': mismatch, 'maximum_D_label_logprob_delta': max_baseline_score_delta,
            'fallback_calls': fallback_calls, 'fallback_D_token_mismatches': fallback_token_mismatches,
            'independent_gate_passed': independently_passed, 'historical_sources_unchanged': 69,
            'historical_published_artifacts_unchanged': historical_artifacts,
            'registration_sha256': sha(runtime/'registration.json'), 'run_sha256': sha(runtime/'development.run.json'),
            'metrics_sha256': sha(runtime/'development.metrics.json'), 'journal_files_sha256': file_hashes}


def format_diagnostics(metrics):
    """Post-run shape inspection only: never repair a card or recompute a prediction."""
    result = {'mode': 'post_run_descriptive_format_diagnosis', 'new_model_calls': 0,
              'cards_repaired_or_rescored': False, 'counts': {},
              'limits': 'Violations overlap. These are format counts, not semantic accuracy or a counterfactual gain.'}
    for arm in ('C', 'R'):
        counts = Counter(); examples = []
        for row in metrics['ledger']:
            record = row['cards'][arm]
            counts['cards'] += 1
            counts['accepted_by_frozen_parser'] += record['valid']
            counts['without_eos'] += not record['ended_with_eos']
            try:
                value = json.loads(record['raw_response'])
            except (ValueError, TypeError):
                counts['not_json'] += 1
                continue
            if not isinstance(value, dict):
                counts['not_object'] += 1
                continue
            counts['json_objects'] += 1
            ids = value.get('ids')
            counts['nonempty_all_string_id_list'] += isinstance(ids, list) and bool(ids) and all(type(x) is str for x in ids)
            counts['nonempty_all_integer_id_list'] += isinstance(ids, list) and bool(ids) and all(type(x) is int for x in ids)
            counts['empty_id_list'] += ids == []
            chk = value.get('chk')
            counts['invalid_six_character_check_shape'] += not (isinstance(chk, str) and len(chk) == 6 and set(chk) <= set('AXMUN'))
            if len(examples) < 2:
                examples.append({'id': row['id'], 'raw_response': record['raw_response']})
        result['counts'][arm] = {'counts': counts, 'first_two_examples_in_frozen_order': examples}
    return result


def render(metrics, verification, formats):
    m = metrics; out = ['# 关系核对实验（2026-12-01）', '',
        '**已完成 D/C/R 各 120 条、共 600 次生成。此批 120 条此前已曝光，属于开发评估。**', '',
        '模型保持 Qwen2.5-3B-Instruct 固定 revision、FP16/eager、贪心生成及 seed 42；D 提示与历史完全相同。'
        'C 是通用关系卡对照，R 在同一格式和预算下增加详细关系清单；两者均最多 64 token 关系卡加 16 token 裁决。'
        '两轮都保留完整原句、背景和全部 QA；无效卡丢弃后回退 D 提示，不重试。', '',
        '**本轮首先失败在结构化输出接口：C 有效卡 0/120，R 有效卡 1/120，239/240 张卡未进入增强裁决。'
        '因此当前端到端实现未通过验收，但这不是一次充分启用关系核对组件的语义收益实验，不能据此否定整条关系推理路线。**', '',
        '## 整条分类与风险', '',
        '| 方法 | 答对 / 120 | 准确率 | 严格漏报 / 60 | 含弃答未检出 / 60 | 误报 / 60 | 二元覆盖 |',
        '|---|---:|---:|---:|---:|---:|---:|']
    for a in study.ARMS:
        v = m['arms'][a]
        out.append(f"| {a} | {v['correct_samples']} | {v['accuracy']:.1%} | {v['false_negatives_supported']} | {v['missed_errors_including_abstentions']} | {v['false_positives']} | {v['binary_coverage']:.1%} |")
    out += ['', '严格漏报是错误主张判为正确；含弃答未检出还包括弃答和无效输出；误报是正确主张判为错误。'
            '三项风险分别报告。弃答仍计入准确率分母。', '', '## 配对收益与验收', '',
            '| 比较 | 准确率差 | 95% 配对区间 | 仅候选答对 | 仅基线答对 |', '|---|---:|---:|---:|---:|']
    for key, v in m['paired_comparisons'].items():
        out.append(f"| {key} | {v['accuracy_gain']:+.1%} | [{v['ci95'][0]:+.1%}, {v['ci95'][1]:+.1%}] | {v['candidate_only_correct']} | {v['baseline_only_correct']} |")
    out += ['', '区间使用按类别分层的配对 bootstrap，10,000 次、seed 42。此处只描述已曝光开发集，不证明新样本稳定收益。'
            'C 的正确性向量与 D 相同，区间退化为 [0,0]；不能把它解释成总体效应被证明为零。', '',
            '| 预设门槛 | 结果 |', '|---|---|']
    names = {'net_correct_at_least_6': 'R 比 D 至少净增 6 条', 'R_strictly_more_accurate_than_C': 'R 严格优于同预算 C',
             'at_most_2_correct_cases_harmed': '最多改坏 2 条原答对案例', 'zero_binary_on_14_guard_cases': '14 条缺证据/歧义弃答零强制二元裁决',
             **{k+'_no_increase': n for k, n in zip(study.RISKS, ['严格漏报不增', '含弃答未检出不增', '误报不增'])}}
    for k, passed in m['decision']['checks'].items():
        out.append(f"| {names[k]} | {'通过' if passed else '未通过'} |")
    out += ['', f"D 历史输出复现：{'一致' if m['decision']['baseline_reproduced'] else '存在差异，停止'}。"
            f"80% 绝对准确率目标：{'达到' if m['decision']['absolute_80_percent_met'] else '未达到'}。", '',
            '**阶段决策：'+('开发门槛通过；才可开始准备新的 200 条验证样本，不能宣布已获得稳定收益。' if m['decision']['passed'] else
            '未通过，按冻结协议停止；不启动新 200 条验证、不调整这轮提示或门槛、不将 C 改选为候选。')+'**', '',
            '## 候选修复点与损伤', '']
    opportunity = [r for r in m['ledger'] if r['agent_opportunity']]
    out += [f"此前 Agent 指出的 13 个候选点中，R 答对 {sum(r['R']==r['gold'] for r in opportunity)} 条；"
            f"全体样本共修复 {len(verification['corrected_ids'])} 条、改坏 {len(verification['harmed_ids'])} 条。"
            f"14 条 Agent 定义的证据不足/歧义弃答中，R 给出 {len(verification['guard_binary_ids'])} 条新二元裁决。"
            '这些诊断分层来自先前同一 Agent 评审，不是人工金标准；分层信息未进入模型输入。', '',
            '完整逐条结果见 [predictions.json](predictions.json)，纠错/损伤/守卫案例见 [CHANGES.md](CHANGES.md)。', '',
            '## 关系卡格式和六项检查', '',
            '| 方法 | 有效卡 / 120 | 无效卡 | 未生成 EOS | 引用 QA 次数 |', '|---|---:|---:|---:|---:|']
    for a in ('C', 'R'):
        v = m['cards'][a]
        out.append(f"| {a} | {v['valid']} | {v['invalid']} | {v['truncated']} | {v['cited_qa']} |")
    out += ['', '### 卡住的具体接口', '',
            '输入 QA 使用字符串编号 `E1`、`E2`，协议却要求输出整数 `1`、`2`。'
            'C 有 117 张、R 有 118 张 JSON 卡继续返回字符串编号。冻结解析器按协议拒绝它们，执行了预设回退。'
            '此外，在可解析 JSON 中，C 有 48 张、R 有 52 张的 `chk` 不符合六字符约束；这些问题与编号问题重叠，不能相加当成独立失败数。'
            '另外 3 张不是合法 JSON。全部卡都正常结束，没有 token 截断。', '',
            '本次设计没有先证明 3B 模型能稳定产出这套紧凑格式。单元测试证明了“合规卡可用、违规卡被拒绝”，'
            '不能证明真实模型的格式遵循能力。输入输出编号不一致，加上六字符复合编码，是本轮实现需要纠正的接口设计问题。'
            '本轮不会在看到结果后放宽解析器、转换编号或改提示重跑，也不计算“修一下本来可以多答对”的假成绩。', '',
            f"独立记录显示 {verification['fallback_calls']} 次回退中，有 {len(verification['fallback_D_token_mismatches'])} 次最终 token 与同例 D 不一致。"
            '因此 C 的相同成绩主要反映全部回退；R 只在一个案例真正使用了关系卡，详细清单的语义增益仍未被有效检验。'
            '原始卡与分项格式诊断见 [format_diagnostics.json](format_diagnostics.json)。', '',
            '唯一改变是 MFR-1004：原 D 判 REFUTED，R 的有效卡表示 unresolved，最终改为弃答。'
            '按继承标签，这算一次损伤；但给定 QA 只有法案用途和金额，没有党派投票记录，先前 Agent 也标为证据不足。'
            '这个案例体现了基准标签命中与给定证据充分性的区别，不能凭它断言语义推理变差；原标签和计分保持不变。', '',
            '下一阶段应先另立接口验证协议：统一输入输出编号，简化或明确六项检查的表示，'
            '使用与新闻开发/测试集分离、不含真假标签的合成样例预先验收格式。只有格式稳定后，才值得重新注册准确率实验。'
            '该修订尚未实施；本注册已停止，不消耗新 200 条验证样本。']
    out += ['', '引用仅接受 1–4 个以内的唯一有效 QA 编号，也允许空列表；无效卡全部计入并回退。'
            '以下仅是有效卡的模型输出频数，不是六项语义准确率，不合并为通过率。A/X/M/U/N 分别为对齐/明确不匹配/缺失/不确定/不适用。'
            '不匹配可能是有效反证；编号正确仅证明引用存在，不能证明证据充分。', '',
            '| 方法/维度 | A | X | M | U | N |', '|---|---:|---:|---:|---:|---:|']
    for a in ('C', 'R'):
        for dimension, values in m['cards'][a]['dimensions'].items():
            out.append('| '+a+'/'+dimension+' | '+' | '.join(str(values.get(c, 0)) for c in 'AXMUN')+' |')
    out += ['', '本轮没有抽取原子主张或预测字符位置；事实召回、原子性、限定保留的语义准确率和位置预测准确率没有重新测量。'
            '完整 QA 投影与编号对应通过执行检查，不能替代上述语义指标。', '', '## 调用、耗时与分数', '',
            '| 方法 | 调用数 | 输入 token | 输出 token（含 EOS） | 生成耗时秒 | 峰值 CUDA GiB | 裁决平均 log-probability |',
            '|---|---:|---:|---:|---:|---:|---:|']
    for a in study.ARMS:
        v = m['costs'][a]
        score = m['arms'][a]['score_summaries']['mean_label_token_logprob']['sample_mean_of_label_token_means']
        score_text = '—' if score is None else f'{score:.4f}'
        out.append(f"| {a} | {v['generation_calls']} | {v['prompt_tokens']} | {v['generated_tokens_including_eos']} | {v['total_elapsed_seconds']:.1f} | {v['peak_cuda_allocated_bytes']/2**30:.2f} | {score_text} |")
    out += ['', '耗时是逐次生成测量之和，不含加载、解析、写盘或重放；两次调用预算相同不意味着实际 token 和耗时完全一致。'
            '分数是逐样本生成标签 token 平均值的算术均值，不是真假概率，也不是关系卡 JSON 的平均分数。', '',
            '## 可复查性与边界', '',
            '首次模型生成前冻结精确提示、73 个执行相关文件、数据、运行环境和全部本地模型文件 SHA256。'
            '完整本地预检 377 项通过、零跳过；新增 8 项测试覆盖解析、输入隔离、固定预算、回退、验收与断点恢复。'
            '初次新增测试有一处异常类型断言错误，已在冻结前修正后通过。', '',
            f"独立复算核对 {verification['generations']} 次原始调用、360 个条件结果、120 条输入、风险计数、纠错/损伤及门槛。"
            f"历史 69 个执行文件、{verification['historical_published_artifacts_unchanged']} 个已发布工件保持哈希。"
            '原始模型记录及模型文件保存在 E 盘，公开记录中的机器路径已替换；共享规划文档、私人确认及身份不发布。', '',
            '参见 [registration.public.json](registration.public.json)、[metrics.json](metrics.json)、[verification.json](verification.json)'
            '和 [冻结协议](../../docs/RELATION_CHECK_NEXT_PROTOCOL.md)。原标签及默认方法保持不变。', '']
    return '\n'.join(out)


def publish(runtime, output):
    verification = verify(runtime)
    write_new(runtime/'independent_verification.json', verification)
    metrics = read(runtime/'development.metrics.json')
    reg = read(runtime/'registration.json')
    formats = format_diagnostics(metrics)
    require(not output.exists(), 'Publication exists; no overwrite')
    output.mkdir(parents=True)
    write_new(output/'registration.public.json', public_paths(reg))
    write_new(output/'preflight.json', read(runtime/'preflight.verification.json'))
    write_new(output/'metrics.json', public_paths({k: v for k, v in metrics.items() if k != 'ledger'}))
    write_new(output/'predictions.json', metrics['ledger'])
    write_new(output/'format_diagnostics.json', formats)
    write_new(output/'verification.json', {k: v for k, v in verification.items() if k != 'journal_files_sha256'})
    write_new(output/'journal_manifest.json', {'run_sha256': verification['run_sha256'],
              'files_sha256': verification['journal_files_sha256'], 'raw_records_location': 'external/relation_check_20261201/development.run.journal'})
    (output/'REPORT.md').write_text(render(metrics, verification, formats), encoding='utf-8', newline='\n')
    sources = {r['id']: r for r in read(ROOT/reg['input_file'])}
    changes = ['# 逐条纠错、损伤及守卫裁决', '', '以下在全部开发结果固定后归档，不用于修改候选提示。', '']
    for r in metrics['ledger']:
        if not (r['corrected'] or r['harmed'] or r['id'] in metrics['guard_binary_ids'] or r['agent_opportunity']):
            continue
        tags = [name for field, name in [('corrected', '修复'), ('harmed', '损伤'), ('agent_opportunity', '此前候选修复点')] if r[field]]
        if r['id'] in metrics['guard_binary_ids']: tags.append('守卫案例被二元裁决')
        changes += [f"## {r['id']} — {'；'.join(tags)}", '', sources[r['id']]['text'], '',
                    f"原标签：{r['gold']}；D：{r['D']}；C：{r['C']}；R：{r['R']}。", '',
                    f"先前 Agent 证据类别：{r['agent_evidence_bucket']}。", '',
                    'R 原始关系卡：', '', '```json', r['cards']['R']['raw_response'], '```', '']
    (output/'CHANGES.md').write_text('\n'.join(changes), encoding='utf-8', newline='\n')
    write_new(output/'publication.json', {'created_at_utc': now(),
              'artifacts_sha256': {p.name: sha(p) for p in sorted(output.iterdir())},
              'delivery_sources_sha256': {p: sha(ROOT/p) for p in ('scripts/report_relation_study.py', 'docs/RELATION_CHECK_RUNBOOK.md')},
              'original_registration_sha256': sha(runtime/'registration.json'),
              'run_sha256': verification['run_sha256'], 'private_shared_documents_included': False,
              'candidate_passed_development': metrics['decision']['passed'], 'new_validation_executed': False,
              'original_labels_changed': False, 'default_method_changed': False})
    return {k: v for k, v in verification.items() if k not in ('journal_files_sha256', 'counts')}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(publish(a.runtime, a.output), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
