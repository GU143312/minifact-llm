"""Publish a completed bounded study with separate outcomes and immutable evidence."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,require,object_sha,now
from pipeline_rounds.metrics import validate_selection
from benchmark_eval.semantic import summarize as semantic_summary
from scripts.report_pipeline_repair import independently_recount,table,plot,percent


def publish(runtime,meta,out,verification):
    require(not (out/'REPORT.md').exists(),'Choose a new report version; existing results are immutable')
    completed=[]
    selected=None
    for number in (1,2):
        path=meta/f'round{number}.dev.selection.json'
        if not path.exists(): break
        require(selected is None,'A later round followed an eligible candidate')
        selection=validate_selection(path)
        metrics=read(runtime/f'round{number}.dev.metrics.json')
        require(object_sha(metrics)==selection['metrics_sha256'],'Selection metrics differ')
        completed.append((number,selection,metrics))
        if selection['selected_arm']:
            selected=(number,selection['selected_arm'])
    require(completed,'No complete development round')
    require(selected is not None or len(completed)==2,'Second adjustment is still outstanding')
    diagnostics=read(out/'diagnosis.review.json')
    packet=read(out/'diagnosis.packet.json')
    other=read(out/'diagnosis.other_cases.json')
    require(sha(out/'diagnosis.packet.json')==diagnostics['packet_sha256'],'Diagnosis packet changed')
    ids=[r['id'] for r in diagnostics['feedback_rows']]+[r['id'] for r in other['cases']]
    require(len(ids)==56 and set(ids)=={r['id'] for r in packet['samples']},'Incomplete development diagnosis')
    baseline=read('E:/MiniFact-LLM-runtime/experiments/pipeline_repair_20261130/dev_v1.run.json')
    before={r['id']:r for r in baseline['results']}
    checks=[]
    def export_stage(number,stage):
        stem=f'round{number}.{stage}'
        frozen=read(meta/(stem+'.freeze.json'))
        run=read(runtime/(stem+'.run.json'))
        audit=read(runtime/(stem+'.audit.json'))
        require(run['completed'] and audit['completed'] and audit['passed'] and audit['tokenizer_replayed'],'Incomplete or unaudited stage')
        require(audit['run_sha256']==object_sha(run) and audit['freeze_sha256']==sha(meta/(stem+'.freeze.json')),'Audit binding differs')
        write_new(out/(stem+'.audit.json'),audit)
        write_new(out/(stem+'.source_contract.json'),{'files_sha256':frozen['files_sha256'],
            'freeze_sha256':sha(meta/(stem+'.freeze.json')),'model':frozen['model'],
            'input_sha256':frozen['inputs_sha256'],'gold_sha256':frozen['gold_sha256'],
            'selection_sha256':frozen['selection']['sha256'] if frozen['selection'] else None,
            'source_snapshot_sha256':read(runtime/(stem+'.status.json'))['source_snapshot_sha256']})
        if stage!='semantic':
            m=read(runtime/(stem+'.metrics.json'))
            require(m['audit']['run_sha256']==audit['run_sha256'],'Metrics run differs')
            write_new(out/(stem+'.metrics.json'),m)
            write_new(out/(stem+'.recount.json'),independently_recount(m))
            plot(m,out/(stem+'.png'))
        return run
    lines=['# MiniFact 后续改进实验交付','',
           ('两轮开发调整与审计已完成，没有合格候选。第一轮最高准确率 66.1%，但误报超过 D；第二轮保留了 D 的全部答案，准确率仍为 62.5%。按停止规则结束调整，120 条新测试集保持未运行。' if selected is None else '开发选型及后续测试已完成，结果与验收逐项见下文。'),'',
           '执行日期：2026-11-30（UTC+8）。本次是推理流程实验，没有训练或微调。','',
           '本研究固定 Qwen2.5-3B-Instruct 的 revision、FP16/eager、greedy、seed 42，完成有上限的开发调整。所有旧冻结代码和结果保留，大文件留在 E 盘。','',
           '## 开发诊断','',
           '逐条检查原开发集全部 56 条，其中 45 条发生过反馈修订，7 条存在 D 正确而候选错误的情况。以下是 Agent 对照原文的判断，没有新增人工复核，也不是独立因果实验。','',
           '| 反馈性质 | 数量 / 45 |','|---|---:|']
    names={'grounded':'针对实际遗漏','redundant':'重复已有信息','unsupported_addition':'要求加入原文外内容',
           'stylistic_or_malformed':'措辞修改或不成立的指令','ambiguous':'含义不明确'}
    for key,count in diagnostics['counts']['feedback_categories'].items():
        lines.append(f'| {names[key]} | {count} |')
    effect=diagnostics['counts']['semantic_effects']
    lines += ['',f"语义效果：明显改善 {effect.get('improved',0)} 条，部分改善 {effect.get('partial_improvement',0)} 条，无变化 {effect.get('unchanged',0)} 条，变差 {effect.get('worse',0)} 条。正确最终标签不能证明抽取忠实，表面覆盖完整也不能证明主张独立。",'',
              '## 开发比较','',
              '每轮均运行相同 56 条（28 Supported / 28 Refuted），D/F 保持原实现。P1/P2 必须带轮次解读：R1/P1 保留完整主张并提供中间核验标签，R1/P2 使用同样抽取但省去中间核验标签和对应调用。原自由文本反馈在这轮候选中停用。','',
              '准确率与覆盖率以 56 条为分母；严格漏报和含弃答未检出以 28 条 Refuted 为分母，误报以 28 条 Supported 为分母。严格漏报只计错误判为真的反例；含弃答未检出也计未给出二元判断的反例。']
    for number,selection,metrics in completed:
        run=export_stage(number,'dev')
        if number==2:
            first=read(runtime/'round1.dev.run.json')
            prior={r['id']:r['arms']['P2']['calls'] for r in first['results']}
            branch_checks=[]
            for row in run['results']:
                for arm in ('P1','P2'):
                    reference=prior[row['id']]
                    actual=row['arms'][arm]['calls'][1:1+len(reference)]
                    branch_checks.append({'id':row['id'],'arm':arm,
                        'same_prompts_and_tokens':len(reference)==len(actual) and all(
                            a['role']==b['role'] and a['generation']['messages']==b['generation']['messages'] and
                            a['generation']['generated_token_ids']==b['generation']['generated_token_ids']
                            for a,b in zip(reference,actual))})
            write_new(out/'round2.candidate_branch_reproduction.json',{
                'round1_run_sha256':object_sha(first),'round2_run_sha256':object_sha(run),
                'all_identical':all(c['same_prompts_and_tokens'] for c in branch_checks),'comparisons':branch_checks})
            require(all(c['same_prompts_and_tokens'] for c in branch_checks),'Round-2 candidate branch did not reproduce round 1')
            policy_counts={}
            gold={r['id']:r['gold'] for r in metrics['prediction_ledger']}
            review_diagnosis={}
            for arm in ('P1','P2'):
                results=[r['arms'][arm] for r in run['results']]
                policy_counts[arm]={'direct_retained':sum(r['direct_retained'] for r in results),
                    'candidate_selected':sum(r['decision_source']=='candidate' for r in results),
                    'evidence_reviews':sum(r['evidence_review'] is not None for r in results),
                    'invalid_evidence_reviews':sum(r['evidence_review'] is not None and not r['evidence_review']['valid'] for r in results)}
                require(all(r['generation']==r['calls'][r['model_label_source_call_index']]['generation'] for r in results),'Final score provenance mismatch')
                reviewed=[]
                for row in run['results']:
                    result=row['arms'][arm]
                    if result['evidence_review'] is None: continue
                    reviewed.append({'id':row['id'],'gold':gold[row['id']],
                        'direct_verdict':result['direct_verdict'],'candidate_verdict':result['candidate_verdict'],
                        'direct_correct':result['direct_verdict']==gold[row['id']],
                        'candidate_correct':result['candidate_verdict']==gold[row['id']],
                        'review':result['evidence_review'],
                        'raw_response':result['calls'][-1]['generation']['raw_response']})
                review_diagnosis[arm]={
                    'termination_counts':dict(Counter(r['termination_reason'] for r in results)),
                    'reviewed_cases':reviewed,
                    'candidate_correct_among_reviews':sum(r['candidate_correct'] for r in reviewed),
                    'direct_correct_among_reviews':sum(r['direct_correct'] for r in reviewed),
                    'all_final_verdicts_match_D':all(r['verdict']==r['direct_verdict'] for r in results)}
            write_new(out/'round2.arbitration_counts.json',policy_counts)
            write_new(out/'round2.diagnosis.json',{'run_sha256':object_sha(run),'arms':review_diagnosis,
                'interpretation':'All evidence reviews abstained with valid null JSON. This is not a parsing failure; underlying model reasons were not observed. Gold is inherited benchmark labeling, not new human adjudication.'})
        comparisons=[]
        for row in run['results']:
            for arm in ('D','F'):
                old,current=before[row['id']]['arms'][arm],row['arms'][arm]
                comparisons.append({'id':row['id'],'arm':arm,'same_verdict':old['verdict']==current['verdict'],
                    'same_generations':[c['generation']['raw_response'] for c in old['calls']]
                        ==[c['generation']['raw_response'] for c in current['calls']]})
        fallbacks=[]
        for row in run['results']:
            direct=row['arms']['D']['generation']
            for arm in ('P1','P2'):
                result=row['arms'][arm]
                if result.get('fallback_to_D'):
                    fallbacks.append({'id':row['id'],'arm':arm,
                        'same_prompt':result['generation']['messages']==direct['messages'],
                        'same_generated_tokens':result['generation']['generated_token_ids']==direct['generated_token_ids']})
        require(all(x['same_prompt'] for x in fallbacks),'Fallback included non-D analysis')
        proof={'compared_results':len(comparisons),'all_identical':all(r['same_verdict'] and r['same_generations'] for r in comparisons),
               'original_run_sha256':object_sha(baseline),'new_run_sha256':object_sha(run),'comparisons':comparisons,
               'fallbacks':fallbacks,'all_fallback_generations_match_D':all(x['same_generated_tokens'] for x in fallbacks)}
        write_new(out/f'round{number}.baseline_reproduction.json',proof)
        require(proof['all_identical'] and proof['all_fallback_generations_match_D'],'D/F or fallback reproduction differs')
        checks.append(proof['all_identical'])
        public={k:v for k,v in selection.items() if k not in ('run_file','freeze_file')}
        write_new(out/f'round{number}.selection.json',public)
        if number==2:
            lines += ['', 'R2/P1 保留 D 的明确二元判断，只尝试在 D 弃答时用参考 QA 支持候选；R2/P2 允许对不同二元判断进行同样的证据复核。两者均要求完整且有效的 QA 引文记录，否则保留 D。抽取分支仍是冻结的 R1/P2。证据引用通过只证明来源与格式，不保证模型的证据解释正确。']
        lines += ['',f'### 第 {number} 轮','',table(metrics),'',f'![第 {number} 轮分项结果](round{number}.dev.png)','',
                  f"入选：{selection['selected_arm'] or '无'}。判断规则保持为准确率高于 D，严格漏报、含弃答未检出、误报分别不高于 D。",'',
                  '| 方法 | 回退 D | 格式重试 | 完整性重试 | 接受位置正确 / 接受引文 | 调用 | 生成 token | 执行秒 |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|']
        for arm,value in metrics['arms'].items():
            s=value['system']
            position=f"{s.get('exact_quotes',0)}/{s.get('accepted_quotes',0)}" if arm!='D' else '不适用'
            lines.append(f"| {arm} | {s['fallback_samples']} | {s['format_retries']} | {s['source_preservation_retries']} | {position} | {s['generation_calls']} | {s['generated_tokens_including_eos']} | {s['total_elapsed_seconds']:.1f} |")
        lines += ['', '配对准确率差为开发诊断，不能当作未曝光测试成绩：','',
                  '| 比较 | 差值（百分点） | 配对 95% 区间（百分点） | 仅基线正确 / 仅候选正确 |',
                  '|---|---:|---:|---:|']
        for name,pair in metrics['paired_comparisons'].items():
            lo,hi=pair['ci95']
            lines.append(f"| {name} | {pair['accuracy_gain']*100:+.2f} | [{lo*100:+.2f}, {hi*100:+.2f}] | {pair['baseline_only_correct']} / {pair['candidate_only_correct']} |")
        if number==2:
            lines += ['', '| 决策路径 | 保留 D | 采用候选 | 证据复核 | 无效复核 |', '|---|---:|---:|---:|---:|']
            for arm,c in policy_counts.items():
                lines.append(f"| R2/{arm} | {c['direct_retained']} | {c['candidate_selected']} | {c['evidence_reviews']} | {c['invalid_evidence_reviews']} |")
            lines += ['', '“抽取失败回退”与“证据复核后保留 D”不同，分别统计。若后续进行语义评估，它衡量已实际生成候选判断的有效抽取分支；不能据此声称最终每个答案均采用了该分支。最终标签及分数来自已记录的 D 或候选生成，不是拼造标签。']
            lines += ['', '两组分别触发 2 次、7 次证据复核，全部输出合法的全 null JSON，表示弃答；无格式错误、无截断、无获准替换。最终 56 条逐条与 D 相同。因而风险没有增加，但没有准确率收益，调用数与耗时仍增加。这是复核行为过于保守的观察，不能仅凭输出确定模型为什么弃答。',
                      '', '复核也拦住了正确的候选建议，逐例记录见 [第二轮诊断](round2.diagnosis.json)。本轮不能证明“证据约束不可行”，只说明这套固定提示与模型组合没有有效授权修正。']
        else:
            lines += ['', 'R1/P1 和 R1/P2 分别比 D 多判对 1 条和 2 条；严格漏报均降为 0，但误报为 5/28 与 6/28，高于 D 的 4/28。逐字保留主张没有解决全部证据判断错误。两组接受的引文均为 47/47 位置正确，但仍各有 10 条回退，且完整复句可能不够独立；不能据此宣称语义指标通过。']
    if len(completed)==2:
        lines += ['', '第二轮的变更与预先固定的条件见 [第二轮说明](../../docs/PIPELINE_ADJUSTMENT_ROUND2.md)。']
    lines += ['', '## 选型与保留测试','']
    if selected is None:
        require(not list(runtime.glob('round*.test.run.json')),'Unexpected held-out inference')
        lines += ['两轮调整后仍无候选同时满足入选条件。按预定上限停止，不降低门槛；**120 条新测试集没有运行**，不报告它们的成绩。没有入选候选，也未运行候选在旧 60 条上的语义回归。']
    else:
        number,arm=selected
        export_stage(number,'test')
        export_stage(number,'semantic')
        test=read(runtime/f'round{number}.test.metrics.json')
        ai=semantic_summary(read(out/'candidate.packet.json'),read(out/'candidate.review.json'))
        require(ai==read(out/'candidate.metrics.json'),'Candidate AI metrics differ')
        lines += [f'第 {number} 轮选中 {arm}，候选冻结后运行一次新 120 条测试（真/假各 60 条），比较 D/F/候选。','',table(test),'',
                  f'![新测试结果](round{number}.test.png)','',
                  '以下是分类目标的逐项结果，不能替代语义验收：','',
                  '| 分类目标 | 达到 |','|---|---|']
        for key,value in test['classification_targets'].items(): lines.append(f'| {key} | {value} |')
        lines += ['', '### 旧 60 条上的候选 AI 语义回归','',
                  '这是已曝光参考子集上的辅助诊断，未用于修改或重新选择候选。区间反映 Agent 争议判断，不是统计置信区间。','',
                  '| 指标 | 确定计数 / 分母 | 争议范围 |','|---|---:|---:|']
        sem=ai['agent_semantic_metrics'][arm]
        for key,label in [('fact_recall','事实提全'),('atomicity','独立主张'),('faithfulness','忠实原文'),('end_to_end_qualifier_retention','限定条件保留')]:
            v=sem[key];lines.append(f"| {label} | {v['definite']}/{v['denominator']} | {percent(v['lower'])}–{percent(v['upper'])} |")
        lines.append(f"| 位置 | {sem['counts']['exact_positions']}/{sem['counts']['accepted_predictions']} | {percent(sem['position_precision'])} |")
    verified=read(verification)
    write_new(out/'verification.json',verified)
    recovery_path=out/'round2.io_recovery.json'
    if recovery_path.exists():
        recovery=read(recovery_path)
        lines += ['', '## 技术中断与恢复','',
                  f"第二轮写盘时遇到 Windows WinError 5，原子替换检查点失败。已有 {recovery['preserved_completed_arm_results']} 个组别保存在主文件，完整临时文件含 {recovery['recovered_completed_arm_results']} 个组别。临时文件通过前缀与 tokenizer 审计后用于续跑；已完成的结果没有重算，候选代码和参数没有改变。",'',
                  '原失败状态、日志和两份检查点均保留。进度监控改读追加日志，避免占用正在替换的 JSON；瞬时文件占用是可能原因，未声称已确定具体占用进程。恢复证据见 [记录](round2.io_recovery.json)。']
    lines += ['', '## 审计与边界','',
              f"各开发轮 D/F 的 {56*2} 个标签及逐次原始文本与初始实验一致：{all(checks)}。",'',
              '全部运行保留失败输出、回退与成本；完整生成经过 tokenizer、提示、控制流和分数算术审计，公开逐条分类账本另行计数复算。没有重新前向核验所有模型 logits。耗时不含模型加载和 Agent 评审，生成概率不是事实正确概率。', '',
              '本阶段采用 Agent 语义判断，原双人人工模型输出验收仍待完成。事实提全、限定保留和位置分开，弃答仍计入分类分母。机械完整性检查可能保守回退，也可能接受非原子的完整复句。','',
              '项目保留样本不代表模型预训练未见；固定参考 QA 不等于开放网络检索。所有已看过的开发结果和旧语义参考均明确为曝光数据。','',
              f"代码验证：{verified['python_tests']['passed']} 项 Python 测试通过，{verified['python_tests']['skipped']} 项跳过，包含本地实际 tokenizer；两轮合计 1,227 次生成完成提示、控制流、tokenizer 与分数算术审计。原有 7 项网页测试及数据检查沿用同日已完成且代码未变的记录，未声称重新运行。",'',
              '## 后续建议与本轮停止点','',
              '当前保留 D 作为比较基线，不升级默认方法，也不继续第三轮调参。完整记录、负结果和停止规则是本轮研究交付；准确率与语义验收目标没有因此自动达成。','',
              '以后若启动新实验，优先在开发数据上单独诊断“证据复核为什么不批准正确建议”：区分证据判断、结构化输出和决策策略，再预先登记新的对照与上限。人工参考主张可作为诊断条件，但不能称为自动系统成绩。以上尚未执行，也不使用封存测试集选择方案。','',
              '复现：[调整协议](../../docs/PIPELINE_ADJUSTMENTS_PROTOCOL.md)、[CLI](../../scripts/pipeline_adjustments.py)、[初始交付](../pipeline_repair_20261130/REPORT.md)、[检查记录](verification.json)。','']
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    manifest={'created_at_utc':now(),'source_sha256':sha(Path(__file__)),
              'artifacts_sha256':{p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file()},
              'rounds_completed':len(completed),'selected':selected,'test_run':selected is not None,
              'human_semantic_acceptance':'pending','large_raw_artifacts_published':False}
    write_new(out/'publication.json',manifest)
    print(json.dumps({'output':str(out),'rounds':len(completed),'selected':selected},ensure_ascii=False))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--runtime',type=Path,required=True)
    p.add_argument('--meta',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--verification',type=Path,required=True)
    args=p.parse_args()
    publish(args.runtime,args.meta,args.output,args.verification)


if __name__=='__main__': main()
