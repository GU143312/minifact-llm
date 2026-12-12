"""Recompute each dimension separately; bind reviews and freeze the delivery."""
import argparse
from collections import Counter
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from next_eval.common import read, write_new, sha, require, now
from scripts.scope_contract_run import D, PARENT, FILES, validate, previous, study
from scope_contract import interface as api
import math_task_comparison as old_score

DEST = ROOT / 'reports/scope_contract_20261203'
REVIEW_SCRIPT = ROOT / 'scripts/review_scope_contract.py'


def positions(records):
    count = Counter(packets=0, items=0, unique=0, ambiguous=0, missing=0, invalid=0, empty=0, truncated=0, explicit_pointer_items=0)
    for record in records:
        p = record['output']; count['packets'] += 1; count['items'] += len(p['facts'])
        count['invalid'] += not p['schema_valid']; count['empty'] += not p['facts']; count['truncated'] += not p['complete']
        for f in p['facts']:
            count[f['locator']['status']] += 1
            count['explicit_pointer_items'] += 'selected_spans' in f
    return dict(count)


def relation_metrics(rows, records):
    confusion = {g: {p: 0 for p in ('supports', 'contradicts', 'unresolved', 'execution_failure')}
                 for g in ('supports', 'contradicts', 'unresolved')}
    pairs = {}; changes = []
    for row in rows:
        gold = row['reference']['relation']; pred = records[row['id']]['output']['label']
        confusion[gold][pred] += 1
        pairs.setdefault(row.get('group', row['id']), []).append(pred == gold)
        changes.append({'id': row['id'], 'reference': gold, 'prediction': pred, 'correct': pred == gold})
    return {'confusion': confusion, 'by_class': {g: {'correct': c[g], 'total': sum(c.values())} for g, c in confusion.items()},
            'execution_failures': sum(c['execution_failure'] for c in confusion.values()),
            'both_correct_pairs': sum(len(v) == 2 and all(v) for v in pairs.values()),
            'total_pairs': sum(len(v) == 2 for v in pairs.values()), 'cases': changes}


def collect():
    r = validate(); d = D / '3b'; a = read(d / 'audit.json'); run = read(d / 'run.json'); session = read(d / 'session.json')
    review = read(d / 'review.json'); parent = read(ROOT / 'reports/math_task_comparison_20261203/summary.json')
    require(a['run_sha256'] == sha(d / 'run.json') and len(a['outputs']) == len(run['calls']) == a['replayed_calls'] == 169, 'Audit binding')
    require(run['session_sha256'] == sha(d / 'session.json') and
            run['registration_sha256'] == session['registration_sha256'] == sha(D / 'registration.json'), 'Run registration')
    require(review['audit_sha256'] == sha(d / 'audit.json') and review['review_source_sha256'] == sha(REVIEW_SCRIPT) and
            review['reviewer'] == 'Agent, nonblind' and review['human_confirmed'] is False, 'Review provenance')
    observed = {}; costs = {}; health = []; all_rows = r['regression'] + r['fresh']
    for spec, call, out in zip(r['specifications'], run['calls'], a['outputs']):
        require(call['spec'] == spec and call == read(d / 'journal' / (spec['id'] + '_' + spec['arm'] + '.json')), 'Journal binding')
        require(call['runtime_state'] == previous.EXPECTED_STATE, 'Runtime state drift')
        require(out['id'] == spec['id'] and out['arm'] == spec['arm'] and out['cohort'] == spec['cohort'], 'Output identity')
        g = call['generation']; require(out['output'] == study.output(spec, g, all_rows) and out['raw_response'] == g['raw_response'], 'Parsing differs')
        require(out['mean_raw_logprob'] == g['mean_nonspecial_generated_logprob'] and out['seconds'] == call['seconds'] and
                out['input_tokens'] == len(g['prompt_input_ids']) and out['output_tokens'] == len(g['generated_token_ids']) and
                out['peak_cuda_bytes'] == call['peak_cuda_bytes'], 'Output costs differ')
        observed[(out['id'], out['arm'])] = out
        c = costs.setdefault(spec['cohort'] + '/' + spec['arm'], Counter(calls=0, input_tokens=0, output_tokens=0, seconds=0))
        c['calls'] += 1
        for key in ('input_tokens', 'output_tokens', 'seconds'): c[key] += out[key]
        if spec['cohort'] == 'health': require(out['output']['exact_copy'], 'Health failed'); health.append(out)
    require(len(health) == 3, 'Health census')
    require(run['calls'][0]['generation']['generated_token_ids'] == run['calls'][-1]['generation']['generated_token_ids'], 'Repeat copy changed')
    existing = {c['id']: c for c in parent['models']['3b']['cases'] if c['cohort'] == 'fresh'}
    claims = {}; relations = {}; evidence = {}; claim_totals = {}; gates = {}
    new_evidence_keys = {x['id'] + '/' + x['arm'] for x in a['outputs'] if x['arm'].endswith('_evidence')}
    require(set(review['evidence_notes']) == new_evidence_keys and all(review['evidence_notes'].values()), 'Evidence review census')
    dual_keys = {x['id'] for x in a['outputs'] if x['arm'] == 'dual'}
    require(set(review['dual_notes']) == dual_keys and all(review['dual_notes'].values()), 'Dual witness review census')
    for cohort, rows in [('regression', r['regression']), ('fresh', r['fresh'])]:
        distinct = {}
        for row in rows: distinct.setdefault(row.get('group', row['id']), row)
        claims[cohort] = {}; relations[cohort] = {}; evidence[cohort] = {}; claim_totals[cohort] = {}; gates[cohort] = {}
        for variant in ('baseline', 'candidate'):
            require(set(review['claims'][cohort][variant]) == set(distinct), 'Claim review census')
            cs = []
            for identity, row in distinct.items():
                old = existing.get(row['id']) if cohort == 'regression' else None
                claim = old['outputs']['claim'] if cohort == 'regression' and variant == 'baseline' else observed[identity, variant + '_claim']
                ev = old['outputs']['evidence'] if cohort == 'regression' and variant == 'baseline' else observed[row['id'], variant + '_evidence']
                direct = old['outputs']['direct'] if cohort == 'regression' else observed[row['id'], 'baseline']
                rv = review['claims'][cohort][variant][identity]
                metrics = study.score_claim(row, claim, ev, direct, rv)
                if cohort == 'regression' and variant == 'baseline':
                    require(all(metrics.get(k, 0) == v for k, v in old['metrics'].items()), 'Prior metrics not reproduced')
                cs.append({'id': identity, 'input': row, 'output': claim, 'review': rv, 'metrics': metrics})
            claims[cohort][variant] = cs; t = old_score.totals(cs); claim_totals[cohort][variant] = t
            evrows = []
            for row in rows:
                record = existing[row['id']]['outputs']['evidence'] if cohort == 'regression' and variant == 'baseline' else observed[row['id'], variant + '_evidence']
                note = existing[row['id']]['review']['evidence_review'] if cohort == 'regression' and variant == 'baseline' else review['evidence_notes'][row['id'] + '/' + variant + '_evidence']
                evrows.append({'id': row['id'], 'input': row, 'output': record, 'note': note})
            evidence[cohort][variant] = {'positions': positions([e['output'] for e in evrows]), 'cases': evrows}
            ep = evidence[cohort][variant]['positions']
            gates[cohort][variant] = {
                'split_90pct': t['independently_identified_facts'] >= .9 * t['reference_facts'],
                'qualifiers_95pct': t['retained_qualifiers'] >= .95 * t['reference_qualifiers'],
                'zero_wrong_assertions': t['introduced_wrong_claims'] == 0,
                'complete_claim_packets': t['claim_schema_valid'] == len(distinct) and not t['empty_claim_packets'] and not t['claim_truncated'],
                'all_claim_citations_exist': not t.get('claim_quotes_missing', 0),
                'semantic_citation_support': t['generated_claims'] > 0 and t['citation_supported_claims'] == t['generated_claims'],
                'complete_evidence_packets': not (ep['invalid'] or ep['empty'] or ep['truncated']),
                'all_evidence_citations_exist': not ep['missing']}
        for arm in study.RELATION_ARMS:
            records = {row['id']: existing[row['id']]['outputs']['direct'] if cohort == 'regression' and arm == 'baseline'
                       else observed[row['id'], arm] for row in rows}
            relations[cohort][arm] = {**relation_metrics(rows, records), 'records': records}
            relations[cohort][arm]['gates'] = {g: v['correct'] >= .9 * v['total'] for g, v in relations[cohort][arm]['by_class'].items()}
            relations[cohort][arm]['gates']['zero_execution_failures'] = not relations[cohort][arm]['execution_failures']
        original = {x['id']: x for x in relations[cohort]['baseline']['cases']}
        for arm in study.RELATION_ARMS:
            cs = relations[cohort][arm]['cases']
            relations[cohort][arm]['corrected_from_baseline'] = [x['id'] for x in cs if x['correct'] and not original[x['id']]['correct']]
            relations[cohort][arm]['regressed_from_baseline'] = [x['id'] for x in cs if not x['correct'] and original[x['id']]['correct']]
    return {'registration_sha256': sha(D / 'registration.json'), 'claims': claims, 'claim_totals': claim_totals,
            'relations': relations, 'evidence': evidence, 'gates': gates, 'health': health,
            'costs': {k: dict(v) for k,v in costs.items()}, 'dual_notes': review['dual_notes'],
            'human_confirmed_accuracy': None, 'production_promotion': False}


def frac(t, a, b): return f'{t.get(a, 0)}/{t[b]}'


def render(s):
    lines = ['# 下一轮改进：范围保留与双向证据检查', '', '日期：2026-12-03。模型：Qwen2.5-3B-Instruct，沿用已验证的MATH运行配置。', '',
        '完成169次调用：166次任务和3次复制检查。新集为9条不同原句、每句2种证据，共18条关系题；支持/反驳/不足各6条。另8条旧F样例只作已见回归。未微调，未切换默认模型，未运行7B。', '',
        '**这是同一Agent设计并非盲审阅的合成诊断，不能作为独立人工准确率或真实新闻准确率。** 引文由选择的原文区间生成；位置合法不代表选对内容或改写忠实。直接关系调用读取原文与证据，不读取抽取结果，因此不是端到端比较。', '']
    a, b = s['claim_totals']['fresh']['baseline'], s['claim_totals']['fresh']['candidate']
    lines += ['## 本轮决定', '',
        '本轮实现和对照已经完成，但没有达到预设的任务验收门槛。候选抽取和双向JSON判定都不替换现有默认；两个简洁判定变体也没有在支持、反驳、证据不足三类上同时过关。保留代码和全部失败结果，不能把工程审计通过写成语义效果通过。', '',
        f"候选引文唯一定位由{frac(a,'claim_quotes_unique','generated_claims')}变为{frac(b,'claim_quotes_unique','generated_claims')}，但完整忠实内容由{frac(a,'fully_faithful_facts','reference_facts')}变为{frac(b,'fully_faithful_facts','reference_facts')}，新增错误由{a['introduced_wrong_claims']}条变为{b['introduced_wrong_claims']}条；引文语义支持仍为{frac(b,'citation_supported_claims','generated_claims')}。定位是程序构造的保证，不能替代对文本的语义核对。", '',
        '新集的关键得失：guided改对N6a的五月结束、六月辞职关系，却把N7a明确一人一剂且没有其他接种者的充分反证改成不足。guided_units另外改对N7b的人数/剂次缺口和N9b的记录缺失，却把N4b关闭年份未知改成支持。两种增加说明的版本都没有解决N8b“说过另一句话不等于没说过原话”的不足判断。', '',
        f"dual在18条新关系题中有{s['relations']['fresh']['dual']['execution_failures']}条执行失败。除重复和截断外，完整输出也有把部分支持当作整句支持的错误（N4b/N5b）。因此不能把失败全部归因于长度上限，或从长理由中挑一个正确标签补救。", '',
        '抽取侧仍有未拆开的事件、遗漏先后关系、错误的无例外全称断言、虚构的报告者，以及把S1等元数据塞入正文的现象。N9a证据抽取甚至只返回S1；它的JSON数组非空，但并没有提取出断言。这些问题在逐例材料中保留。', '']
    for cohort, title in [('fresh', '新样例'), ('regression', '已见回归')]:
        lines += ['', '## ' + title, '', '| 抽取版本 | 事件覆盖 | 拆分覆盖 | 完整忠实 | 条件保留 | 新增错误 | 字面引文唯一 | 引文语义支持 |', '|---|---:|---:|---:|---:|---:|---:|---:|']
        for variant in ('baseline', 'candidate'):
            t = s['claim_totals'][cohort][variant]
            vals = [frac(t,a,b) for a,b in [('identified_facts','reference_facts'),('independently_identified_facts','reference_facts'),
                ('fully_faithful_facts','reference_facts'),('retained_qualifiers','reference_qualifiers'),('introduced_wrong_claims','generated_claims'),
                ('claim_quotes_unique','generated_claims'),('citation_supported_claims','generated_claims')]]
            lines.append('| ' + variant + ' | ' + ' | '.join(vals) + ' |')
        lines += ['', '| 关系版本 | 支持 | 反驳 | 证据不足 | 成对都正确 | 执行失败 |', '|---|---:|---:|---:|---:|---:|']
        for arm in study.RELATION_ARMS:
            m = s['relations'][cohort][arm]
            vals = [f"{m['by_class'][g]['correct']}/{m['by_class'][g]['total']}" for g in ('supports','contradicts','unresolved')]
            vals += [f"{m['both_correct_pairs']}/{m['total_pairs']}" if m['total_pairs'] else '不适用', str(m['execution_failures'])]
            lines.append('| ' + arm + ' | ' + ' | '.join(vals) + ' |')
    lines += ['', '事件匹配包含部分匹配，例如N2只提出负向例外而漏掉其余泵的测试情况；13/13匹配不能解读为事实全部提全。拆分覆盖沿用父轮口径，不等于独立且正确的主张准确率；完整忠实允许内容正确但尚未拆开的条目。新集显式要求展开同指对象与前序事件，旧F按原有评分保留，两集合分数不能直接比较。漏提、截断、无效输出均留在分母；9组共享原句仅计算一次抽取。', '',
        'baseline是旧接口；guided只改判断说明并保留旧输入；guided_units再加入原文区间表示；dual与guided_units输入相同，生成两侧检查和证据ID后由程序判定。dual的输出预算更长，成本也单列，不能称为等计算量比较。候选抽取同时修改指令和引用接口，不能把语义变化单独归因于其中一个。', '',
        '## 新样例逐题关系结果', '', '| 样例 | 参考 | baseline | guided | guided_units | dual |', '|---|---|---|---|---|---|']
    for row in s['relations']['fresh']['baseline']['cases']:
        lines.append('| ' + row['id'] + ' | ' + row['reference'] + ' | ' + ' | '.join(s['relations']['fresh'][arm]['records'][row['id']]['output']['label'] for arm in study.RELATION_ARMS) + ' |')
    lines += ['', '| 相比baseline | 改对的题 | 改错的题（包括执行失败） |', '|---|---|---|']
    for arm in study.RELATION_ARMS[1:]:
        r = s['relations']['fresh'][arm]
        lines.append('| ' + arm + ' | ' + (', '.join(r['corrected_from_baseline']) or '无') + ' | ' + (', '.join(r['regressed_from_baseline']) or '无') + ' |')
    lines += ['', '## 引文、格式与验收', '', '| 集合/版本/来源 | 条目 | unique | ambiguous | missing | 显式区间 | 无效包 | 空包 | 截断包 |', '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for cohort in ('fresh','regression'):
        for variant in ('baseline','candidate'):
            for side in ('claim','evidence'):
                p = positions([c['output'] for c in s['claims'][cohort][variant]]) if side == 'claim' else s['evidence'][cohort][variant]['positions']
                lines.append('| ' + '/'.join((cohort,variant,side)) + ' | ' + ' | '.join(str(p[k]) for k in ('items','unique','ambiguous','missing','explicit_pointer_items','invalid','empty','truncated')) + ' |')
    lines += ['', '字面unique/ambiguous沿用旧的完整候选枚举；显式区间是模型选ID后程序绑定的位置。即使重复文本有多个字面位置，ID也只指定其所选原始位置；选择是否正确仍须语义核对。多单位引用的包络可能包含额外上下文，不是最短证据跨度。', '',
        '| 新集抽取验收 | baseline | candidate |', '|---|---|---|']
    labels = {'split_90pct':'拆分覆盖≥90%','qualifiers_95pct':'条件≥95%','zero_wrong_assertions':'零新增错误',
              'complete_claim_packets':'原句格式完整且数组非空','all_claim_citations_exist':'原句引文存在','semantic_citation_support':'引文语义支持100%',
              'complete_evidence_packets':'证据格式完整且数组非空','all_evidence_citations_exist':'证据引文存在'}
    for key, label in labels.items(): lines.append('| ' + label + ' | ' + ' | '.join('达到' if s['gates']['fresh'][v][key] else '未达到' for v in ('baseline','candidate')) + ' |')
    lines += ['', '| 新集关系验收 | 支持≥90% | 反驳≥90% | 不足≥90% | 零执行失败 |', '|---|---|---|---|---|']
    for arm in study.RELATION_ARMS:
        lines.append('| ' + arm + ' | ' + ' | '.join('达到' if s['relations']['fresh'][arm]['gates'][g] else '未达到' for g in ('supports','contradicts','unresolved','zero_execution_failures')) + ' |')
    lines += ['', '各维度独立验收，不合并通过率。每类只有6条，90%门槛实质要求6/6；这些是工程门槛，不是统计显著性结论。全部语义核对由同一Agent非盲完成，未经独立人工确认。', '',
        '## 生成成本', '', '| 集合/调用 | 次数 | 输入token | 输出token | 秒 |', '|---|---:|---:|---:|---:|']
    for key, c in s['costs'].items(): lines.append(f"| {key} | {c['calls']} | {c['input_tokens']} | {c['output_tokens']} | {c['seconds']:.1f} |")
    lines += ['', '生成时间含记录处理，不含模型加载和离线审计；不同提示词/输出预算不作等计算量排名。平均原始logprob保存在逐例材料和summary.json，包含JSON token，不是事实正确概率。原始日志和token轨迹保存在E盘。', '',
        '## 后续实现边界', '',
        '1. 保留可独立使用的原文区间解析/绑定函数；候选提示词及kind字段本轮未验证成功。先减少元数据重复呈现、给自由文本设长度界限，验证输出稳定性；这类格式修复不能自动计为语义准确率提升。',
        '2. 把N7暴露的可计算条件交给受检的计算步骤：只有实体、时间、人数、每人剂次及穷尽性都明确时，才据此计算总剂次并比较。现有grounded_validation/arithmetic.py可作为复用起点，但其接入本轮输入的适配尚未实现，不能声称已解决该题型。缺少对应条件与明确对应条件必须一起复验。',
        '3. 对转述、例外、同指和时间关系，先验证每项保留约束；无法可靠拆分的输出应明确标记待复核，不能以多生成条目替代忠实性。模型无法完成与证据本身不足也必须区分。',
        '4. 本轮N/F已经成为已见回归，下一次变更使用另外冻结的新对照，并补独立语义复核后再回到真实新闻。上述后续步骤尚未实施；本轮结论不构成升级默认模型或微调的验证依据。', '',
        '## 核验与限制', '',
        '- 22项针对性测试通过；169次调用的实际提示词token、约束schema/掩码、输出token、记录绑定与解析结果已审计。没有重新前向计算全部logits。',
        '- 3/3复制健康检查通过，前后同题token一致。BF16、固定revision、MATH注意力、TF32关闭、greedy、seed42；每次记录后端状态，设备映射沿用上一轮3B。',
        '- 旧报告和结果保留；8条回归的baseline来自上一轮健康MATH记录，只有新集是本轮同期运行的全部版本对照。',
        '- 新集证据与关系版本按冻结顺序轮换；原句因成对去重，实际均先baseline后candidate，并未随机化。每次调用都是独立输入，没有沿用上一题对话。',
        '- 证据抽取做逐条定性核对及位置/格式计数，没有伪造统一证据语义正确率。判定见证ID仍需语义审查，合法JSON不能证明逻辑成立。',
        '- 未进行独立人工盲审、真实新闻复验、长上下文验收；未提交或推送。', '',
        '原文、所有生成内容、扣分理由、双向见证理由见[逐条核对](CASE_REVIEW.md)。复核：`python scripts/scope_contract_run.py audit`；`python scripts/report_scope_contract.py verify`。', '']
    return '\n'.join(lines)


def review_text(s):
    lines = ['# 原文、输出与非盲Agent核对', '', '以下不是人工确认金标；新参考在推理前冻结。', '']
    for cohort in ('fresh','regression'):
        for base in s['claims'][cohort]['baseline']:
            lines += ['## ' + cohort + '/' + base['id'], '', base['input']['text'], '']
            for v in ('baseline','candidate'):
                c = next(x for x in s['claims'][cohort][v] if x['id'] == base['id'])
                lines += ['### ' + v + ' 原句', '', '```json', c['output']['raw_response'], '```', '', c['review']['note'], '',
                    '平均原始logprob：' + str(c['output']['mean_raw_logprob']), '', '引文语义支持条目索引：' + str(c['review']['citation_supported_indices']), '']
            cases = [e for e in s['evidence'][cohort]['baseline']['cases'] if e['input'].get('group',e['id']) == base['id']]
            for e in cases:
                lines += ['### ' + e['id'] + ' 证据', '', '问题：' + e['input']['evidence'][0]['question'], '', '答案：' + e['input']['evidence'][0]['answer'], '']
                for v in ('baseline','candidate'):
                    ev = next(x for x in s['evidence'][cohort][v]['cases'] if x['id'] == e['id'])
                    lines += [v, '```json', ev['output']['raw_response'], '```', ev['note'], '']
                for arm in study.RELATION_ARMS:
                    out = s['relations'][cohort][arm]['records'][e['id']]
                    lines += [arm + '：' + out['output']['label'], '```', out['raw_response'], '```', '平均原始logprob：' + str(out['mean_raw_logprob']), '']
                lines += ['双向见证审阅：' + s['dual_notes'][e['id']], '']
    return '\n'.join(lines)


def files():
    paths = [ROOT / f for f in FILES] + [Path(__file__), REVIEW_SCRIPT] + list(DEST.glob('*'))
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in paths if p.is_file() and p.name != 'manifest.json'}


def main(action):
    s = collect()
    if action == 'build':
        write_new(DEST / 'summary.json', s); write_new(DEST / 'registration.json', read(D / 'registration.json'))
        write_new(DEST / 'review.json', read(D / '3b/review.json'))
        (DEST / 'REPORT.md').write_text(render(s), encoding='utf-8'); (DEST / 'CASE_REVIEW.md').write_text(review_text(s), encoding='utf-8')
    else:
        require(read(DEST / 'summary.json') == s and (DEST / 'REPORT.md').read_text(encoding='utf-8') == render(s) and
                (DEST / 'CASE_REVIEW.md').read_text(encoding='utf-8') == review_text(s), 'Derived report differs')
        if action == 'seal':
            raw = {str(p): sha(p) for p in D.rglob('*.json')}
            raw.update({str(p): sha(p) for p in D.parent.glob('scope_contract_20261203*.log')})
            write_new(DEST / 'manifest.json', {'sealed_at_utc': now(), 'parent_sha256': sha(PARENT), 'files': files(), 'runtime': raw, 'generations': 169})
        m = read(DEST / 'manifest.json')
        require(m['parent_sha256'] == sha(PARENT) and m['files'] == files(), 'Delivery hashes differ')
        require(all(sha(Path(p)) == h for p,h in m['runtime'].items()), 'Runtime changed')
        print({'result': 'PASS', 'generations': 169, 'files': len(m['files']), 'runtime_files': len(m['runtime'])})


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('action', choices=['build','seal','verify']); main(p.parse_args().action)
