"""Publish compact, reproducible tables for both development designs and fresh recheck."""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,require
from scripts.relation_semantic import same_or_new

ZH={'supports':'支持','contradicts':'反驳','unresolved':'证据不足'}
TYPES={'entity':'主体','time':'时间','quantity_unit':'数量/单位','negation':'否定','scope':'范围/条件','attribution':'归因'}


def frac(item):
    return f'{item["correct"]}/{item["total"]}'


def report(v1,dev,test,destination):
    bundles={}
    for name,directory in [('v1_development',v1),('v2_development',dev),('fresh',test)]:
        reg,run,scores=(read(directory/p) for p in ('registration.json','run.json','metrics.json'))
        require(scores['run_sha256']==sha(directory/'run.json'),'Metrics/run mismatch')
        require(run['registration_sha256']==sha(directory/'registration.json'),'Run/registration mismatch')
        bundles[name]=(reg,run,scores)
        for file in ('registration.json','metrics.json'):
            same_or_new(destination/name/file,read(directory/file))
            require(sha(destination/name/file)==sha(directory/file),'Export bytes differ')
    reg,run,m=bundles['fresh']
    require(reg['fresh_inputs_sha256']==bundles['v1_development'][0]['fresh_inputs_sha256'],'Fresh inputs changed')
    require(reg['fresh_expectations_sha256']==bundles['v1_development'][0]['fresh_expectations_sha256'],'Fresh expectations changed')
    same_or_new(destination/'inputs.json',reg['inputs'])
    same_or_new(destination/'expectations.json',reg['expectations'])
    selected=m['selected_arm']
    prior=reg['prior_arm']
    names={'B':'B：支持充分性＋能否共存','G':'G：短分析＋三选一','S':'S：直接三选一',
           'D':'D：原直接判定','R':'R：原关系卡后的最终判定'}
    lines=['# 语义判断修正与新样例复验','',
           f'新样例运行前选定的主方案：**{names[selected]}**。',
           '模型仍为 Qwen2.5-3B-Instruct，revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`，'
           'FP16/eager、seed 42、相同设备映射。未微调。', '',
           '先用旧的 24 条样例开发，再用固定的 36 条新主样例复验（每类 12 条），'
           '另有 12 条中性措辞变化和 12 条 QA 顺序变化，共 60 条新输入。'
           '新输入及预期答案的哈希在第一版开发之前固定，后续没有根据开发输出修改。'
           '预期答案由 Agent 编写，未独立人工裁决；这是小规模虚构逻辑诊断，不能代替真实新闻准确率。', '',
           '## 1. 开发过程及失败记录', '',
           '| 开发设计 | 支持 | 反驳 | 证据不足 | 总正确数 | 各选项顺序均一致 |',
           '|---|---:|---:|---:|---:|---:|']
    for name,arm in [('v1_development','S'),('v1_development','G'),('v2_development','B')]:
        metrics=bundles[name][2]
        a=metrics['arms'][arm]
        fields=[frac(a['by_class'][x]) for x in ZH]
        lines.append(f'| {names[arm]} | '+' | '.join(fields)+f' | {a["correct"]}/{a["total"]} | '
                     +frac(metrics['order_checks'][arm]['all_orders_agree'])+' |')
    lines+=['', '第一版 S/G 使用长规则说明和 A/B/C 完整候选序列评分；结果未达标，'
            '没有在新样例上悄悄换提示词。第二版 B 改成两个独立的 YES/NO 语义问题：', '',
            '1. 给定证据能否保证完整主张成立？',
            '2. 完整主张与全部证据是否可能同时为真？', '',
            'YES/YES → 支持；NO/NO → 反驳；NO/YES → 证据不足；YES/NO 为内部不一致，'
            '保留标记并返回证据不足；任一候选分数完全相等也保留标记并返回证据不足。'
            '这些回答仍由模型判断，代码只组合逻辑，不读取预期答案，也不按测试句模板硬编码判决。', '',
            '选择顺序预先固定为：最弱类别正确数、总正确数、顺序一致数，最后按简单性决胜。'
            'S/G 检查三个字母映射，B 检查两种 YES/NO 枚举顺序，两者不是完全相同的扰动。'
            '开发阶段允许这次方法调整；新样例结果没有用于再次选择方案。', '',
            '## 2. 新主样例：关系与最终判定', '',
            '| 方法 | 支持正确 | 反驳正确 | 证据不足正确 | 总正确数 | 三种证据均判对的组 |',
            '|---|---:|---:|---:|---:|---:|']
    for arm in ('B',prior,'D','R'):
        item=m['arms'][arm]
        values=[frac(item['by_class'][x]) for x in ZH]
        lines.append(f'| {names[arm]}'+('（预选主方案）' if arm==selected else '')+' | '+' | '.join(values)
                     +f' | {item["correct"]}/{item["total"]} | {frac(item["complete_triplets"])} |')
    lines+=['', '新方案的 relation 与规范化 verdict 由固定代码一一映射，是同一次判断，'
            '不能计算成两次独立成功。D/R 列统计原流程最后给用户的判定，R 的关系卡首行另保留在原始日志中。', '',
            f'预选方案相对 D：纠正 {m["paired_vs_D"]["corrected"]} 条、损害 {m["paired_vs_D"]["harmed"]} 条，'
            f'净变化 {m["paired_vs_D"]["net_correct"]:+d} 条。样例按组相关，不作统计显著性或新闻泛化结论。', '',
            '## 3. 两个语义环节分开统计', '',
            '| B 的问题 | 支持类答对 | 反驳类答对 | 证据不足类答对 | 合计 | YES/NO 顺序不变 |',
            '|---|---:|---:|---:|---:|---:|']
    for question,label in [('support','证据是否足够支持'),('compatible','主张和证据能否共存')]:
        item=m['binary_components'][question]
        values=[frac(item['by_relation'][x]) for x in ZH]
        lines.append(f'| {label} | '+' | '.join(values)+f' | {frac(item["correct"])} | {frac(item["order_unchanged"])} |')
    lines+=['',f'B 主样例的互相矛盾答案：{m["inconsistent_binary_answers"]}/36；'
            f'完全同分的二元答案：{m["tied_binary_answers"]}/72。'
            '这两个环节分别定位“证据是否覆盖完整主张”和“差异是否真的构成反证”，不与最终准确率合成一个通过率。', '',
            '## 4. 按关键条件查看判定错误', '',
            '| 条件类型 | B | '+prior+' | D | 原 R 最终 |','|---|---:|---:|---:|---:|']
    for dim,label in TYPES.items():
        values=[frac(m['arms'][a]['relation_by_critical_condition'][dim]) for a in ('B',prior,'D','R')]
        lines.append(f'| {label} | '+' | '.join(values)+' |')
    lines+=['', '这些是包含该关键条件的样例的关系正确数，不能称为独立的“条件抽取准确率”。'
            '没有生成看似完整却未经核验的六字段检查卡；本轮也未重新测量主张召回率和引文位置。', '',
            '## 5. 顺序与中性改写', '',
            '| 方法 | 各顺序均一致 | 各顺序均正确 |','|---|---:|---:|']
    for arm,item in m['order_checks'].items():
        lines.append(f'| {arm}（{item["orders"]} 种顺序） | {frac(item["all_orders_agree"])} | {frac(item["all_orders_correct"])} |')
    lines+=['','| 扰动 | 方法 | 判定不变 | 两次都正确 |','|---|---|---:|---:|']
    for kind,items in m['invariance'].items():
        for arm,item in items.items():
            lines.append(f'| {"中性措辞" if kind=="paraphrase" else "QA 换序"} | {arm} | {frac(item["unchanged"])} | {frac(item["both_correct"])} |')
    lines+=['', '中性措辞保留关键证据句原文，只改外层措辞和无关句。稳定但错误的输出不会计入“两次都正确”。', '',
            '## 6. 独立验收项', '', '| 预选方案的验收项 | 结果 |','|---|---|']
    for name,passed in m['gates'].items():
        lines.append(f'| {name} | {"达到" if passed else "未达到"} |')
    lines+=['', '不汇总成一个通过率；即使有提高，只要关键检查未达标，就不能说语义问题已经解决。', '',
            '## 7. 审计与运行记录', '',
            '候选评分保存完整字母/YES/NO 加 EOS 的逐 token 原始 logprob、熵与总分；'
            '它们不是实际生成答案的 logprob，也不是事实为真的概率。二元问题使用等长 YES/NO；'
            'S/G 使用等长 A/B/C。审计包含提示与 tokenizer 回放、完整候选分数求和、映射/真值表、'
            '运行时与权重哈希、全部原始日志和开发选择链接。不等于独立重算全部 forward。', '',
            '| 阶段 | 开始/冻结 UTC | 完成 UTC | 候选 forward | 生成调用 |',
            '|---|---|---|---:|---:|']
    for name,(r,u,_) in bundles.items():
        lines.append(f'| {name} | {r["created_at_utc"]} | {u["completed_at_utc"]} | {u["counts"]["candidate_forwards"]} | {u["counts"].get("generation_calls",0)} |')
    lines+=['', '候选 forward 是一次模型前向，生成调用内部会执行多次自回归前向；两列不要当成等价工作量相加。', '',
            '原始大文件均在 E 盘：', '',f'- `{v1.as_posix()}`',f'- `{dev.as_posix()}`',f'- `{test.as_posix()}`', '',
            '## 8. 逐条新主样例', '']
    inputs={r['id']:r for r in reg['inputs']}
    for row in m['ledger']:
        if row['kind']!='primary':
            continue
        source=inputs[row['id']]
        pred=row['predictions']
        checks=row['binary_checks']
        yesno=lambda v: 'YES' if v is True else 'NO' if v is False else '同分'
        lines += [f'### {row["id"]} — {row["group"]}', '',
                  '**主张：** '+source['text'], '', '**关键证据：** '+row['decisive_evidence'], '',
                  '**预期：** '+ZH[row['relation']]+'。'+row['critical_condition'], '',
                  '**实际：** '+'；'.join(f'{a}={ZH.get(pred[a],"解析失败")}' for a in ('B',prior,'D','R'))+'。',
                  f'B 的两个回答：充分支持={yesno(checks["full_support"])}；能共存={yesno(checks["can_coexist"])}。', '']
        if row['prior_analysis'] is not None:
            lines += ['G 的原始分析（不作为独立证据）：', '', '> '+row['prior_analysis'].replace('\n','\n> '), '']
    text='\n'.join(lines)+'\n'
    target=destination/'REPORT.md'
    target.parent.mkdir(parents=True,exist_ok=True)
    if target.exists():
        require(target.read_text(encoding='utf-8')==text,'Existing report differs')
    else:
        target.write_text(text,encoding='utf-8',newline='\n')
    return target


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--v1-development',required=True,type=Path)
    p.add_argument('--development',required=True,type=Path)
    p.add_argument('--test',required=True,type=Path)
    p.add_argument('--destination',required=True,type=Path)
    a=p.parse_args()
    print(report(a.v1_development,a.development,a.test,a.destination))
