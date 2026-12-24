"""Cross-reference all 62 score-changing articles without inventing a single cause."""
from collections import Counter

from mechanism_study.cohort import REPORT
from mechanism_study.explorer import csv_rows
from mechanism_study.history import immutable, table
from next_eval.common import read, require

ZH={'SUPPORTED':'真','REFUTED':'假','NOT_ENOUGH_INFO':'不确定','AMBIGUOUS':'待复核','FAIL':'未执行'}
QUALITY={'empty':'无接受项','material':'有实质改变','fragmented':'上下文片段','preserved':'未见实质损失'}
CHECKS={'TRUE':'全真','FALSE':'全假','UNKNOWN':'全部不确定','mixed':'有分歧','absent':'无初判'}


def describe(r):
    d=r['direct']
    require(d!=r['full'],'No change to describe')
    empty=r['shell']==d
    no_checks=r['extract']==d
    no_text=r['checks']==d
    if r['check_group']=='absent':
        return '无初判，移除错误或拒绝记录后回到直判' if empty else '无初判，空分析结构也改变了直判'
    if no_text and no_checks:return '单独移除任一部分都回到直判'
    if no_text:return '仅移除抽取包能回到直判'
    if no_checks:return '仅移除初判能回到直判'
    return '单独移除均未回到直判，清空两者后回到直判' if empty else '单独移除均未回到直判，空结构也改变了直判'


def collapse():
    rows=csv_rows('interventions_200.csv')
    bf={r['key']:r for r in csv_rows('four_way_102.csv')}
    extra={r['id']:r for r in csv_rows('status_156.csv')}
    quality={r['key']:r for r in csv_rows('extraction_302.csv')}
    qa=read(REPORT/'qa_review.json')['cases']
    selected=[]
    for r in rows:
        if r['outcome'] not in ('regression','repair'):continue
        k=r['key']
        x=extra.get(r['id'])
        a=bf[k]
        require(a['id']==r['id'] and a['gold']==r['gold'],'Invalid crosswalk')
        result='改错' if r['outcome']=='regression' else '改对'
        state='无状态字段' if not x else ('变化' if x['both']!=r['full'] else '不变')
        selected.append({'变化':result,'诊断编号':k,'新闻编号':r['id'],'基准':ZH[r['gold']],
            '直判':ZH[r['direct']],'双角色':ZH[r['full']],'初判':CHECKS[r['check_group']],
            '原抽取':QUALITY[r['quality']],'原抽取复核':quality[r['quality_ref']]['reason'],
            '仅空结构':ZH[r['shell']],'移除初判':ZH[r['extract']],'移除抽取包':ZH[r['checks']],
            '干预记录（是否与直判同一标签）':describe(r),'仅改两处状态值后终判':state,
            '证据初审（Agent）':{'SUPPORTED':'支持','REFUTED':'反驳','NOT_ENOUGH_INFO':'证据不足',
                           'AMBIGUOUS':'待复核'}[r['qa']],
            '初审依据':qa[k]['reason'],'新精度直判':ZH[a['direct']],'自动替换':ZH[a['auto']],
            '核对后分解':ZH[a['checked']],'原文加主张':ZH[a['plus']],
            '原文加主张是否回退':'是' if a['plus_fallback']=='True' else '否',
            '新精度改写损失线索':'是' if a['strong_loss']=='True' else '否'})
    require(Counter(i['变化'] for i in selected)=={'改错':44,'改对':18},'Changed set differs')
    table(REPORT/'case_notes_62.csv',sorted(selected,key=lambda x:(x['变化']=='改对',x['诊断编号'])))
    same=[r for r in bf.values() if r['identical']=='True']
    out=dict(changes=len(selected),regressions_with_bf16_rewrite_loss=[r['诊断编号'] for r in selected
        if r['变化']=='改错' and r['新精度改写损失线索']=='是'],
        matched_input_count=len(same),duplicate_prompt_switches=sum(r['direct']!=r['plus'] for r in same),
        duplicate_harms=sum(r['direct']==r['gold']!=r['plus'] for r in same),
        duplicate_benefits=sum(r['direct']!=r['gold']==r['plus'] for r in same),
        diagnostic_only=True)
    immutable(REPORT/'crosswalk.json',out)
    return out


if __name__=='__main__':print(collapse())
