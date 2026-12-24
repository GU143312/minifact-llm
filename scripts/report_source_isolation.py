"""Build a compact research delivery; large traces and checkpoints stay on E:."""
import json
import sys
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,write_new,now,require
from source_isolation import interface as api
BASE=Path('E:/MiniFact-LLM-runtime/experiments');DEST=ROOT/'reports/source_isolation_20261202'
NAMES={'JF':'联合＋自由生成','JC':'联合＋约束解码','SF':'拆分＋自由生成','SC':'拆分＋约束解码'}

def main():
    summary={'created_at_utc':now(),'formal_human_accuracy':None,'production_promotion':False,'stages':{}};cases=[]
    for stage in ('dev','validation'):
        d=BASE/f'source_isolation_{stage}_20261202';r=read(d/'registration.json');m=read(d/'metrics.json');run=read(d/'run.json')
        content=read(BASE/'source_isolation_review_20261202'/(stage+'_content_metrics.json'))
        fallback={}
        for arm in r['arms']:
            corr=harm=0
            for row in m['ledger']:
                p=row['predictions'];ref=row['reference_relation'];a=p[arm+'_fallback'];b=p['direct']
                corr+=a==ref and b!=ref;harm+=a!=ref and b==ref
            fallback[arm]={'corrected':corr,'harmed':harm}
        summary['stages'][stage]={'registration_sha256':sha(d/'registration.json'),'run_sha256':sha(d/'run.json'),
            'metrics_sha256':sha(d/'metrics.json'),'content_metrics_sha256':sha(BASE/'source_isolation_review_20261202'/(stage+'_content_metrics.json')),
            'format':m['format_counts'],'cost':m['cost'],'content':content['totals'],'classes':m['cells'],'fallback':fallback,
            'first_rejection_reasons':{a:dict(Counter(str(v[a]['error']) for v in m['structures'].values() if api.label(v[a])=='execution_failure')) for a in r['arms']},
            'audited_generation_records':m['actual_generation_records_replayed']}
        by={(x['id'],x['arm']):x for x in content['ledger']}
        for row,ref,saved in zip(r['inputs'],r['references'],run['results']):
            pred=next(x for x in m['ledger'] if x['id']==row['id'])
            cases.append({'stage':stage,'id':row['id'],'input':row,'reference':ref,'predictions':pred['predictions'],
                'outputs':{a:{'raw_responses':{mode:saved['calls'][a+'_'+mode]['generation']['raw_response'] for mode in api.MODES[a]},
                    'engine':{k:v for k,v in m['structures'][row['id']][a].items() if k not in ('decodes','structure')},
                    'content_review':by[row['id'],a]} for a in r['arms']}})
    summary['actual_task_generations']=sum(v['audited_generation_records'] for v in summary['stages'].values())
    require(summary['actual_task_generations']==104,'Task generation census')
    DEST.mkdir(parents=True,exist_ok=True)
    write_new(DEST/'summary.json',summary);write_new(DEST/'case_ledger.json',{'scope':'Agent draft references and nonblind content judgments','cases':cases})
    write_new(ROOT/'data/source_isolation_news_20261202.json',read(BASE/'source_isolation_validation_20261202/bundle.json'))
    write_new(DEST/'selection.json',read(BASE/'source_isolation_validation_20261202/selection.json'))
    pool=read(BASE/'source_isolation_selection_20261202/pool.json')
    selected_ids={x['id'] for x in read(BASE/'source_isolation_validation_20261202/bundle.json')['inputs']}
    write_new(DEST/'source_provenance.json',{'source_sha256':pool['source_sha256'],'license':pool['license'],
        'samples':[{k:v for k,v in c.items() if k!='input'}|{'id':c['input']['id']} for c in pool['candidates'] if c['input']['id'] in selected_ids]})
    write_new(DEST/'rubric.json',read(BASE/'source_isolation_review_20261202/rubric.json'))
    for stage in ('dev','validation'):
        write_new(DEST/(stage+'_content_metrics.json'),read(BASE/'source_isolation_review_20261202'/(stage+'_content_metrics.json')))
    lines=['# 下一轮验证：输入拆分与 JSON 约束解码','',
      '日期：2026-12-02（北京时间）。本轮没有微调，也没有切换模型或推广生产默认方案。',
      '', '本轮把两个问题分开：约束生成能否修复格式；把原句与证据拆开处理能否提高原句事实及条件的保留。开发8条做四组对照，新新闻12条固定比较联合约束、拆分约束和直接三分类，共104次实际任务生成，另有3次中性运行检查。',
      '', '**验收结论：两个冻结配置均未通过。** 新样例两组schema均12/12合格，但联合组原句事实0/15，拆分组5/15；拆分组条件17/45，完整忠实事实0/15。两组都没有输出可用的三分类关系，回退结果与直接分类完全相同，因此本轮没有观察到最终判定提升。',
      '', '**所有新结构、样本分层和语义核对均为同一 Agent 的草稿及非盲评阅，尚未经人工确认。下列是探索性的参考一致性与内容指标，不是正式人工准确率。**',
      '', '## 配置与可比较范围','',
      '- Qwen/Qwen2.5-3B-Instruct；revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`；BF16/eager、greedy、seed42、TF32关闭；同一 GPU5GiB/CPU4GiB 配置。',
      '- 联合抽取每条最多2048输出token；拆分的原句、证据各1024，总上限相同，实际输入量、调用次数和耗时并不相同。直接判定最多16token。没有成功导向的自动修复或筛选重跑。',
      '- 同一抽取方式中，自由／约束两组的提示词和输入token完全相同；开发阶段共24对输入核验。约束只改变允许的后续token。拆分同时改变可见信息、任务体积和调用次数，不能把效果全部归因于信息隔离。',
      '- 拆分C只看原句及允许的上下文；拆分E看原句和QA，不看生成的C。参考答案不进入提示词或schema。上下文中的说话人和发布日期仍可能被模型错误写进事件，这是另一种污染。',
      '- 相比上一轮，本轮提示词有变化。因果比较限于本轮内部，不能把跨轮差异全部算给约束解码。',
      '', '## 样本','',
      '开发8条为已经暴露的问题样例。新样例来自固定 AVeriTeC 缓存，原始3568条经过自动规则后剩552条候选；按固定hash顺序核对至第258条，取支持／反驳／证据不足／需澄清各3条。原文和保留QA完整、不截断；按历史文本、文章相似度及Agent逐条事件核对进行排除。预览还看过后续23条，但未进入取样。',
      '', '支持例是印度股指单日涨幅、威斯康星县汽车盗窃、尼日利亚疫苗生产年代。新样例在此轮推理前固定；未根据开发组胜负选择方法。这是有意分层的小样本，不代表现实标签分布，也不证明对该模型预训练完全陌生。',
      '', '筛选采取完整命题口径：没查到记录不等于事件不存在；所有权不等于占用；妇女人数不等于孕次；发布时间不等于事件时间。近似支持候选的排除理由见 selection.json。来源是数据集提供的QA，本轮没有重新核验每个网页的真实可靠性。',
      '', '## 分开报告的指标','',
      '“原始内容”包括格式不合格但可读的输出；“可执行内容”只计整包通过独立schema、原文引文和操作数检查的输出。两者都保留全部样本分母。独立事实不等于字段数，原句整体引文不会自动给所有事实加分。条件允许对正确的相关片段给部分分；完整忠实还要求核心命题、全部条件和没有新增错误。',
      '']
    for stage,title in [('dev','开发：8条，12个独立事实、29个条件'),('validation','新样例：12条，15个独立事实、45个条件')]:
        s=summary['stages'][stage];lines+=['### '+title,'','| 方法 | Schema合格 | 可执行包 | 原始事实识别 | 原始条件保留 | 可执行事实识别 | 完整忠实事实（原始） |','|---|---:|---:|---:|---:|---:|---:|']
        for a,c in s['content'].items():
            f=s['format'][a];lines.append(f"| {NAMES[a]} | {f['schema_valid_packets']}/{f['packets']} | {f['executable_packets']}/{f['packets']} | {c['raw_identified_facts']}/{c['reference_facts']} | {c['raw_retained_qualifiers']}/{c['reference_qualifiers']} | {c['executable_identified_facts']}/{c['reference_facts']} | {c['raw_fully_faithful_facts']}/{c['reference_facts']} |")
        lines+=['','| 方法 | 位置正确的原始引文尝试 | 可执行包中已验证引文数 | 有新增原句错误的包 | 证据型原句替换 | E沿用未获答案支持的C断言 |','|---|---:|---:|---:|---:|---:|']
        for a,c in s['content'].items():
            lines.append(f"| {NAMES[a]} | {c.get('raw_citation_exact',0)}/{c.get('raw_citation_attempted',0)} | {c.get('accepted_exact_citations',0)} | {c['introduced_claim_error_packets']}/{c['packets']} | {c['evidence_to_claim_change_packets']}/{c['packets']} | {c['claim_to_evidence_change_packets']}/{c['packets']} |")
        lines+=['','引文位置按原始 `source[start_idx:end_idx] == quote` 核验；非法来源、丢失引文和错误重复序号各自留痕。原始引文表只统计可解析JSON里的引文尝试；不可解析输出没有被算作成功。可执行引文正确率是检查器强制条件，不能推出其所引用的内容支持生成事实。','',
            '| 方法 | 支持一致 | 反驳一致 | 证据不足一致 | 需复核标签一致 | 执行失败 |','|---|---:|---:|---:|---:|---:|']
        for a in ['direct','reference_structure']+list(s['format']):
            cells=s['classes'][a];values=cells['by_reference_class'];name=NAMES.get(a,{'direct':'直接三分类','reference_structure':'参考结构替代输入（Agent草稿）'}.get(a,a))
            vals=[f"{values[k]['agree']}/{values[k]['total']}" for k in ('supports','contradicts','unresolved','needs_review')]
            lines.append('| '+name+' | '+' | '.join(vals)+f" | {cells['prediction_counts'].get('execution_failure',0)} |")
        lines+=['','直接三分类没有“有歧义”选项，其复核列用于显示接口边界。抽取后返回“需复核”也可能仅因为主张数组为空；标签一致不代表识别了具体歧义。未把几类合成为一个通过率。','']
        lines+=['回退到直接分类后的纠正／损害：'+ '；'.join(f"{NAMES[a]}纠正{v['corrected']}、损害{v['harmed']}" for a,v in s['fallback'].items())+'。','']
    lines+=['## 结果解释与验收','',
      '1. **格式问题得到缓解，语义问题没有随之消失。** 开发联合组schema从0/8升到8/8，拆分组从3/8升到8/8；独立操作数/引文检查后只剩1/8和3/8可执行。schema不检查真伪，也没有编码全部类型之间的约束。',
      '   同样的拆分输入下，自由生成识别4/12个开发事实，约束生成识别3/12；EB29的给药数量片段在约束输出里丢失。格式修复改变了生成路径，不能假定它只补标点而不影响内容。这里也没有证明更严格的类型条件schema无用。',
      '2. **联合组的空主张是关键失败模式。** 开发两组联合抽取的可读内容均没有保留原句事实。拆分提取到更多片段，但遗漏、条件错绑、上下文时间/归因注入仍在。空数组模板是否诱导这种行为只是待检验假设，本轮不能把它解释成模型普遍不具备联合抽取能力。',
      '3. **不能把“没有证据改写原句”单独当成功。** 空主张也会得到零改写；必须同时满足事实覆盖和条件保留。E仍能看到原句，已观察到E沿用原句断言但得不到答案支持的现象。这里的污染计数是文本对应的候选诊断；问题文本也可能带有相同前提，并不证明该错误一定由C可见性因果造成。',
      '4. **精确引文不保证事实正确。** 如原文QA回答“No”，生成的证据仍写“372,000张选票被拒”；引用的“No”位置可以完全正确，所表达的关系却相反。',
      '5. **程序推理与抽取需要分开修复。** 当前Agent参考结构在疫苗年代例上仍不能自动匹配“1976—1987生产”与“两年代有生产能力”。按本次参考理解，这是一项有边界的时间区间/能力推导问题，不应让抽取器偷偷改写证据来迁就程序。',
      '', '本轮不通过原定验收：尚未达到事实90%、条件95%、无新增错误且有效判定的要求。即使结构能运行，也不能以空事实或有错的片段宣称准确率提高。参考未获人工确认进一步限制了研究结论。生产默认方案保持不变。',
      '', '## 成本与概率','',
      '| 阶段/方法 | 调用数 | 输入token | 输出token | 生成秒数 | 原始top1被屏蔽步数 | 平均原始log-probability | 平均掩码后log-probability |','|---|---:|---:|---:|---:|---:|---:|---:|']
    for stage,s in summary['stages'].items():
        for a,cost in s['cost'].items():
            c=s['content'][a];raw=c['raw_logprob_sum']/c['raw_logprob_token_count'];masked=c['masked_logprob_sum']/c['masked_logprob_token_count'] if c['masked_logprob_token_count'] else None
            lines.append(f"| {stage}/{a} | {cost['calls']} | {cost['input_tokens']} | {cost['generated_tokens']} | {cost['seconds']:.1f} | {cost['forced_steps']} | {raw:.4f} | {masked:.4f} |" if masked is not None else f"| {stage}/{a} | {cost['calls']} | {cost['input_tokens']} | {cost['generated_tokens']} | {cost['seconds']:.1f} | {cost['forced_steps']} | {raw:.4f} | — |")
    lines+=['','均值按非特殊输出token加权，不是样本均值，更不是真值置信度。不同输出长度/内容下不能用更接近0的logprob排名事实正确性。掩码归一化分布与原始模型分布分开报告。时间为调用墙钟时间，不含模型加载和审计；CPU复放可能影响同机吞吐，不作严格性能基准。',
      '', '## 工程核验与已知边界','',
      '- 固定LM Format Enforcer0.11.3、interegular0.3.3、pydantic1.10.26，均为SHA核验的增量依赖；原有40个包版本不变。',
      '- 中性检查：旧/新自由生成的输入输出token相同，原始logprob差0；约束中性输出86token、schema通过，但内容本身并不正确，不把它当语义成功。',
      '- 冻结推理实现时工程测试455项通过、无跳过；后续取样/审计/报告脚本另经编译与交付核验。104次任务生成均有逐token记录，并复放约束前缀、允许集合hash、实际token和终止条件。24对自由/约束输入token一致。',
      '- 初始依赖测试发现LMFE重置parser配置，以及某些合法合并标点token路径未被接受；适配配置，测试完整Unicode替代路径。保留失败记录，不宣称库接受所有合法BPE路径；没有修改第三方库。',
      '- 前一轮冻结源码/交付哈希继续验证；没有重新计算旧结果覆盖历史，没有把本轮样本包装成独立盲测。',
      '', '## 下一步（本轮尚未执行）','',
      '先用中性小例单独检验空数组模板的影响，以及去掉上下文/原句对证据抽取的影响；每次只改一个因素。再测试更短的事实接口：让模型表达最少的语义字段，由程序定位引文及重复位置，保留找不到/多义失败，不让模型猜索引。最后以新的保留样例比较3B与7B在同一接口上的能力，再决定是否需要训练；不根据本轮12条继续调提示词后重报它们的成绩。',
      '', '## 文件与复现','',
      '- `data/source_isolation_news_20261202.json`：标准化12条输入、分层参考与来源许可。',
      '- 本目录 `case_ledger.json`：每条原文/证据、各组完整生成文本、语义核对和程序结果；`rubric.json`：独立事实/条件分母；`selection.json`：258条筛选记录。',
      '- `summary.json` 与 `*_content_metrics.json`：分开的格式、事实、条件、引文、类别与成本统计。',
      '- 完整模型、token轨迹、冻结注册、依赖清单和日志保存在 `E:/MiniFact-LLM-runtime/`；本轮只新增文件，没有提交、推送或覆盖旧README。',
      '', '```powershell',
      "& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' scripts/source_isolation.py audit --directory E:/MiniFact-LLM-runtime/experiments/source_isolation_dev_20261202",
      "& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' scripts/source_isolation.py audit --directory E:/MiniFact-LLM-runtime/experiments/source_isolation_validation_20261202",
      "& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' scripts/verify_news_structure_delivery.py",
      "& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' scripts/verify_source_isolation_delivery.py",'```','',
      'AVeriTeC：Schlichtkrull、Guo、Vlachos（2023），固定revision `7c62d1ec8df3fb560d6efe2b85fa191135636f81`，CC BY-NC 4.0。该许可不等于所有被引网页均同许可；这里只保留基准提供的短QA。未复制共享计划文档。','']
    p=DEST/'REPORT.md';require(not p.exists(),'Report exists');p.write_text('\n'.join(lines),encoding='utf-8')
    print({'task_generations':104,'cases':len(cases),'report':str(p)})

if __name__=='__main__':main()
