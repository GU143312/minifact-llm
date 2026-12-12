"""Post-run, dimension-separated analysis; no predictor or frozen-data changes."""
import argparse
from collections import Counter
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT))
from next_eval.common import read, write_new, sha, require, now
from scripts.bounded_validation_run import D, PARENT, FILES, validate, output, prior
from scripts.report_scope_contract import positions, relation_metrics
from scope_contract import study, interface
from grounded_validation.arithmetic import audit_spans
import bounded_validation
import math_task_comparison

DEST = ROOT / 'reports/bounded_validation_20261204'
REVIEW_SCRIPT = ROOT / 'scripts/review_bounded_validation.py'


def collect():
    r = validate(); run = read(D/'run.json'); audit = read(D/'audit.json'); session = read(D/'session.json')
    review = read(D/'review.json'); arithmetic = read(D/'arithmetic.json')
    require(audit['run_sha256'] == sha(D/'run.json') and audit['replayed_calls'] == len(run['calls']) == 39, 'Audit binding')
    require(run['session_sha256'] == sha(D/'session.json') and
            run['registration_sha256'] == session['registration_sha256'] == arithmetic['registration_sha256'] == sha(D/'registration.json'), 'Registration binding')
    require(review['audit_sha256'] == sha(D/'audit.json') and review['review_source_sha256'] == sha(REVIEW_SCRIPT) and
            review['reviewer'] == 'Agent, nonblind' and review['human_confirmed'] is False, 'Review provenance')
    observed = {}; costs = {}; token_scores = {}; health = []
    require(len(audit['outputs']) == len(r['specifications']) == 39, 'Output census')
    for spec, call, out in zip(r['specifications'], run['calls'], audit['outputs']):
        require(call['spec'] == spec and call == read(D/'journal'/(spec['id']+'_'+spec['arm']+'.json')), 'Journal binding')
        require(call['runtime_state'] == prior.previous.EXPECTED_STATE, 'Runtime state drift')
        g = call['generation']; require(out['id'] == spec['id'] and out['arm'] == spec['arm'], 'Output identity')
        require(out['output'] == output(spec,g) and out['raw_response'] == g['raw_response'], 'Parser replay')
        require(out['mean_raw_logprob'] == g['mean_nonspecial_generated_logprob'] and out['seconds'] == call['seconds'] and
                out['input_tokens'] == len(g['prompt_input_ids']) and out['output_tokens'] == len(g['generated_token_ids']) and
                out['peak_cuda_bytes'] == call['peak_cuda_bytes'], 'Cost replay')
        observed[out['id'],out['arm']] = out
        arm = out['arm']; cost = costs.setdefault(arm,Counter(calls=0,input_tokens=0,output_tokens=0,seconds=0))
        cost['calls'] += 1
        for key in ('input_tokens','output_tokens','seconds'): cost[key] += out[key]
        token_scores.setdefault(arm,[]).extend(t['raw_logprob'] for t in g['token_trace'] if not t['special'])
        if arm == 'copy': require(out['output']['exact_copy'],'Health failed'); health.append(out)
    require(len(health) == 3 and run['calls'][0]['generation']['generated_token_ids'] == run['calls'][-1]['generation']['generated_token_ids'], 'Health repeat')
    for arm,c in costs.items():
        values = token_scores[arm]; c['token_weighted_mean_raw_logprob'] = sum(values)/len(values) if values else None
        c['scored_tokens'] = len(values)
    rows = r['data']['format']; claims = {}; totals = {}; formats = {}; evidence = {}; gates = {}
    require(set(review['claims']) == {'old','bounded'},'Variant review census')
    expected_evidence = {row['id']+'/'+v+'_evidence' for row in rows for v in ('old','bounded')}
    require(set(review['evidence_notes']) == expected_evidence and all(review['evidence_notes'].values()), 'Evidence review census')
    for v in ('old','bounded'):
        require(set(review['claims'][v]) == {row['id'] for row in rows},'Claim review census')
        cs = []; es = []
        for row in rows:
            c,e = observed[row['id'],v+'_claim'],observed[row['id'],v+'_evidence']
            rv = review['claims'][v][row['id']]
            # Reuse unchanged parent denominators. No relation call exists for G cases;
            # the internal placeholder and all direct_* metrics are discarded.
            placeholder = dict(output={'label':'not_run'},input_tokens=0,output_tokens=0,seconds=0)
            metrics = {k:x for k,x in study.score_claim(row,c,e,placeholder,rv).items() if not k.startswith('direct_')}
            cs.append(dict(id=row['id'],input=row,output=c,review=rv,metrics=metrics))
            es.append(dict(id=row['id'],input=row,output=e,note=review['evidence_notes'][row['id']+'/'+v+'_evidence']))
            for side,record in [('claim',c),('evidence',e)]:
                source = row['text'] if side=='claim' else row['evidence'][0]['answer']; lookup = {u['id']:u for u in interface.units(source)}
                for f in record['output']['facts']:
                    selected = sorted([lookup[i] for i in f['source_ids']],key=lambda u:u['start_idx'])
                    require(f['selected_spans'] == selected and all(source[u['start_idx']:u['end_idx']] == u['text'] for u in selected),'Selected span binding')
                    a,b = selected[0]['start_idx'],selected[-1]['end_idx']
                    require(f['envelope'] == {'start_idx':a,'end_idx':b} and f['quote'] == source[a:b],'Envelope slice binding')
                    if v == 'bounded': require(0 < len(f['text']) <= 240,'Bounded character limit')
        claims[v] = cs; evidence[v] = es; totals[v] = t = math_task_comparison.totals(cs)
        formats[v] = {side:positions([observed[row['id'],v+'_'+side] for row in rows]) for side in ('claim','evidence')}
        formats[v]['all'] = positions([observed[row['id'],v+'_'+side] for row in rows for side in ('claim','evidence')])
        p = formats[v]['all']
        gates[v] = dict(split_90pct=t['independently_identified_facts'] >= .9*t['reference_facts'],
                        qualifiers_95pct=t['retained_qualifiers'] >= .95*t['reference_qualifiers'],
                        zero_new_wrong_assertions=t['introduced_wrong_claims']==0,
                        all_claim_citations_supported=t['generated_claims']>0 and t['citation_supported_claims']==t['generated_claims'],
                        all_packets_complete_and_valid=p['invalid']==p['truncated']==0,
                        all_packets_nonempty=p['empty']==0,
                        all_selected_spans_exact=p['items']==p['explicit_pointer_items'] and p['missing']==0)
    expected_math = r['data']['math'] + read(prior.DATA)['cases'][12:14]
    require(len(arithmetic['cases']) == len(expected_math) == 30, 'Arithmetic census')
    classes = {label:dict(correct=0,total=0) for label in ('supports','contradicts','unresolved')}
    boundary = dict(correct_abstentions=0,total=0); span_count = 0
    for record,row in zip(arithmetic['cases'],expected_math):
        out = bounded_validation.dose_check(row)
        require(record == {'id':row['id'],'input':row,'output':out} and audit_spans(row,out),'Arithmetic replay')
        span_count += len(out['spans'])
        if row in r['data']['math']:
            ref = row['reference']
            if ref['relation'] is None:
                boundary['total'] += 1; boundary['correct_abstentions'] += out['status']=='out_of_scope' and out['relation'] is None
            else:
                cell=classes[ref['relation']];cell['total']+=1
                cell['correct']+=out['relation']==ref['relation'] and out['status']==ref['status'] and out['proof']['total']==ref['total']
    controls = {arm:relation_metrics(r['data']['math'][:6],{row['id']:observed[row['id'],arm] for row in r['data']['math'][:6]}) for arm in ('minimal','guided')}
    for arm in controls: controls[arm]['records']={row['id']:observed[row['id'],arm] for row in r['data']['math'][:6]}
    return dict(registration_sha256=sha(D/'registration.json'),model_config=r['config'],claims=claims,claim_totals=totals,
                formats=formats,evidence=evidence,format_gates=gates,math_controls=controls,
                arithmetic=dict(by_class=classes,boundaries=boundary,
                    accepted=sum(x['output']['status']!='out_of_scope' for x in arithmetic['cases'][:28]),
                    total=len(r['data']['math']),exact_spans_checked=span_count,
                    gates=dict(all_accepted_correct=all(c['correct']==c['total']==6 for c in classes.values()),
                               all_boundaries_rejected=boundary['correct_abstentions']==boundary['total']==10,all_spans_exact=True),
                    conformance=arithmetic['cases'][:28],seen_regression=arithmetic['cases'][28:]),
                health=health,costs={k:dict(c) for k,c in costs.items()},human_confirmed_accuracy=None,production_promotion=False)


def fraction(t,a,b): return str(t.get(a,0))+'/'+str(t[b])


def render(s):
    lines=['# 明确数量计算与简化抽取输出验证','', '日期：2026-12-04（UTC+8）。模型：Qwen2.5-3B-Instruct。', '',
        '完成39次模型调用：24次抽取、12次数量关系判定、3次复制健康检查。另执行28条受限语法规则检查和2条已见回归。规则只在支持的完整句式中工作，未接入默认新闻管线、未微调、未运行7B。', '',
        '**规则检查是符合性测试；抽取是6条合成新样例的同一Agent非盲核对。二者均不等于独立人工准确率、真实新闻准确率或端到端效果。** 各维度独立报告，不合成通过率。', '',
        '## 1. 明确数量关系', '', '| 受限规则维度 | 观察结果 |', '|---|---:|']
    a=s['arithmetic']
    for g,c in a['by_class'].items(): lines.append(f"| {g} 类符合冻结参考 | {c['correct']}/{c['total']} |")
    lines += [f"| 受理范围 | {a['accepted']}/{a['total']} |", f"| 范围外正确拒绝 | {a['boundaries']['correct_abstentions']}/{a['boundaries']['total']} |",
        f"| 全部已输出区间逐字核对（含旧回归） | {a['exact_spans_checked']}条，均一致 |", '',
        '18条可处理题为6组参数的支持／反驳／缺少映射各一条；10条边界包括实体或时间不一致、额外文本、改写及未覆盖的零值/下界。范围外返回out_of_scope且无事实标签，不能记为证据不足。缺少映射但在支持范围内时，程序给出两个兼容总剂次，说明完整主张无法确定。', '',
        '句式要求显式“没有其他接种者”是保守的解析限制，不表示缺少这句话在语义上必然不充分。程序没有解决开放文本中的范围识别。规则和28个符合性样例共享设计，18/18也不能证明自然语言泛化。', '',
        '| 旧N7回归 | 规则输出 | 参考 |', '|---|---|---|']
    for x in a['seen_regression']:lines.append(f"| {x['id']} | {x['output']['relation']} | {x['input']['reference']['relation']} |")
    lines += ['', '以下模型对照仅运行前两组、共6题，支持／反驳／不足各2题；两种模型提示均读原文和证据，未读取规则结果。', '',
        '| 同期模型判定 | 支持 | 反驳 | 证据不足 | 执行失败 |','|---|---:|---:|---:|---:|']
    for arm,v in s['math_controls'].items():
        vals=[str(v['by_class'][g]['correct'])+'/'+str(v['by_class'][g]['total']) for g in ('supports','contradicts','unresolved')]
        lines.append('| '+arm+' | '+' | '.join(vals)+f" | {v['execution_failures']} |")
    lines += ['', '| 题目 | 参考 | minimal | guided | 程序 |','|---|---|---|---|---|']
    for x in a['conformance'][:6]:
        i=x['id'];lines.append('| '+i+' | '+x['input']['reference']['relation']+' | '+' | '.join(s['math_controls'][v]['records'][i]['output']['label'] for v in ('minimal','guided'))+' | '+x['output']['relation']+' |')
    lines += ['', '## 2. 简化输出与语义保留', '',
        'old是上一轮scope_contract接口；bounded去掉kind、输入偏移量及重复原文，仅保留text/source_ids，最多4项，每项最多240字符。两者使用同一冻结模型revision、BF16、MATH注意力、greedy/seed42及384输出token预算，按样例轮换先后顺序。提示词、输入和schema同时变化，因此这是组合改动，无法单独归因于长度上限。', '',
        '| 原句抽取维度 | old | bounded |', '|---|---:|---:|']
    metrics=[('事件匹配（含部分匹配）','identified_facts','reference_facts'),('独立拆分覆盖','independently_identified_facts','reference_facts'),
        ('完整忠实事实','fully_faithful_facts','reference_facts'),('限定条件保留','retained_qualifiers','reference_qualifiers'),
        ('新增错误条目','introduced_wrong_claims','generated_claims'),('字面引文唯一','claim_quotes_unique','generated_claims'),
        ('引文语义支持','citation_supported_claims','generated_claims')]
    for label,num,den in metrics:lines.append('| '+label+' | '+' | '.join(fraction(s['claim_totals'][v],num,den) for v in ('old','bounded'))+' |')
    lines += ['', '事件匹配不是提全率；完整忠实允许正确内容仍合并，独立拆分也不自动代表内容正确。限定条件只从生成text核对，quote里的信息不能代替text中丢失的限定。G3要求展开同一对象和先后，G5要求指明前一个说话事件；单写Later不计显式关系保留。', '',
        '| 版本/来源 | 有效且完整包 | 空包 | 截断包 | 条目数 | 唯一引文 | 显式位置 |', '|---|---:|---:|---:|---:|---:|---:|']
    for v in ('old','bounded'):
        for side in ('claim','evidence'):
            p=s['formats'][v][side];lines.append(f"| {v}/{side} | {p['packets']-p['invalid']}/{p['packets']} | {p['empty']} | {p['truncated']} | {p['items']} | {p['unique']} | {p['explicit_pointer_items']} |")
    lines += ['', '全部解析成功条目的原文单位、包络区间及source[start_idx:end_idx]均重新核对。重复引文可由ID指定位置；选中位置存在不代表文字改写受该位置支持。无效和截断包留在包数分母，未抢救部分JSON。证据语义逐例定性审查，不编造证据事实准确率。', '',
        '| 独立验收项 | old | bounded |', '|---|---|---|']
    labels={'split_90pct':'独立拆分≥90%','qualifiers_95pct':'限定条件≥95%','zero_new_wrong_assertions':'零新增错误',
            'all_claim_citations_supported':'原句引文语义支持100%','all_packets_complete_and_valid':'12/12包完整且有效',
            'all_packets_nonempty':'12/12包非空','all_selected_spans_exact':'解析成功项位置全部正确'}
    for k,label in labels.items():lines.append('| '+label+' | '+' | '.join('达到' if s['format_gates'][v][k] else '未达到' for v in ('old','bounded'))+' |')
    lines += ['', '240字符上限已在所有成功解析的bounded条目复核；这是格式约束，不保证每个文本只含一个事实，也不保证避免重复。由于样本很小，门槛只是预设工程验收，不能解释为统计显著性。', '',
        '## 3. 成本与log-probability', '', '| 调用 | 次数 | 输入token | 输出token | 秒 | 原始平均logprob |','|---|---:|---:|---:|---:|---:|']
    for arm,c in s['costs'].items():lines.append(f"| {arm} | {c['calls']} | {c['input_tokens']} | {c['output_tokens']} | {c['seconds']:.1f} | {c['token_weighted_mean_raw_logprob']:.4f} |")
    lines += ['', '表中logprob按非特殊生成token加权，含JSON标点；逐条平均值见CASE_REVIEW和summary.json。它不是事实正确概率，不直接用于比较不同输出长度的事实质量。秒数为本机生成及轨迹记录，不含加载与离线审计，也不是独立性能基准。', '',
        '## 4. 核验记录与边界', '',
        '- 30项针对性单元测试通过（8项新增，22项回归）；没有跳过。',
        '- 首次冻结前检查因旧判定接口缺少context而失败，发生在任何模型推理前。补空context并添加真实39调用规格测试后，30项测试通过并重新冻结；失败过程未伪装为成功运行。初版29项测试日志保留。',
        '- 39次调用的提示词、输出token、约束掩码、字节、解析和记录绑定已离线审计；未重新前向计算全部logits。',
        '- 3/3复制检查通过，前后同题输出token一致；每次调用记录后端状态，固定revision/BF16/MATH/关闭TF32，设备映射与上轮一致。',
        '- 没有选择性重跑，没有根据结果修改本轮冻结数据、模型提示或规则；所有语义意见为看过输出后的同一Agent核对，human_confirmed_accuracy=null。',
        '- 原始输出、逐token轨迹、日志在E盘。没有修改之前冻结实现/结果、没有切换默认模型、没有提交或推送。', '',
        '验证命令：', '', '```text',
        'python -m unittest tests.test_bounded_validation tests.test_scope_contract tests.test_math_task_comparison tests.test_runtime_sdpa_math tests.test_minimal_claims -v',
        'python scripts/bounded_validation_run.py audit', 'python scripts/report_bounded_validation.py verify',
        'python scripts/report_scope_contract.py verify', 'python scripts/report_math_task_comparison.py verify', 'git diff --check', '```', '',
        '完整原文、生成内容、逐例扣分理由和数量证明见[CASE_REVIEW.md](CASE_REVIEW.md)。结论与下一步见[结论](CONCLUSION.md)。', '']
    return '\n'.join(lines)


def review_text(s):
    lines=['# 逐例结果与非盲Agent核对','','参考在模型生成前冻结；以下审阅不是独立人工标注。','']
    for base in s['claims']['old']:
        row=base['input'];lines+=['## '+row['id'],'','原句：'+row['text'],'','冻结参考：'+str(row['reference']['facts']),'','限定条件：'+str(row['reference']['qualifiers']),'']
        for v in ('old','bounded'):
            c=next(x for x in s['claims'][v] if x['id']==row['id'])
            lines+=['### '+v+' 原句','','```json',c['output']['raw_response'],'```','',c['review']['note'],'',
                '平均原始logprob：'+str(c['output']['mean_raw_logprob']),'', '引文语义支持索引：'+str(c['review']['citation_supported_indices']),'']
        lines+=['问题：'+row['evidence'][0]['question'],'','证据：'+row['evidence'][0]['answer'],'']
        for v in ('old','bounded'):
            e=next(x for x in s['evidence'][v] if x['id']==row['id'])
            lines+=['### '+v+' 证据','','```json',e['output']['raw_response'],'```','',e['note'],'','平均原始logprob：'+str(e['output']['mean_raw_logprob']),'']
    for x in s['arithmetic']['conformance']+s['arithmetic']['seen_regression']:
        i=x['id']; row=x['input'];out=x['output'];lines+=['## '+i,'',row['text'],'','问题：'+row['evidence'][0]['question'],'','证据：'+row['evidence'][0]['answer'],'',
            '状态：'+out['status']+'；关系：'+str(out['relation']),'','理由：'+str(out['reason']),'','证明：'+str(out['proof']),'']
        for arm,v in s['math_controls'].items():
            if i in v['records']:
                p=v['records'][i];lines+=[arm+'：'+p['output']['label'],'','```',p['raw_response'],'```','','平均原始logprob：'+str(p['mean_raw_logprob']),'']
    return '\n'.join(lines)


def files():
    paths=[ROOT/f for f in FILES]+[Path(__file__),REVIEW_SCRIPT]+list(DEST.glob('*'))
    return {p.relative_to(ROOT).as_posix():sha(p) for p in paths if p.is_file() and p.name!='manifest.json'}


def main(action):
    s=collect()
    if action=='build':
        require(not DEST.exists(),'Refuse to overwrite report')
        write_new(DEST/'summary.json',s);write_new(DEST/'registration.json',read(D/'registration.json'));write_new(DEST/'review.json',read(D/'review.json'))
        (DEST/'REPORT.md').write_text(render(s),encoding='utf-8');(DEST/'CASE_REVIEW.md').write_text(review_text(s),encoding='utf-8')
        print({'built':str(DEST),'claim_totals':s['claim_totals'],'format_gates':s['format_gates']})
    else:
        require(read(DEST/'summary.json')==s and (DEST/'REPORT.md').read_text(encoding='utf-8')==render(s) and
                (DEST/'CASE_REVIEW.md').read_text(encoding='utf-8')==review_text(s),'Derived reports differ')
        require(read(DEST/'registration.json')==read(D/'registration.json') and read(DEST/'review.json')==read(D/'review.json'),'Evidence copies differ')
        require((DEST/'CONCLUSION.md').is_file(),'Conclusion missing')
        if action=='seal':
            raw={str(p):sha(p) for p in D.rglob('*.json')}
            raw.update({str(p):sha(p) for p in D.parent.glob('bounded_validation_20261204*.log')})
            write_new(DEST/'manifest.json',dict(sealed_at_utc=now(),parent_sha256=sha(PARENT),files=files(),runtime=raw,generations=39))
        m=read(DEST/'manifest.json');require(m['parent_sha256']==sha(PARENT) and m['files']==files(),'Delivery hashes')
        require(all(sha(Path(p))==h for p,h in m['runtime'].items()),'Runtime hashes')
        print(dict(result='PASS',generations=39,files=len(m['files']),runtime_files=len(m['runtime'])))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','seal','verify']);main(p.parse_args().action)
