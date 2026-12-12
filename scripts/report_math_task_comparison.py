"""Bind semantic reviews, compare matched inputs and seal the MATH task report."""
import argparse
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from next_eval.common import read, sha, write_new, require, now
from scripts.math_task_run import D, OLD, PARENT, FILES, EXPECTED_STATE, validate
import math_task_comparison as study
import runtime_integrity as copying

DEST = ROOT / 'reports/math_task_comparison_20261203'


def reviewed(name, registration):
    audit = read(D / name / 'audit.json'); run = read(D / name / 'run.json'); rv = read(D / name / 'review.json')
    require(rv['audit_sha256'] == sha(D / name / 'audit.json') and rv['reviewer'] == 'Agent, nonblind' and rv['human_confirmed'] is False, 'Review provenance')
    require(rv['review_source_sha256'] == sha(ROOT / 'scripts/review_math_task_comparison.py'), 'Review source binding')
    rows = registration['old_cases'] + registration['fresh_cases']
    require(set(rv['cases']) == {x['id'] for x in rows}, 'Review census')
    require(audit['run_sha256'] == sha(D / name / 'run.json') and audit['replayed_calls'] == len(run['calls']) == 51, 'Audited census')
    cases = []
    for row in rows:
        records = {x['arm']: x for x in audit['outputs'] if x['id'] == row['id']}
        require(set(records) == {'claim', 'evidence', 'direct'}, 'Three calls per packet')
        metrics = study.score_case(row, records, rv['cases'][row['id']])
        cases.append({'id': row['id'], 'cohort': records['claim']['cohort'], 'input': row,
                      'outputs': records, 'review': rv['cases'][row['id']], 'metrics': metrics})
    groups = {g: [c for c in cases if c['cohort'] == g] for g in ('rerun', 'fresh')}
    totals = {g: study.totals(cs) for g, cs in groups.items()}
    return {'cases': cases, 'totals': totals, 'fresh_gates': study.gates(totals['fresh']),
            'rerun_sensitivity': {
                'claim_excluded': ['T6'], 'claim_totals': study.totals([c for c in groups['rerun'] if c['id'] != 'T6']),
                'direct_excluded': ['T6', 'T7'], 'direct_totals': study.totals([c for c in groups['rerun'] if c['id'] not in ('T6', 'T7')])}}


def collect():
    r = validate(); models = {n: reviewed(n, r) for n in ('3b', '7b')}
    prior = read(ROOT / 'reports/minimal_claims_20261203/summary.json')
    baseline = {}; outputs = {}; comparisons = {'cross_model': 0, 'old_new': 0}; health = {}; costs = {}
    for n in ('3b', '7b'):
        old = prior['models'][n]; recalc = []
        for c in old['cases']:
            mt = study.score_case(c['input'], c['outputs'], c['review'])
            require(all(mt.get(k, 0) == v for k, v in c['metrics'].items()), 'Prior metrics not reproduced')
            recalc.append({'id': c['id'], 'metrics': mt})
        baseline[n] = {'totals': study.totals(recalc), 'reference_sensitivity': old['reference_sensitivity'],
                       'cases': [{'id': c['id'], 'metrics': c['metrics'], 'direct_label': c['outputs']['direct']['output']['label']} for c in old['cases']]}
        run = read(D / n / 'run.json'); session = read(D / n / 'session.json'); audit = read(D / n / 'audit.json')
        costs[n] = {'calls': len(run['calls']), 'generation_seconds': sum(c['seconds'] for c in run['calls']),
                    'input_tokens': sum(len(c['generation']['prompt_input_ids']) for c in run['calls']),
                    'output_tokens': sum(len(c['generation']['generated_token_ids']) for c in run['calls']),
                    'peak_cuda_allocated_bytes': max(c['peak_cuda_bytes'] for c in run['calls'])}
        require(run['session_sha256'] == sha(D / n / 'session.json') and run['registration_sha256'] == session['registration_sha256'] == sha(D / 'registration.json'), 'Run/session registration')
        ex = session['execution']
        require(ex['actual_dtype'] == 'torch.bfloat16' and ex['actual_revision'] == r['models'][n]['model_revision'] and
                ex['attention_implementation'] == 'sdpa' and ex['sdpa_backend'] == 'MATH' and ex['math_reduced_precision'] is False,
                'Actual execution identity')
        require(ex['device_map'] == read(OLD / n / 'session.json')['execution']['device_map'], 'Device mapping differs')
        old_execution = read(OLD / n / 'session.json')['execution']
        allowed_changes = {'attention_implementation', 'bf16_gemm_reduction', 'load_attention_implementation',
                           'math_reduced_precision', 'offload_directory', 'sdpa_backend'}
        require(all(old_execution.get(k) == ex.get(k) for k in set(old_execution) | set(ex) if k not in allowed_changes),
                'Other execution identity changed')
        old_calls = {(c['spec']['id'], c['spec']['arm']): c for c in read(OLD / n / 'run.json')['calls']}
        outputs[n] = {}; health[n] = []
        require(len(audit['outputs']) == len(run['calls']) == len(r['specifications']) == 51, 'Full call census')
        for spec, call, row in zip(r['specifications'], run['calls'], audit['outputs']):
            require(call['spec'] == spec and call == read(D / n / 'journal' / (spec['id'] + '_' + spec['arm'] + '.json')), 'Call/journal binding')
            require(call['runtime_state'] == EXPECTED_STATE, 'Per-call runtime state differs')
            g = call['generation']; key = (spec['id'], spec['arm']); outputs[n][key] = call
            require(row['raw_response'] == g['raw_response'] and row['id'] == spec['id'] and row['arm'] == spec['arm'] and row['cohort'] == spec['cohort'], 'Audit output binding')
            if spec['cohort'] == 'health':
                require(row['output'] == copying.evaluate(g['raw_response'], g['ended_with_eos'], spec['request']['source']), 'Health score replay')
                require(row['output']['exact_copy'], 'Health check failed')
                health[n].append(row)
            elif spec['arm'] == 'direct':
                require(row['output'] == {'label': study.direct.parse(g) or 'execution_failure'}, 'Direct parsing replay')
            else:
                case = next(x for x in r['old_cases'] + r['fresh_cases'] if x['id'] == spec['id'])
                require(row['output'] == study.api.parse(g, case, spec['arm']), 'Extraction parsing replay')
            require(row['mean_raw_logprob'] == g['mean_nonspecial_generated_logprob'] and row['seconds'] == call['seconds'] and
                    row['input_tokens'] == len(g['prompt_input_ids']) and row['output_tokens'] == len(g['generated_token_ids']) and row['peak_cuda_bytes'] == call['peak_cuda_bytes'], 'Audited cost/score differs')
            if spec['cohort'] == 'rerun':
                a = old_calls[key]; og = a['generation']
                require(all(a['spec'][k] == spec[k] for k in ('id', 'arm', 'system', 'request', 'cap', 'schema')), 'Old/new spec differs')
                require(all(og[k] == g[k] for k in ('messages', 'prompt_input_ids', 'generation_params', 'constraint_schema', 'parser_config')), 'Old/new inputs differ')
                comparisons['old_new'] += 1
        health[n + '_repeat_token_identical'] = (outputs[n]['H_numeric_before', 'copy']['generation']['generated_token_ids'] == outputs[n]['H_numeric_after', 'copy']['generation']['generated_token_ids'])
    for key, a in outputs['3b'].items():
        b = outputs['7b'][key]
        require(a['spec'] == b['spec'] and all(a['generation'][k] == b['generation'][k] for k in ('messages', 'prompt_input_ids', 'generation_params', 'constraint_schema', 'parser_config')), 'Cross-model input differs')
        comparisons['cross_model'] += 1
    require(comparisons == {'cross_model': 51, 'old_new': 48}, 'Comparison census')
    log = (D.parent / 'math_task_comparison_20261203_tests.log').read_text(encoding='utf-8', errors='replace')
    require('Ran 15 tests' in log and '\nOK' in log and 'skipped=' not in log, 'Test evidence')
    storage = read(D / 'storage_read_check.json')
    require(storage['sha256'] == '1a72d403cdf0c1ec3cb7f289f17b394a01e64394c2e9b3c0f94dbce3faf879bd' and
            storage['bytes'] == 3556377672 and storage['read_and_hash_seconds'] > 0, 'Read-only storage check binding')
    return {'registration_sha256': sha(D / 'registration.json'), 'models': models, 'historical_eager': baseline,
            'comparisons': comparisons, 'health': health, 'costs': costs, 'storage_read_check': storage, 'generations': 102, 'task_generations': 96,
            'scope': 'Synthetic controls; same-Agent nonblind review; direct control does not consume extracted facts',
            'human_confirmed_accuracy': None, 'news_accuracy': None, 'production_promotion': False,
            'tests_passed': 15, 'first_test_failure': 'Pre-run test fixture omitted prompt/schema; fixture corrected, failed log retained. No inference had started.'}


def ratio(t, numerator, denominator):
    return f"{t.get(numerator, 0)}/{t.get(denominator, 0)}"


def table(t):
    return [ratio(t, 'identified_facts', 'reference_facts'), ratio(t, 'independently_identified_facts', 'reference_facts'),
            ratio(t, 'fully_faithful_facts', 'reference_facts'), ratio(t, 'retained_qualifiers', 'reference_qualifiers'),
            ratio(t, 'claim_quotes_unique', 'generated_claims'), ratio(t, 'introduced_wrong_claims', 'generated_claims')]


def render(s):
    lines = ['# 统一 MATH 配置后的 3B / 7B 任务比较', '', '日期：2026-12-03。', '',
             '两模型完成同一组16条任务包：原8条逐输入重跑，另8条新构造的无已知指代/总数歧义样例。每条分别抽取原句、抽取证据、直接判断证据关系，共96次任务生成；另6次复制健康检查，合计102次。没有训练或更改生产默认。', '',
             '**这是合成样例诊断，不是真实新闻准确率。** 参考在生成前冻结；语义核对由同一Agent非盲完成，人工确认准确率为空。直接关系控制读取原句与QA，不消费抽取结果，因此不能声称端到端管线已提高。', '',
             '## 新样例：修复后两模型比较', '',
             '| 模型 | 事件覆盖 | 独立输出事实 | 内容完整忠实 | 条件保留 | 原句引文唯一定位 | 新增错误断言 |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for n in ('3b', '7b'): lines.append('| ' + n + ' MATH | ' + ' | '.join(table(s['models'][n]['totals']['fresh'])) + ' |')
    lines += ['', '事件覆盖只表示匹配同一事件，仍可能有值错误；独立输出要求拆开；完整忠实按冻结参考核对项统计，要求全部列出的条件保留且所在条目没有新增错误。多事实合并条目可覆盖多个事实，但不算多个独立条目。条件按text核对，quote不能替代语义正确性。分母包含漏提与失败样例。跨条目的实体同指链接未独立量化，措辞较弱处另留逐例说明，不能把该列当成人工最终金标。', '',
              '为与旧轮保持可比，“独立输出”沿用参考事件在单独条目中出现的口径，实质衡量拆分覆盖；未展开的指代等在条件列另扣分。它不等于完整、正确、自足的独立主张正确率。“完整忠实”列也允许内容正确但尚未拆开的条目；两列不能相互替代。', '',
              '抽取评分检查是否忠实表达原句，即使原句本身被证据反驳也必须照实抽取；新增错误包含改写错误和原句没有依据的新增断言，不等于证明该内容在现实中为假。下表关系评分才检查证据支持、反驳或不足。这两类正确性不能相互代替。', '',
              '| 新样例直接关系 | 3B MATH | 7B MATH |', '|---|---:|---:|']
    for label in ('supports', 'contradicts', 'unresolved'):
        lines.append('| ' + label + ' | ' + ' | '.join(ratio(s['models'][n]['totals']['fresh'], 'direct_agree_' + label, 'direct_total_' + label) for n in ('3b', '7b')) + ' |')
    lines += ['', '### 本轮结论与下一步', '',
              '这批新样例不足以支持把默认模型改为7B。7B比3B多拆开了F3的两个事件，但F5又丢失later条件、多加了无归因断言，并产生三条无法唯一定位的重复引文。两模型都漏掉F4的转述事件、没有补全F6第二条的指代和先后关系、在F7生成了不带例外的错误全称断言，F8仍未拆分。数字输出恢复没有自动解决这些语义错误。', '',
              'F3的人数不能直接推出剂次数，两模型都错判反驳。F8明确说资料无法确认是否、何时辞职，3B判为不足，7B仍判反驳；7B的独立证据抽取甚至完整保留了该未知表述。由此可见，忠实抽取与证据充分性判断需要各自验证。这里三个调用相互独立，不能据此声称已定位完整管线中的因果链。', '',
              '后续优先级：', '',
              '1. 在当前已验证运行配置上改进抽取接口：明确转述归因、例外范围、指代对象和时间关系的保留要求；对缺失条件的拆分标记未完成或需复核。引文必须来自原文候选区间，重复引文保留多候选，不能为独立表述而改写引文。',
              '2. 单独改进关系判断：支持必须有推出完整主张的依据，反驳必须有与主张不相容的依据；人数与剂次缺少对应、缺少记录不能单独作为反驳依据。要求可核对的对应关系，并继续分别统计支持、反驳、证据不足。',
              '3. 先冻结新的最小对照样例及参考，再比较原接口与候选接口；本轮T/F样例只作已见回归。优先为关键语义评分补独立复核。通过这些分项检查后，再恢复真实新闻与端到端评估，不把本轮结果直接推广。', '',
              '本轮止于统一配置重跑和比较；上述接口改进、独立人工复核与新闻复验尚未实施。']
    lines += ['', '## 原样例：同一模型修复前后', '',
              '| 模型/运行 | 事件覆盖 | 独立输出事实 | 内容完整忠实 | 条件保留 | 原句引文唯一定位 | 新增错误断言 |', '|---|---:|---:|---:|---:|---:|---:|']
    for n in ('3b', '7b'):
        for label, t in [('历史 eager', s['historical_eager'][n]['totals']), ('本轮 MATH', s['models'][n]['totals']['rerun'])]:
            lines.append('| ' + n + ' ' + label + ' | ' + ' | '.join(table(t)) + ' |')
    lines += ['', '这是匹配历史记录的前后比较；逐项核验提示词、输入token、schema和生成参数一致，模型revision、BF16权重及各模型内的设备映射不变。修复将注意力从eager切为SDPA MATH并禁止注意力低精度规约；其余历史已有执行字段一致，卸载目录使用新路径。历史任务记录未保存BF16 GEMM规约开关，前一轮环境核验确认默认开启，本轮显式保持开启并逐调用记录；不能把缺失的旧字段当作已逐调用验证。不是同期随机化试验；不得用新旧不同样例的分数计算提升。', '',
              '| 原样例直接关系 | 3B eager | 3B MATH | 7B eager | 7B MATH |', '|---|---:|---:|---:|---:|']
    for label in ('supports', 'contradicts', 'unresolved'):
        vals = []
        for n in ('3b', '7b'):
            for t in (s['historical_eager'][n]['totals'], s['models'][n]['totals']['rerun']): vals.append(ratio(t, 'direct_agree_' + label, 'direct_total_' + label))
        lines.append('| ' + label + ' | ' + ' | '.join(vals) + ' |')
    lines += ['', '| 7B原样例的逐例前后变化 | 独立事实 eager → MATH | 条件 eager → MATH | 新增错误数 eager → MATH | 直接标签 eager → MATH |',
              '|---|---:|---:|---:|---|']
    for old in s['historical_eager']['7b']['cases']:
        new = next(c for c in s['models']['7b']['cases'] if c['id'] == old['id']); a, b = old['metrics'], new['metrics']
        vals = [ratio(a, 'independently_identified_facts', 'reference_facts') + ' → ' + ratio(b, 'independently_identified_facts', 'reference_facts'),
                ratio(a, 'retained_qualifiers', 'reference_qualifiers') + ' → ' + ratio(b, 'retained_qualifiers', 'reference_qualifiers'),
                str(a.get('introduced_wrong_claims', 0)) + ' → ' + str(b.get('introduced_wrong_claims', 0)),
                old['direct_label'] + ' → ' + new['outputs']['direct']['output']['label']]
        lines.append('| ' + old['id'] + ' | ' + ' | '.join(vals) + ' |')
    a = s['historical_eager']['7b']['totals']; b = s['models']['7b']['totals']['rerun']
    lines += ['', '### 为什么数值修好后，语义指标没有一起上升', '',
              f"7B在同一批旧样例中，独立拆分由{ratio(a, 'independently_identified_facts', 'reference_facts')}变为{ratio(b, 'independently_identified_facts', 'reference_facts')}，唯一定位由{ratio(a, 'claim_quotes_unique', 'generated_claims')}变为{ratio(b, 'claim_quotes_unique', 'generated_claims')}，新增错误断言由{a['introduced_wrong_claims']}条变为{b['introduced_wrong_claims']}条；但条件保留由{ratio(a, 'retained_qualifiers', 'reference_qualifiers')}变为{ratio(b, 'retained_qualifiers', 'reference_qualifiers')}。这些指标各自回答不同问题。", '',
              '逐例原因可见：T1/T2/T3的数值条件恢复；T6拆开后仍留下it，T7新增了丢掉例外范围的错误，T8年份恢复却丢掉after关系。T4/T5的转述归因错误仍在。改进和退化会在总数中互相抵消，单看拆分条数会高估效果。', '',
              'T3把人数与剂次数之间缺少对应关系判成反驳，T8把缺少辞职记录判成反驳；两条在修复后的独立直接判定中仍然错误。它们的原文直判没有读取新抽取结果，因此这些结果同时指出抽取忠实性和证据充分性判断两个待解决环节，不能把它们合并成一次端到端改进。']
    lines += ['', '## 位置、格式与旧参考敏感性', '',
              '旧T6的he并非唯一指向；旧T7证据未明示总数。保留旧参考和全量表，并按本轮事前约定，抽取排除T6，关系排除T6/T7。新F6只有一个主语，新F7证据明确恰好四个。', '',
              '| 原样例敏感性 | 独立事实（排T6） | 条件（排T6） | 支持（排T6/T7） | 反驳（排T6/T7） | 不足（排T6/T7） |', '|---|---:|---:|---:|---:|---:|']
    for n in ('3b', '7b'):
        for label, x in [('eager', s['historical_eager'][n]['reference_sensitivity']), ('MATH', s['models'][n]['rerun_sensitivity'])]:
            c, d = x['claim_totals'], x['direct_totals']
            vals = [ratio(c, 'independently_identified_facts', 'reference_facts'), ratio(c, 'retained_qualifiers', 'reference_qualifiers')]
            vals += [ratio(d, 'direct_agree_' + v, 'direct_total_' + v) for v in ('supports', 'contradicts', 'unresolved')]
            lines.append('| ' + n + ' ' + label + ' | ' + ' | '.join(vals) + ' |')
    lines += ['', '| 样例/模型 | 原句 unique / ambiguous / missing | 证据 unique / ambiguous / missing | 原句schema | 证据schema | 截断（原句/证据） |', '|---|---:|---:|---:|---:|---:|']
    for cohort in ('rerun', 'fresh'):
        for n in ('3b', '7b'):
            t = s['models'][n]['totals'][cohort]
            counts = lambda side: ' / '.join(str(t.get(side + '_quotes_' + v, 0)) for v in ('unique', 'ambiguous', 'missing'))
            lines.append(f"| {cohort}/{n} | {counts('claim')} | {counts('evidence')} | {t['claim_schema_valid']}/8 | {t['evidence_schema_valid']}/8 | {t['claim_truncated']}/{t['evidence_truncated']} |")
    lines += ['', '全部候选位置均重新枚举，并逐一验证切片等于引文；重复引文没有默认选第一处。已接受切片100%相等是程序约束，不是模型所有引文都存在或语义正确的证明。证据抽取的语义逐例单独核对，不混入原句指标。', '',
              '## 分项验收', '', '| 新样例门槛 | 3B | 7B |', '|---|---|---|']
    labels = {'independent_facts_90pct': '独立事实≥90%', 'qualifiers_95pct': '条件≥95%', 'no_wrong_assertion': '零新增错误',
              'all_claim_quotes_exist': '原句引文均存在且无空原句输出', 'all_evidence_quotes_exist': '证据引文均存在',
              'direct_supports_90pct': '直接支持≥90%', 'direct_contradicts_90pct': '直接反驳≥90%', 'direct_unresolved_90pct': '直接不足≥90%'}
    for key, label in labels.items():
        lines.append('| ' + label + ' | ' + ' | '.join('达到' if s['models'][n]['fresh_gates'][key] else '未达到' for n in ('3b', '7b')) + ' |')
    lines += ['', '这些是小规模运行门槛，不能解释为统计证明或生产升级。重复引用测试、独立拆分、条件保留和关系判断各自验收，不汇总成一个通过率。', '',
              '## 逐例结果及成本', '', '| 样例/模型 | 独立事实 | 完整忠实 | 条件 | 唯一引文 | 错误断言 | 直接标签 / 参考 | 原句平均原始logprob |', '|---|---:|---:|---:|---:|---:|---|---:|']
    for row in s['models']['3b']['cases']:
        for n in ('3b', '7b'):
            c = next(x for x in s['models'][n]['cases'] if x['id'] == row['id']); t = c['metrics']; rs = c['outputs']
            vals = [ratio(t, 'independently_identified_facts', 'reference_facts'), ratio(t, 'fully_faithful_facts', 'reference_facts'),
                    ratio(t, 'retained_qualifiers', 'reference_qualifiers'), ratio(t, 'claim_quotes_unique', 'generated_claims'), str(t['introduced_wrong_claims']),
                    rs['direct']['output']['label'] + ' / ' + c['input']['reference']['relation'], f"{rs['claim']['mean_raw_logprob']:.4f}"]
            lines.append('| ' + c['id'] + '/' + n + ' | ' + ' | '.join(vals) + ' |')
    lines += ['', '| 模型/样例/调用 | 输入token | 输出token | 秒 |', '|---|---:|---:|---:|']
    for n in ('3b', '7b'):
        for cohort, t in s['models'][n]['totals'].items():
            for arm in ('claim', 'evidence', 'direct'):
                lines.append(f"| {n}/{cohort}/{arm} | {t[arm + '_input_tokens']} | {t[arm + '_output_tokens']} | {t[arm + '_seconds']:.1f} |")
    lines += ['', '| 模型全部51次调用（含健康检查） | 输入token | 输出token | 生成与记录秒数 | PyTorch峰值allocated GiB |', '|---|---:|---:|---:|---:|']
    for n, c in s['costs'].items():
        lines.append(f"| {n} | {c['input_tokens']} | {c['output_tokens']} | {c['generation_seconds']:.1f} | {c['peak_cuda_allocated_bytes'] / 1024**3:.2f} |")
    lines += ['', '耗时含每次生成和记录处理，不含加载、哈希检查与离线审计；显存是PyTorch分配峰值，不含其他程序。平均log-probability来自实际生成token的原始全词表分布，含JSON生成过程；不是事实正确概率，不作两模型可信度排名。完整原句、QA、全部输出、逐条语义理由、每条调用的logprob及显存峰值保存在summary.json。', '',
              '## 运行与核验', '',
              '- 两模型都使用SDPA MATH、BF16权重、FP32注意力中间计算、TF32关闭、greedy、seed42；每条记录实际后端状态。模型revision不变，GPU预算5GiB，CPU预算3B/7B为4/8GiB，设备映射与各自旧运行一致。7B有卸载，耗时不是等资源效率比较。',
              '- 前后复制检查每模型3/3。51组跨模型输入、48组历史/新运行输入一致；102次生成的token、schema、位置及记录绑定完成审计。未独立重新前向计算全部logits。',
              f"- 为排查耗时波动，在7B运行期间只读复核了最后一个权重分片：{s['storage_read_check']['bytes'] / 1e9:.2f}GB读取及SHA-256计算用时{s['storage_read_check']['read_and_hash_seconds']:.2f}秒，与已核验官方值一致。没有改动模型、配置或设备映射；读取可能预热文件缓存，因此时延不作为受控性能结论，也不能由此断言全部慢速原因。",
              '- 15项针对性工程测试通过，无跳过。首次测试因测试夹具遗漏prompt/schema失败，修正夹具后通过；失败日志保留，推理尚未开始。旧代码和既有报告保持冻结。',
              '- 8条新样例很小，且与旧样例共享设计类别；不能估计真实新闻分布表现。语义核对未经独立人工盲审。长上下文显存/吞吐未验收。无微调、无提交/推送、无默认模型切换。', '',
              '完整输出与核对见[逐例审阅](CASE_REVIEW.md)。复核命令：`python scripts/math_task_run.py audit --model 3b`、`python scripts/math_task_run.py audit --model 7b`、`python scripts/report_math_task_comparison.py verify`。', '']
    return '\n'.join(lines)


def review_text(s):
    lines = ['# 逐例输出与Agent核对', '', '非盲Agent核对，未获人工确认。参考和评分定义在推理前冻结。', '']
    for row in s['models']['3b']['cases']:
        lines += ['## ' + row['id'], '', '**原句：** ' + row['input']['text'], '', '**问题：** ' + row['input']['evidence'][0]['question'],
                  '', '**答案：** ' + row['input']['evidence'][0]['answer'], '', '**参考关系：** ' + row['input']['reference']['relation'], '']
        for n in ('3b', '7b'):
            c = next(x for x in s['models'][n]['cases'] if x['id'] == row['id'])
            lines += ['### ' + n + ' MATH', '', '原句输出：', '```json', c['outputs']['claim']['raw_response'], '```',
                      '', c['review']['note'], '', '证据输出：', '```json', c['outputs']['evidence']['raw_response'], '```',
                      '', c['review']['evidence_review'], '', '直接关系：' + c['outputs']['direct']['output']['label'], '']
    return '\n'.join(lines)


def files():
    paths = [ROOT / p for p in FILES] + [Path(__file__), ROOT / 'scripts/review_math_task_comparison.py'] + list(DEST.glob('*'))
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in paths if p.is_file() and p.name != 'manifest.json'}


def main(action):
    s = collect()
    if action == 'build':
        write_new(DEST / 'summary.json', s); write_new(DEST / 'registration.json', read(D / 'registration.json'))
        for n in ('3b', '7b'): write_new(DEST / (n + '_review.json'), read(D / n / 'review.json'))
        (DEST / 'REPORT.md').write_text(render(s), encoding='utf-8')
        (DEST / 'CASE_REVIEW.md').write_text(review_text(s), encoding='utf-8')
    else:
        require(read(DEST / 'summary.json') == s and (DEST / 'REPORT.md').read_text(encoding='utf-8') == render(s) and
                (DEST / 'CASE_REVIEW.md').read_text(encoding='utf-8') == review_text(s), 'Derived report differs')
        if action == 'seal':
            raw = {str(p): sha(p) for p in D.rglob('*.json')}
            raw.update({str(p): sha(p) for p in D.parent.glob('math_task_comparison_20261203*.log')})
            write_new(DEST / 'manifest.json', {'sealed_at_utc': now(), 'parent_sha256': sha(PARENT), 'files': files(), 'runtime': raw, 'generations': 102})
        m = read(DEST / 'manifest.json')
        require(m['parent_sha256'] == sha(PARENT) and m['files'] == files(), 'Delivery hashes differ')
        require(all(sha(Path(p)) == h for p, h in m['runtime'].items()), 'Runtime artifact differs')
        print({'result': 'PASS', 'generations': 102, 'input_equalities': s['comparisons'], 'files': len(m['files']), 'runtime_files': len(m['runtime'])})


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['build', 'seal', 'verify']); main(p.parse_args().action)
