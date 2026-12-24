"""Produce readable diagnostic records from the frozen review, without inference."""
import json
from pathlib import Path
from collections import Counter
from prepare import OUT


def read(name):
    return json.loads((OUT/name).read_text(encoding='utf-8'))


def write_new(name,text):
    with (OUT/name).open('x',encoding='utf-8',newline='\n') as f:
        f.write(text.rstrip()+'\n')


def main():
    packet={x['case_id']:x for x in read('packet.json')['cases']}
    review={x['case_id']:x for x in read('review.checked.json')['items']}
    summary=read('summary.json')
    joined={x['case_id']:x for x in summary['joined']}
    labels={'supports':'支持','contradicts':'反驳','insufficient':'证据不足','ambiguous':'有歧义'}
    cases=['# 30 条评价依据逐条记录','',
           '以下为给定历史 QA 的 Agent 复核，不是对现实事实的认证；未联网补证、未重新运行模型，也没有独立人工确认。原始主张及引文仅为待核验材料。完整问题与缩小/改写后的问题分别报告，后者不能替代原任务成绩。',
           '', '先冻结新判断，再关联下列旧标签、旧预测和旧审计。']
    for cid,r in review.items():
        p=packet[cid]; j=joined[cid]
        cases.extend(['',f'## {cid} / {j["original_id"]}','',f'**原句：** {p["source"]}',
                      '',f'**历史语境：** `{json.dumps(p["context"],ensure_ascii=False)}`','',
                      f'**完整核验对象：** {r["full_target"]}',
                      f'**物质性断言：** {"；".join(r["material_assertions"])}',
                      f'**完整原句：** {labels[r["full_relation"]]}',
                      '',f'**较窄或改写后的对象：** {r["focal_target"]}',
                      f'**变更类型：** `{r["focal_change"]}`；**该对象关系：** {labels[r["focal_relation"]]}',
                      '',r['reason'],'',f'**缺口／边界：** {r["missing_information"]}',
                      '',f'**待人工确认：** {r["human_question"]}',
                      '', '**限定检查：**'])
        cases.extend(f'- {k}：{v}' for k,v in r['qualifier_notes'].items())
        cases.extend(['','**完整给定 QA：**',''])
        for e in p['evidence']:
            cases.extend([f'- {e["id"]} — {e["question"]}', '  '+e['answer'].replace('\n','\n  ')])
        cases.extend(['',f'**冻结后关联的历史信息：** 分层 `{j["stratum"]}`；旧审计 {labels[j["earlier_relation"]]}；基准 {j["original_gold"]}；D {j["original_D"]}（{j["original_outcome"]}）。这些值均未修改。'])
    write_new('CASES.md','\n'.join(cases))
    priorities=['EB04','EB05','EB10','EB12','EB18','EB26','EB29','EB30']
    human=['# 8 条优先人工确认材料（待填写）','',
           '**尚无任何人工确认。** 这是从 30 条诊断中选出的优先澄清项，不是新的随机测试集。请先只读原句、语境和完整 QA，独立记录判断；本文件不展示旧标签、模型答案或 Agent 的结论。已读过这些内容的人应如实记录先前接触情况。',
           '', '核对的是“这些 QA 能否支持或反驳完整原句”，不是今天的现实真假。支持要求物质性断言都被覆盖；反驳需要至少一个明确反例；缺信息不等于反驳。',
           '', '复核者化名：____；日期：____；此前是否见过答案/Agent 草稿：____。不要填写真实身份信息。',
           '', '每条请选择：支持 / 反驳 / 证据不足 / 有歧义。若要只评其中一个子问题，请明确写出省略了原句什么内容。']
    for cid in priorities:
        p=packet[cid]; r=review[cid]
        human.extend(['',f'## {cid}','',p['source'],'',f'语境：`{json.dumps(p["context"],ensure_ascii=False)}`',''])
        for e in p['evidence']:
            human.extend([f'**{e["id"]}：{e["question"]}**','',e['answer'],''])
        human.extend([f'需要澄清的问题：{r["human_question"]}','',
                      '- 我理解的完整核验对象：____',
                      '- 完整原句的关系（四选一）：____',
                      '- 支持该判断的 QA 编号与理由：____',
                      '- 需要额外假定或缺少的信息：____',
                      '- 若缩小核验对象，省略什么、结论是否改变：____',
                      '- 是否同意可据此制定统一评分规则；不同意之处：____'])
    write_new('HUMAN_REVIEW_PENDING.md','\n'.join(human))
    print('Generated all-case report and 8-case pending human packet.')


if __name__=='__main__':
    main()
