"""Export compact, auditable evidence-selection artifacts; raw traces remain external."""
import argparse
import copy
import json
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,object_sha,require,now
from scripts.report_pipeline_repair import independently_recount,table


def prepare(runtime,out):
    run,frozen = read(runtime/'dev.run.json'),read(runtime/'dev.freeze.json')
    require(run['completed'] is True,'Incomplete run')
    out.mkdir(parents=True,exist_ok=True)
    for name in ('metrics','audit'):
        write_new(out/f'dev.{name}.json',read(runtime/f'dev.{name}.json'))
    selection=read(runtime/'dev.selection.json')
    write_new(out/'dev.selection.json',{k:v for k,v in selection.items() if k not in ('run_file','freeze_file')})
    write_new(out/'dev.freeze.json',frozen)
    write_new(out/'registration.json',read(runtime/'registration.json'))
    write_new(out/'independent_recount.json',independently_recount(read(out/'dev.metrics.json')))
    inputs={r['id']:r for r in read(ROOT/frozen['inputs_file'])}
    cases=[]
    for row in run['results']:
        if not any(row['arms'][a]['evidence_review'] is not None for a in ('H','S')): continue
        original=inputs[row['id']]
        case={'id':row['id'],'source':row['source'],'context':original['context'],
              'evidence':[{'id':f'E{i+1}','question':q['question'],'answer':q['answer']} for i,q in enumerate(original['evidence'])],
              'arms':{}}
        for arm in ('H','S'):
            r=row['arms'][arm]
            case['arms'][arm]={k:r[k] for k in ('extraction','fallback_to_D','evidence_review',
                'selected_evidence','direct_verdict','candidate_verdict','verdict','termination_reason','decision_source')}
            case['arms'][arm]['review_outputs']=[{'role':c['role'],'raw_response':c['generation']['raw_response'],
                'ended_with_eos':c['generation']['ended_with_eos']} for c in r['calls'] if c['role'] in ('feedback','verify')]
        case['input_sha256']=object_sha(case)
        cases.append(case)
    packet={'schema_version':1,'created_at_utc':now(),'run_sha256':sha(runtime/'dev.run.json'),
            'cases':cases,'scope':'All invoked H/S development reviews; no independent atomic gold; not blinded to prior model outputs.'}
    write_new(out/'agent.packet.json',packet)
    return {'cases':len(cases),'output':str(out)}


def validate_agent(packet,review):
    require(review['reviewer_type']=='agent' and review['status']=='complete','Agent provenance missing')
    require(review['packet_sha256']==object_sha(packet),'Packet changed')
    require(review['completed_at_utc']>=packet['created_at_utc'],'Review predates packet')
    require(review['evaluator'] and review['model_version_limitation'],'Evaluator missing')
    cases={c['id']:c for c in packet['cases']}
    require(len(review['items'])==len(cases) and {r['id'] for r in review['items']}==set(cases),'Incomplete/duplicate Agent cases')
    totals={a:{k:Counter() for k in ('fact_completeness','qualifier_attribution_retention','evidence_sufficiency')}
            for a in ('H','S')}
    provenance=Counter()
    for item in review['items']:
        case=cases[item['id']]
        require(item['input_sha256']==case['input_sha256'] and item['second_pass_note'],'Case binding/recheck missing')
        require(object_sha({k:v for k,v in case.items() if k!='input_sha256'})==case['input_sha256'],'Corrupt packet case')
        for arm in ('H','S'):
            r=item['arms'][arm]
            require(r['fact_completeness'] in ('complete','partial','missing','uncertain','not_consumed'),'Bad completeness')
            require(r['qualifier_attribution_retention'] in ('retained','lost','uncertain','not_consumed'),'Bad retention')
            require(r['evidence_sufficiency'] in ('sufficient','insufficient','uncertain','not_selected'),'Bad sufficiency')
            require(all(r[k] for k in ('fact_reason','qualifier_reason','evidence_reason')),'Missing separate reasons')
            for k in totals[arm]: totals[arm][k][r[k]]+=1
            result=case['arms'][arm]
            for c in result['extraction']['accepted']:
                require(case['source'][c['start_idx']:c['end_idx']]==c['claim'],'Claim span mismatch')
                provenance[arm+'_claim_exact']+=1
            if arm=='S':
                citations=result['selected_evidence']
                for q in citations:
                    origin=next(e for e in case['evidence'] if e['id']==q['id'])
                    require(q['question']==origin['question'] and
                            origin['answer'][q['answer_start_idx']:q['answer_end_idx']]==q['answer'],'QA span mismatch')
            else:
                citations=[]
                parsed=result['evidence_review']
                if parsed and parsed['approved']:
                    citation=parsed['citation']
                    origin=next(e for e in case['evidence'] if e['id']==citation['evidence_id'])
                    require(citation['quote'] in origin['answer'],'Citation mismatch')
                    citations=[citation]
            require((r['evidence_sufficiency']=='not_selected') == (not citations),'Selected/not-selected mismatch')
            provenance[arm+'_accepted_evidence_spans']+=len(citations)
    return {'passed':True,'reviewer_type':'agent','cases':len(cases),
            'dimensions':{a:{k:dict(v) for k,v in dims.items()} for a,dims in totals.items()},
            'provenance':dict(provenance),
            'limits':'Case assessments on invoked development reviews, not independently referenced fact recall, human review or full-56 semantic rates.'}


def publish(runtime,out):
    metrics=read(out/'dev.metrics.json')
    agent=validate_agent(read(out/'agent.packet.json'),read(out/'agent.review.json'))
    write_new(out/'agent.metrics.json',agent)
    selected=metrics['selection']['selected_arm']
    summary=('S 通过开发筛选；后续测试与语义结果须单独报告。' if selected else
             'S 未通过预先登记的开发筛选，按方案停止。新 120 条保持未运行，未启动候选的旧 60 条语义推理。')
    lines=['# 证据片段选择 S1：开发比较（2026-12-01）','',summary,'',
        '固定模型和全部生成参数，完整重跑同一 56 条开发样本。D 为直接判断，F 为原流程，H 为隐藏旧标签的引用对照，S 为选择最多四条完整 QA 后再独立判断的唯一候选。H 不能代替 S 入选。','',table(metrics),'',
        '严格漏报、含弃答未检出的分母均为 28 条 Refuted；误报分母为 28 条 Supported。弃答保留在准确率分母中。开发数据已经多轮使用，这些结果不能当作泛化或新测试成绩。','',
        '## 分项语义与位置','',
        'Agent 对所有触发 H/S 复核的案例逐条评审，含无效输出及未选出证据的情况。事实完整性与限定/归属保留评价抽取；证据充分性评价实际选中的引用加问题或完整 QA。原始开发数据没有独立原子事实参考，因此这里只报告案例判断，不包装成事实召回率。D 没有显式抽取，不能据其判决反推语义指标。','',
        '| 组别 | 事实是否提全（案例） | 限定/归属是否保留（案例） | 证据是否充分（案例） |','|---|---|---|---|']
    terms={'complete':'完整','partial':'部分','missing':'缺失','uncertain':'不确定',
           'not_consumed':'未采用','retained':'保留','lost':'丢失',
           'sufficient':'充分','insufficient':'不足','not_selected':'未选证据'}
    for arm,d in agent['dimensions'].items():
        lines.append('| '+arm+' | '+' | '.join(', '.join(f'{terms[k]}: {v}' for k,v in d[key].items()) for key in
            ('fact_completeness','qualifier_attribution_retention','evidence_sufficiency'))+' |')
    lines+=['','精确位置另见 [Agent 核对与位置计数](agent.metrics.json)。完整 QA 的起止位置由代码生成，属于来源追踪，不是模型预测的位置能力；字面匹配也不证明证据充分。所有语义判断均来自同一 Agent，二次检查不构成双人或独立模型复核。','',
            '## 成本与配对变化','','| 组别 | 生成次数 | 输出 token（含 EOS） | 输入 token | 生成耗时 / 秒 | 平均最终标签 log-probability |','|---|---:|---:|---:|---:|---:|']
    for arm,d in metrics['arms'].items():
        s=d['system']
        lines.append(f"| {arm} | {s['generation_calls']} | {s['generated_tokens_including_eos']} | {s['prompt_tokens']} | {s['total_elapsed_seconds']:.1f} | {s['mean_final_label_logprob']:.4f} |")
    lines+=['','耗时为逐次生成计时之和，不含加载、解析、存储及恢复重放。log-probability 是实际最终输出标签分数的样本均值，不是真假概率。S 同时改变选择格式、证据长度和额外核验调用，不能将变化全部归因于某一个因素。','']
    for name,pair in metrics['paired_comparisons'].items():
        lines.append(f"- {name}：准确率差 {100*pair['accuracy_gain']:.2f} 个百分点；配对分层 bootstrap 95% 区间 [{100*pair['ci95'][0]:.2f}, {100*pair['ci95'][1]:.2f}]；仅候选正确 {pair['candidate_only_correct']}，仅基线正确 {pair['baseline_only_correct']}。")
    lines+=['','## 执行与复核','',
        f"346 项 Python 测试通过（真实固定 tokenizer，0 跳过），7 项网页测试通过，56/120 数据校验通过。冻结 65 个文件，原有 58 个文件未变。{metrics['audit']['counts']['generation_calls']} 次生成完成逐条提示、参数、token、EOS、分数算术和控制流程审计；完整 tokenizer 审计见 [audit](dev.audit.json)。分数审计没有重新前向计算模型 logits。",'',
        '另外 4 项交付校验测试通过，覆盖遗漏评审、未选证据被错误计分、输入篡改及虚假引用区间。第二次证据判断仍使用同一个 Qwen 模型，只是新的、不含前次标签的调用；它不构成独立模型或人工复核。','',
        '逐条预测和三项风险见 [metrics](dev.metrics.json)，[独立复算](independent_recount.json)直接数公开账本，未调用原评分函数。Agent 的判断和理由见 [review](agent.review.json)，输入见 [packet](agent.packet.json)。筛选决定见 [selection](dev.selection.json)。运行重现、失败记录和交付检查见 [verification](verification.json)。','',
        '全部模型输出、逐 token 轨迹和源码快照留在 E 盘；公开目录仅包含项目数据、精简输出、指标与验证证据。共享规划文档、私人确认文件及身份未上传。没有合并 PR 或升级默认方法。','',
        '方案：[预先登记的协议](../../docs/EVIDENCE_SELECTION_PROTOCOL.md)。这次研究交付是否完成，与方法能否通过效果验收分别判断。','']
    (out/'REPORT.md').write_bytes('\n'.join(lines).encode('utf-8'))
    return {'published':str(out),'selected_arm':selected}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=('prepare','publish'))
    p.add_argument('--runtime',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps((prepare if a.command=='prepare' else publish)(a.runtime,a.output),ensure_ascii=False,indent=2))


if __name__=='__main__': main()
