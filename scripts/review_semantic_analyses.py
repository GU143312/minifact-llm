"""Validate explicit Agent review decisions against the exact generated analyses."""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,require
from scripts.relation_semantic import same_or_new


def build(directory, decisions, destination):
    run,reg,metrics=(read(directory/f) for f in ('run.json','registration.json','metrics.json'))
    require(metrics['run_sha256']==sha(directory/'run.json'),'Metrics/run binding differs')
    require(run['registration_sha256']==sha(directory/'registration.json'),'Run registration differs')
    judgments=read(decisions)
    require(judgments['reviewer']=='Agent' and judgments['blinded'] is False,'Review provenance must be explicit')
    refs={r['id']:r for r in reg['expectations'] if r['kind']=='primary'}
    assigned=judgments['decisions']
    require(set(assigned)==set(refs),'Incomplete or extra review IDs')
    ledger=[]
    for item in run['results']:
        if item['id'] not in refs:
            continue
        reference=refs[item['id']]
        decision=assigned[item['id']]
        require(set(decision)=={'condition_retained','comparison_rating','implied_relation','note'},'Unexpected review fields')
        require(type(decision['condition_retained']) is bool,'Retention must be Boolean')
        require(decision['comparison_rating'] in ('correct','incorrect','insufficient'),'Invalid comparison rating')
        require(decision['implied_relation'] in ('supports','contradicts','unresolved','unclear'),'Invalid implied relation')
        require(isinstance(decision['note'],str) and decision['note'].strip(),'Review rationale required')
        require(item['analysis'] is not None,'G analysis missing')
        generation=item['analysis']['generation']
        prediction=item['prior']['0']['selection']['relation']
        ledger.append({'id':item['id'],'group':reference['group'],'expected_relation':reference['relation'],
            'critical_condition':reference['critical_condition'], 'G_prediction':prediction,
            'analysis_quote':generation['raw_response'],'analysis_consumed':item['analysis']['consumed'], **decision})
    ratings=Counter(r['comparison_rating'] for r in ledger)
    summary={'cases':len(ledger),'condition_retained':sum(r['condition_retained'] for r in ledger),
        'comparison_ratings':dict(ratings),
        'implied_relation_matches_expected':sum(r['implied_relation']==r['expected_relation'] for r in ledger),
        'unclear_analysis_relation':sum(r['implied_relation']=='unclear' for r in ledger),
        'analysis_and_G_relation_agree':sum(r['implied_relation']==r['G_prediction'] for r in ledger),
        'correct_comparison_wrong_G_verdict':[r['id'] for r in ledger if r['comparison_rating']=='correct' and r['G_prediction']!=r['expected_relation']],
        'incorrect_comparison_correct_G_verdict':[r['id'] for r in ledger if r['comparison_rating']=='incorrect' and r['G_prediction']==r['expected_relation']]}
    value={'reviewer':'Agent','blinded':False,'scope':'Diagnostic output inspection, not independent human labels or a changed acceptance gate.',
           'rubric_timing':judgments['rubric_timing'],
           'run_sha256':sha(directory/'run.json'),'judgments_sha256':sha(decisions),
           'criteria':judgments['criteria'],'summary':summary,'ledger':ledger}
    same_or_new(destination/'analysis_review.json',value)
    lines=['# 短分析的诊断性复核','',
        '由 Agent 在看到原句、证据、预期答案和模型输出后检查。未盲评，非独立人工标注。'
        '不修改原预期标签，不加入正式验收门槛，也不回传给模型。详细评分口径在阅读部分输出后形成，'
        '属于探索性检查，不能当作预注册的独立评估。', '',
        '条件保留：分析是否保留该条决定答案的实体、时间、数量/单位、否定或范围信息；'
        '即使推理错了，明确写出的条件仍可计为保留。', '',
        '比较评价：correct 表示给出的证据比较与所需逻辑成立；incorrect 包括错误换算、'
        '错置主张/证据或把缺失当反证；insufficient 表示分析未清楚给出可评价的证据比较。'
        'implied_relation 是 Agent 对分析文字含义的解释，不是新增的模型输出。', '',
        f'- 条件保留：{summary["condition_retained"]}/{len(ledger)}。',
        f'- 比较正确：{ratings["correct"]}/{len(ledger)}；错误：{ratings["incorrect"]}/{len(ledger)}；无法充分评价：{ratings["insufficient"]}/{len(ledger)}。',
        f'- 分析含义符合预期：{summary["implied_relation_matches_expected"]}/{len(ledger)}。',
        f'- 分析含义与 G 默认分类一致：{summary["analysis_and_G_relation_agree"]}/{len(ledger)}（含义不清的 {summary["unclear_analysis_relation"]} 条不计一致）。',
        f'- 比较正确但 G 判错：{len(summary["correct_comparison_wrong_G_verdict"])} 条。',
        f'- 比较错误但 G 判对：{len(summary["incorrect_comparison_correct_G_verdict"])} 条。', '',
        '以上为不同维度的计数，不合成一个通过率。不能据此读取模型内部推理过程，'
        '也不能把生成分析当作事实依据。下列引文直接来自运行日志。', '']
    for row in ledger:
        lines += [f'## {row["id"]}', '', '> '+row['analysis_quote'].replace('\n','\n> '), '',
                  f'条件保留：{row["condition_retained"]}；比较评价：{row["comparison_rating"]}；'
                  f'分析含义：{row["implied_relation"]}；G 分类：{row["G_prediction"]}；预期：{row["expected_relation"]}。', '',row['note'],'']
    path=destination/'ANALYSIS_REVIEW.md'
    text='\n'.join(lines)+'\n'
    if path.exists():
        require(path.read_text(encoding='utf-8')==text,'Existing review report differs')
    else:
        path.write_text(text,encoding='utf-8',newline='\n')
    return summary


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--directory',required=True,type=Path)
    p.add_argument('--decisions',required=True,type=Path)
    p.add_argument('--destination',required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(build(a.directory,a.decisions,a.destination),ensure_ascii=False,indent=2))
