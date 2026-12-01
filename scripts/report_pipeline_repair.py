"""Create compact public artifacts from completed repair-study evidence.

Raw generations, private reviewer files and planning Pages are never copied.
"""
import argparse
import json
import os
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,require,object_sha
from benchmark_eval.semantic import summarize as semantic_summary


def independently_recount(metrics):
    ledger=metrics['prediction_ledger']
    require(len(ledger)==len({r['id'] for r in ledger}), 'Duplicate public ledger IDs')
    checks={}
    for arm,data in metrics['arms'].items():
        n=len(ledger)
        positives=[r for r in ledger if r['gold']=='REFUTED']
        negatives=[r for r in ledger if r['gold']=='SUPPORTED']
        correct=sum(r['arms'][arm]['verdict']==r['gold'] for r in ledger)
        fn=sum(r['arms'][arm]['verdict']=='SUPPORTED' for r in positives)
        missed=sum(r['arms'][arm]['verdict']!='REFUTED' for r in positives)
        fp=sum(r['arms'][arm]['verdict']=='REFUTED' for r in negatives)
        observed={'total_samples':n,'correct_samples':correct,'accuracy':correct/n,
                  'false_negative_rate':fn/len(positives),
                  'missed_error_rate_including_abstentions':missed/len(positives),
                  'false_positive_rate':fp/len(negatives)}
        require(all(data['classification'][k]==v for k,v in observed.items()),'Public aggregate mismatch')
        checks[arm]=observed
    for label,pair in metrics['paired_comparisons'].items():
        candidate,baseline=label.split('-')
        b=sum(r['arms'][baseline]['verdict']==r['gold'] and r['arms'][candidate]['verdict']!=r['gold'] for r in ledger)
        c=sum(r['arms'][candidate]['verdict']==r['gold'] and r['arms'][baseline]['verdict']!=r['gold'] for r in ledger)
        require(b==pair['baseline_only_correct'] and c==pair['candidate_only_correct'],'Discordant counts differ')
        require(abs((c-b)/len(ledger)-pair['accuracy_gain'])<1e-12,'Paired difference differs')
    return {'passed':True,'method':'Independent direct counting from public per-sample ledger; no phase3 scoring helper.',
            'metrics_sha256':object_sha(metrics),'arms':checks}


def percent(x): return '未定义' if x is None else f'{x*100:.1f}%'


def table(metrics):
    lines=['| 组别 | 正确 / 总数 | 准确率 | 严格漏报 | 含弃答未检出 | 误报 | 覆盖率 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for arm,d in metrics['arms'].items():
        c=d['classification']
        lines.append(f"| {arm} | {c['correct_samples']}/{c['total_samples']} | {percent(c['accuracy'])} | {percent(c['false_negative_rate'])} | {percent(c['missed_error_rate_including_abstentions'])} | {percent(c['false_positive_rate'])} | {percent(c['binary_coverage'])} |")
    return '\n'.join(lines)


def plot(metrics,out):
    os.environ.setdefault('MPLCONFIGDIR','E:/MiniFact-LLM-runtime/matplotlib-cache')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    arms=list(metrics['arms'])
    specs=[('accuracy','Accuracy'),('false_negative_rate','Strict false negative rate'),
           ('missed_error_rate_including_abstentions','Missed errors including abstentions'),
           ('false_positive_rate','False positive rate')]
    fig,axes=plt.subplots(2,2,figsize=(10,6),constrained_layout=True)
    for ax,(key,title) in zip(axes.flat,specs):
        values=[100*metrics['arms'][a]['classification'][key] for a in arms]
        colors={'D':'#6B7280','F':'#B7791F','P1':'#2563EB','P2':'#059669'}
        ax.bar(arms,values,color=[colors[a] for a in arms])
        for i,v in enumerate(values): ax.text(i,v+1,f'{v:.1f}%',ha='center',fontsize=10)
        ax.set_ylim(0,105); ax.set_title(title); ax.set_ylabel('% of relevant denominator')
        ax.spines[['top','right']].set_visible(False)
    fig.suptitle('MiniFact '+metrics['stage']+' comparison — separate metrics',fontsize=14)
    fig.savefig(out,dpi=160);plt.close(fig)


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--runtime',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args(argv)
    runtime,out=args.runtime,args.output
    require(not (out/'REPORT.md').exists(),'Report exists; choose a new version')
    dev=read(runtime/'dev_v1.metrics.json')
    selection=read(runtime/'dev_v1.selection.json')
    audit=read(runtime/'dev_v1.audit.json')
    require(audit['passed'] and audit['tokenizer_replayed'],'Tokenizer audit required')
    require(audit['run_sha256']==dev['audit']['run_sha256'] and
            audit['freeze_sha256']==dev['audit']['freeze_sha256'],'Audit/metric identity differs')
    require(selection['metrics_sha256']==object_sha(dev),'Selection/metrics binding differs')
    recovery=read(out/'selection_recovery.json')
    require(recovery['selection_sha256']==sha(runtime/'dev_v1.selection.json') and
            recovery['execution_source_contract_42_unchanged'], 'Selection recovery binding differs')
    if selection['selected_arm'] is not None:
        for name in ('test.metrics.json','test.audit.json'):
            require((runtime/name).exists(), 'Selected candidate requires completed test artifacts')
        for name in ('agent_candidate.packet.json','agent_candidate.review.json','agent_candidate.metrics.json'):
            require((out/name).exists(), 'Selected candidate requires separate semantic regression artifacts')
    write_new(out/'development.metrics.json',dev)
    write_new(out/'development.audit.json',audit)
    write_new(out/'development.independent_check.json',independently_recount(dev))
    # Publish references by basename/hash, not machine-specific or private paths.
    public_selection={k:v for k,v in selection.items() if k not in ('run_file','freeze_file')}
    public_selection.update({'run_artifact':Path(selection['run_file']).name,
                             'freeze_artifact':Path(selection['freeze_file']).name})
    write_new(out/'selection.json',public_selection)
    boundary=read(runtime/'boundary.audit.json')
    old=read(runtime/'old_news_with_boundary.metrics.json')
    write_new(out/'boundary.audit.json',boundary)
    write_new(out/'old_news_integration.json',{'boundary_audit_passed':boundary['passed'],
              'boundary_samples':boundary['samples'],'old_news_sha256':old['audit']['run_sha256'] if 'audit' in old else None,
              'acceptance':old['acceptance'],'boundary':old.get('boundary'),
              'semantic_metrics':None,'note':'Same original private bundle; source/gold unchanged. No new human semantic sign-off.'})
    packet,review=read(out/'agent_baseline.packet.json'),read(out/'agent_baseline.review.json')
    ai=semantic_summary(packet,review)
    require(ai==read(out/'agent_baseline.metrics.json'),'AI summary changed')
    plot(dev,out/'development.png')
    c=ai['agent_semantic_metrics']['E']
    lines=['# MiniFact 固定模型流程改进：实验交付','',
           '本轮已实现并验证两条流程修复，但开发集未证明准确率优于直接判断。没有合格候选，新 120 条测试集保持未运行状态。',
           '',
           '执行日期：2026-11-30（UTC+8）。模型仍是固定版本 Qwen2.5-3B-Instruct；本次是推理实验，没有微调。完成的是预定的开发比较、流程审计和 AI 语义基线；泛化提升目标未达标。',
           '',
           '开发集 56 条，由旧 32 条和新增 24 条组成，真/假各 28 条。新测试集 120 条，真/假各 60 条。Agent 在推理前筛查 191 个候选、排除 17 个；数据保留 AVeriTeC 标签和原文，未重新创造人工真值。',
           '', '## 开发比较', '', table(dev), '',
           'D：原文、背景和固定 QA 直接判断。F：原冻结流程。P1：严格抽取校验、一次纠错重试和失败回退。P2：在 P1 上增加有具体修改内容的反馈。',
           '', '![开发分项结果](development.png)', '',
           'UNKNOWN 和无效结果保留在总分母。准确率和覆盖率分母为全部 56 条；两项漏报的分母为 28 条反例，误报分母为 28 条正例。严格漏报只统计错误判为真的反例；“含弃答未检出”同时纳入未作出判断的反例。',
           '', '## 候选选择与新测试', '']
    if selection['selected_arm'] is None:
        lines += ['没有候选同时满足“开发准确率高于 D，且三项风险均不增加”的预定规则。**新 120 条测试集未运行，继续封存。** 本轮交付有效修复、开发负结果和 AI 语义评审，不宣称已提高泛化准确率。']
    else:
        require((runtime/'test.metrics.json').exists(),'Selected candidate requires completed test report')
        test=read(runtime/'test.metrics.json')
        test_audit=read(runtime/'test.audit.json')
        require(test_audit['passed'] and test_audit['tokenizer_replayed'] and
                test_audit['run_sha256']==test['audit']['run_sha256'], 'Test audit binding differs')
        write_new(out/'test.metrics.json',test)
        write_new(out/'test.audit.json',test_audit)
        write_new(out/'test.independent_check.json',independently_recount(test))
        plot(test,out/'test.png')
        lines += [f"按预定规则选中 **{selection['selected_arm']}**，冻结后在新 120 条上只运行一次。",'',table(test),'',
                  '![新测试分项结果](test.png)','',
                  '目标逐项结果：`'+json.dumps(test['classification_targets'],ensure_ascii=False)+'`。']
    lines += ['', '## 结果说明', '',
              'P1 相对旧 F 多判断对 1 条（34 对 33），但比 D 少 1 条（34 对 35）。P2 与 F 同为 33 条正确。P1/P2 没有把任何反例直接判真，但仍分别有 4/28、5/28 条反例未被检出；严格漏报为零不能解释为没有漏检。', '',
              'P1 的误报从 D 的 4/28 增至 10/28，P2 为 9/28。它们更容易判假，减少了部分漏报，却伤害了真实样本的判断。P2 的 45 次反馈修订说明反馈流程确实运行，不能证明这些修订有帮助。', '',
              '抽取位置正确也不代表语义正确。例如 MFR-1050 的引文漏掉“depending on the surface”，MFI-D-0028 的引文漏掉“某位警长说”这一归属关系；两条在 P1 中都从 D 的正确判断变成误报。它们说明限定条件和归属值得修复，但本轮比较不是逐因素因果实验，不能据此认定全部误报的原因。', '',
              '| 开发比较 | 准确率差（百分点） | 配对 95% 区间（百分点） | 仅基线正确 / 仅候选正确 |',
              '|---|---:|---:|---:|']
    for comparison,pair in dev['paired_comparisons'].items():
        lower,upper=pair['ci95']
        lines.append(f"| {comparison} | {pair['accuracy_gain']*100:+.2f} | [{lower*100:+.2f}, {upper*100:+.2f}] | {pair['baseline_only_correct']} / {pair['candidate_only_correct']} |")
    lines += ['', '这些是开发诊断区间：按类别分层、同一样本配对 bootstrap，10,000 次，seed 42。它们不是未曝光测试集上的泛化证明。小样本结果不支持声称任一候选优于 D；不得把未知的新测试结果写成失败或通过。', '',
              '本轮保留 P1/P2 初始比较，没有追加候选调参轮。按预定停止规则交付；若后续另立改进轮，应先在开发数据上检查限定条件、归属关系及反馈修订是否必要，记录新版本后再比较。现阶段继续以 D 作为准确率比较基线。', '',
              '## 抽取系统与成本', '',
              '| 组别 | 无可用引文 | 位置正确 / 接受引文 | 回退 D | 格式重试 | 反馈修订 | 生成 token | 总模型执行秒 |',
              '|---|---:|---:|---:|---:|---:|---:|---:|']
    for arm,d in dev['arms'].items():
        s=d['system']
        empty=s.get('samples_without_accepted_claim','不适用')
        positions=f"{s['exact_quotes']}/{s['accepted_quotes']}" if 'accepted_quotes' in s else '不适用'
        lines.append(f"| {arm} | {empty} | {positions} | {s['fallback_samples']} | {s['format_retries']} | {s.get('feedback_transitions',0)} | {s['generated_tokens_including_eos']} | {s['total_elapsed_seconds']:.1f} |")
    lines += ['', '耗时不包括模型加载、检查点写盘或 Agent 评审；失败尝试的成本全部保留。回退时若最后一轮还有部分逐字匹配引文，它们也不会进入裁决分析，单独计为未消费的部分抽取。',
              '', 'P1/P2 各进行了 9 次格式重试，各有 2 条最终回退到完整 D 输入。P2 有 1 条反馈到达 token 上限而无 EOS，按无效反馈处理，未据此启动修订。全部 729 次生成均保留并经过 tokenizer 重放；审计通过不要求每次生成都有效，而要求失败被正确处理、保留并计数。',
              '', '## 已有 60 条样本的 AI 语义基线', '',
              'E/F 的预测相同，评审一次并保留两组来源。以下区间表示争议判断对分数的影响，**不是统计置信区间**。', '',
              '| 指标 | 确定计数 / 分母 | 包含争议项的范围 |', '|---|---:|---:|']
    for key,label in [('fact_recall','事实提全'),('atomicity','独立主张'),('faithfulness','忠实原文'),
                      ('end_to_end_qualifier_retention','端到端限定条件保留')]:
        m=c[key];lines.append(f"| {label} | {m['definite']}/{m['denominator']} | {percent(m['lower'])}–{percent(m['upper'])} |")
    lines += [f"| 引文位置 | {c['counts']['exact_positions']}/{c['counts']['accepted_predictions']} | {percent(c['position_precision'])} |",'',
              f"在已确定匹配的事实中，限定条件保留为 {c['conditional_qualifier_retention']['definite_numerator']}/{c['conditional_qualifier_retention']['definite_denominator']}。这与全部 154 个参考限定条件为分母的端到端结果不同。",'',
              '主要问题是缺少主语的碎片、被拆开的比较关系、遗漏时间地点及把“某人声称”变成直接事实。位置正确只能说明复制准确，不能证明语义完整。十条样本没有可解析的预测数组，仍计入召回分母。', '',
              '这是同一 Agent 的两遍检查，尚无本任务的独立人工校准。精确评审服务版本无法固定；既有双方确认的参考答案保持原样，但模型输出的双人人工语义验收仍未完成。一个参考事实层级的争议已单列，未据此修改分母。没有入选候选，所以未追加候选在这 60 条上的语义回归；这些语义分数属于旧 E/F，不能当作 P1/P2 的分数。', '',
              '## 验证与复现', '',
              '- 旧 32 文件源码契约保持有效；30×3 边界补跑完成并通过 tokenizer 审计，已与旧新闻结果整合。',
              '- 新数据按固定来源重建，全部 JSON 字节一致；文本、文章、事件筛查与排除理由可追溯。',
              '- Python 最终全套 304 项全部通过，包括本地真实 Qwen tokenizer 检查及 E 盘选型路径回归。',
              '- 开发运行通过提示、控制流、token、分数算术和完整性审计；公开分类账本由独立计数复算。',
              '- 旧 32 条开发样本的 D/F 共 64 个结果，与旧运行的标签及逐次生成文本完全一致。',
              '- AI 指标、分类指标与位置指标分开。没有新增人工签名，没有合并通过率。', '',
              '推理结束后的选型步骤曾因旧程序限制原始文件必须在仓库内而失败。独立收尾脚本已支持 E 盘路径，重新审计并复算同一结果，保持原 42 文件执行契约和选型规则不变。没有重跑模型来替换结果；原失败状态和日志保留，恢复记录见 [selection_recovery.json](selection_recovery.json)。', '',
              '审计验证的是保存的分数算术、提示、token 和控制流，没有重新执行一次模型前向来独立核验每个 logit。数值复算也不等于独立语义评审。', '',
              '复现入口：[操作说明及命令](../../docs/PIPELINE_REPAIR_RUNBOOK.md)、[项目协议](../../docs/PIPELINE_REPAIR_PROTOCOL.md)、[CLI](../../scripts/benchmark_eval.py)、[数据清单](../../data/pipeline_repair_v1/manifest.json)、[Agent 规则](../../benchmark_eval/agent_rubric.md)、[本次检查记录](verification.json)。原始大文件保存在本地 E 盘，不进入仓库。', '',
              '本研究使用继承的 AVeriTeC 标签与固定 QA；不等同于从开放网络检索证据。保留集仅代表此前未用于本项目开发，不保证模型预训练未见。Agent 的事件筛查和语义判断均可能出错。', '']
    if selection['selected_arm'] is not None:
        cp,cr=read(out/'agent_candidate.packet.json'),read(out/'agent_candidate.review.json')
        cm=semantic_summary(cp,cr)
        require(cm==read(out/'agent_candidate.metrics.json'),'Candidate semantic summary differs')
        lines += ['## 已选候选的语义回归','',
                  '以下只是在已曝光 60 条上的辅助 AI 诊断；未据此修改候选或重新选型。','',
                  '| 指标 | 确定计数 / 分母 | 包含争议项的范围 |','|---|---:|---:|']
        for key,label in [('fact_recall','事实提全'),('atomicity','独立主张'),('faithfulness','忠实原文'),('end_to_end_qualifier_retention','端到端限定条件保留')]:
            v=cm['agent_semantic_metrics'][selection['selected_arm']][key]
            lines.append(f"| {label} | {v['definite']}/{v['denominator']} | {percent(v['lower'])}–{percent(v['upper'])} |")
    (out/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')
    manifest={'schema_version':1,'report_source_sha256':sha(Path(__file__)),
              'artifacts_sha256':{p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file()},
              'private_or_large_artifacts_included':False,'test_run':selection['selected_arm'] is not None}
    write_new(out/'publication.json',manifest)
    print(json.dumps({'output':str(out),'selected_arm':selection['selected_arm'],'independent_recount':True},indent=2))


if __name__=='__main__': main()
