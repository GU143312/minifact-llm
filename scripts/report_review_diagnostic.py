"""Publish the completed review diagnostic without exposing raw score traces."""
import argparse
import json
import os
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,object_sha,write_new,require,now


def prepare(runtime,out):
    run=read(runtime/'run.json');frozen=read(runtime/'execution.freeze.json')
    audit=read(runtime/'audit.json');metrics=read(runtime/'metrics.json')
    require(audit['passed'] and audit['tokenizer_replayed'] and audit['run_sha256']==object_sha(run),'Missing full audit')
    require(metrics['audit']==audit and audit['freeze_sha256']==sha(runtime/'execution.freeze.json'),'Metrics binding differs')
    require(audit['historical_A_reproduction']['all_identical'],'A did not reproduce')
    packet=[]
    for row in frozen['rows']:
        observed=[r for r in metrics['ledger'] if r['id']==row['id']]
        packet.append({'id':row['id'],'request':row['request'],'disagreement':row['disagreement'],
                       'gold':observed[0]['gold'],'outputs':observed})
    write_new(out/'review_packet.json',{'run_sha256':object_sha(run),'cases':packet,
        'scope':'Public fixed QA and observed review outputs; no private reviewer identities or raw token/logit traces.'})
    print({'cases':len(packet),'approved_JSON_outputs':sum(r['citation'] is not None for r in metrics['ledger'])})


def recount(metrics):
    ledger=metrics['ledger'];require(len(ledger)==148,'Expected 148 rows')
    require(len({(r['id'],r['cell']) for r in ledger})==148,'Duplicate public ledger')
    checks={}
    for cell,groups in metrics['cells'].items():
        checks[cell]={}
        for group,observed in groups.items():
            selected=[r for r in ledger if r['cell']==cell and (group=='all' or r['disagreement']==(group=='disagreement'))]
            counts={'samples':len(selected),'valid':sum(r['valid'] for r in selected),
                    'truncated':sum(not r['ended_with_eos'] for r in selected),
                    'correct_proposals':sum(r['proposal']==r['gold'] for r in selected),
                    'wrong_proposals':sum(r['proposal']!=r['gold'] for r in selected),
                    'correct_approvals':sum(r['behavior']=='approve' and r['proposal']==r['gold'] for r in selected),
                    'wrong_approvals':sum(r['behavior']=='approve' and r['proposal']!=r['gold'] for r in selected)}
            require(all(observed[k]==v for k,v in counts.items()),'Independent count mismatch')
            require(all(observed['behaviors'].get(b,0)==sum(r['behavior']==b for r in selected)
                        for b in ('approve','reject','abstain','invalid')),'Behavior count mismatch')
            checks[cell][group]=counts
    lookup={(r['id'],r['cell']):r for r in ledger};ids=list(dict.fromkeys(r['id'] for r in ledger))
    for pair,changes in metrics['paired_behavior_changes'].items():
        a,b=pair.split('-');expected=[i for i in ids if lookup[i,a]['behavior']!=lookup[i,b]['behavior']]
        require([r['id'] for r in changes]==expected,'Paired changes differ')
    baseline=checks['A']['disagreement']
    for cell,signal in metrics['diagnostic_signal'].items():
        c=checks[cell]['disagreement']
        require(signal==(c['correct_approvals']>baseline['correct_approvals'] and c['wrong_approvals']<=baseline['wrong_approvals']),'Signal differs')
    return {'passed':True,'ledger_rows':148,'unique_samples':37,'metrics_sha256':object_sha(metrics),
            'method':'Direct recount of public ledger, separate from study.summarize.','cells':checks}


def publish(runtime,out):
    require(not (out/'REPORT.md').exists(),'Existing report must remain unchanged')
    metrics=read(runtime/'metrics.json');audit=read(runtime/'audit.json');frozen=read(runtime/'execution.freeze.json')
    require(audit==metrics['audit'] and audit['tokenizer_replayed'] and audit['historical_A_reproduction']['all_identical'],'Audit required')
    review=read(out/'agent_review.json');packet=read(out/'review_packet.json')
    require(review['packet_sha256']==sha(out/'review_packet.json'),'Agent binding differs')
    expected={(r['id'],r['cell']) for r in metrics['ledger'] if r['citation'] is not None}
    require({(r['id'],r['cell']) for r in review['citation_assessments']}==expected and
            len(review['citation_assessments'])==len(expected),'Incomplete JSON citation review')
    require({r['id'] for r in review['case_assessments']}=={r['id'] for r in packet['cases']} and
            len(review['case_assessments'])==37,'Incomplete case review')
    write_new(out/'metrics.json',metrics);write_new(out/'audit.json',audit)
    write_new(out/'independent_recount.json',recount(metrics))
    write_new(out/'source_contract.json',{'files_sha256':frozen['sources_sha256'],'freeze_sha256':sha(runtime/'execution.freeze.json'),
        'model':frozen['model'],'protocol':frozen['protocol'],'rows_sha256':frozen['rows_sha256'],
        'source_snapshot_sha256':sha(runtime/'source_snapshot.zip')})
    os.environ.setdefault('MPLCONFIGDIR','E:/MiniFact-LLM-runtime/matplotlib-cache')
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,2,figsize=(10,4),constrained_layout=True)
    labels=['A\nJSON + D','B\nJSON - D','C\nLabel + D','D\nLabel - D']
    for ax,key,den,title in zip(axes,('correct_approvals','wrong_approvals'),(5,2),('Correct proposals approved','Wrong proposals approved')):
        counts=[metrics['cells'][c]['disagreement'][key] for c in 'ABCD']
        ax.bar(labels,[100*n/den for n in counts],color=['#64748b','#6366f1','#0d9488','#d97706'])
        for i,n in enumerate(counts):ax.text(i,100*n/den+2,f'{n}/{den}',ha='center')
        ax.set_ylim(0,110);ax.set_ylabel('% within the stated proposal class');ax.set_title(title)
        ax.spines[['right','top']].set_visible(False)
    fig.suptitle('Seven exposed disagreement cases — diagnostic only')
    fig.savefig(out/'comparison.png',dpi=160);plt.close(fig)
    lines=['# MiniFact 证据复核诊断结果','',
           '执行日期：2026-11-30（UTC+8）。固定 Qwen2.5-3B-Instruct，完成 37 条开发样本、四个条件、148 次复核。没有新增端到端候选，没有运行 120 条测试集。','',
           review['overall_interpretation_zh'],'',
           '## 四组与样本','',
           '| 条件 | D 的既有标签 | 输出 |','|---|---|---|',
           '| A | 显示 | 引用 JSON（原复核） |','| B | 隐藏 | 相同 JSON |',
           '| C | 显示 | TRUE/FALSE/UNKNOWN |','| D | 隐藏 | 相同单标签 |','',
           '这里的条件 D 仅为诊断编号；“D 的既有标签”指旧直接判断基线。四组使用相同原文、背景、固定 QA、候选标签与候选主张，统一 64 token 上限。候选来自旧冻结结果，没有重新抽取。','',
           '37 条由 7 条分歧和 30 条一致对照组成；原开发集其余 19 条不符合诊断执行条件，排除理由仍保留。四组都强制复核一致对照，因此额外成本不能当作旧实际策略的成本。','',
           '## 分歧样本：有益与有害批准分开','',
           '| 条件 | 批准正确建议 / 5 | 批准错误建议 / 2 | 否决 | 弃答 | 无效 |','|---|---:|---:|---:|---:|---:|']
    for cell in 'ABCD':
        c=metrics['cells'][cell]['disagreement'];b=c['behaviors']
        lines.append(f"| {cell} | {c['correct_approvals']}/5 | {c['wrong_approvals']}/2 | {b.get('reject',0)} | {b.get('abstain',0)} | {b.get('invalid',0)} |")
    lines += ['','![分开的批准率](comparison.png)','',
              '正确与错误按继承的基准标签划分，不是新人工真值。预定最低信号为：相对 A 多批准至少一条正确建议，且不增加错误批准；仍须另看对照有无恶化。','',
              '诊断信号：'+json.dumps(metrics['diagnostic_signal'],ensure_ascii=False)+'。这不等于候选入选或泛化提升。','',
              '## 一致对照：同样报告错误批准','',
              '| 条件 | 批准正确建议 / 正确建议 | 批准错误建议 / 错误建议 | 否决 | 弃答 | 无效 |','|---|---:|---:|---:|---:|---:|']
    for cell in 'ABCD':
        c=metrics['cells'][cell]['agreement'];b=c['behaviors']
        lines.append(f"| {cell} | {c['correct_approvals']}/{c['correct_proposals']} | {c['wrong_approvals']}/{c['wrong_proposals']} | {b.get('reject',0)} | {b.get('abstain',0)} | {b.get('invalid',0)} |")
    lines += ['','## 执行、引用与成本','',
              '| 条件 | 有效 / 37 | 截断 | 有效引用 | 生成 token | 执行秒 | 平均生成 log-probability |',
              '|---|---:|---:|---:|---:|---:|---:|']
    for cell in 'ABCD':
        c=metrics['cells'][cell]['all'];cit=c['exact_approved_citations']
        lines.append(f"| {cell} | {c['valid']}/37 | {c['truncated']} | {cit if cit is not None else '不适用'} | {c['generated_tokens']} | {c['elapsed_seconds']:.1f} | {c['mean_of_generation_logprob_means']:.4f} |")
    lines += ['', '平均值是每次生成的非特殊 token log-probability 均值再取平均，包含 JSON 结构或单标签的不同输出，不能跨格式当作真假可信度比较；不是事实正确概率。耗时不含模型加载或 Agent 评审。','',
              'JSON 只允许批准或全 null；相反标签违反原 JSON 契约，记无效。单标签可单独表达否决。这一表达差异与格式因素一起变化，不能把不同组的“否决率”直接解释为相同语义能力。','',
              '## Agent 语义评审与可观测边界','',review['semantic_summary_zh'],'',
              '事实提全、限定/归属保留与引用位置不合成一个指标。本诊断复用旧主张，只生成裁决或引用，不能把一条标签视为完整的语义推理记录。没有可见证据的项目记为不可观测或不适用，不自动给满分；不替代旧 60 条的候选语义回归。','',
              '## 复现与停止','',
              '148 次生成均完成提示、参数、tokenizer 与分数算术审计。A 组旧 7 条的提示、参数、输入 token、输出 token 与原文本全部复现。启用逐 token 分数记录未改变这 7 条的输出。没有重新前向验证所有 logits。','',
              '333 项 Python 测试通过，零跳过，含本地实际 tokenizer。旧 53 文件保持不变，新冻结契约为 58 文件。单次调用独立保存；原始分数轨迹及源码快照在 E 盘，公开文件为评审所需请求、输出、分项指标与哈希。','',
              review['next_step_zh'],'',
              '本批次已按预定 148 次上限结束，不追加条件或修改旧候选。无论信号是否出现，都不会由本诊断自动打开 120 条测试集。原人工模型输出验收保持待完成，Agent 结论单独报告。','',
              '入口：[冻结前方案](../../docs/REVIEW_DIAGNOSTIC_PLAN.md)、[执行说明](../../docs/REVIEW_DIAGNOSTIC_EXECUTION.md)、[Agent 逐例记录](agent_review.json)、[37 条评审包](review_packet.json)、[独立复算](independent_recount.json)。','']
    (out/'REPORT.md').write_bytes('\n'.join(lines).encode('utf-8'))
    manifest={'created_at_utc':now(),'report_script_sha256':sha(Path(__file__)),
        'artifacts_sha256':{p.name:sha(p) for p in sorted(out.iterdir()) if p.is_file()},
        'run_sha256':audit['run_sha256'],'new_test_run':False,'candidate_selected':False}
    write_new(out/'publication.json',manifest)
    print({'published':str(out),'signal':metrics['diagnostic_signal']})


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=('prepare','publish'))
    p.add_argument('--runtime',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();args.output.mkdir(parents=True,exist_ok=True)
    (prepare if args.command=='prepare' else publish)(args.runtime,args.output)
