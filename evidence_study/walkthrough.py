"""Small annotated comparisons for the offline report. All statements are invented examples."""
from direct_study.common import F,T,U,require
from evidence_study.reference_examples import A,B,review

UNIT = {'persons':'人','million persons':'百万人','million doses':'百万剂','pp':'个百分点','basis_points':'个基点',
        'factor':'倍','%':'%','km':'千米','m':'米','km2':'平方千米'}
LABEL = {T:'T',F:'F',U:'U'}
BLURBS = [
    ('2020 年甲地到场率是乙地的一半。','需要乙地同年的比率作分母。即使比较的对象是百分数，原句也没有说甲地到场率为 50%。'),
    ('2020 年甲地到场率是乙地的 50%。','乙地是基准。分母为零时，比值没有定义。'),
    ('2020 年甲地到场率比乙地低 20%。','差值要除以乙地到场率。50% 降到 40%，相对降低 20%。'),
    ('2020 年甲地到场率比乙地低 20 个百分点。','直接相减。50% 减 40% 只有 10 个百分点，同年同项有冲突不能任选一个。'),
    ('2020 年甲地参与率比乙地高 50 个基点。','1 个百分点等于 100 个基点。相差 0.5 个百分点就是 50 个基点。'),
    ('2020 年甲地自行车道总长是乙地的两倍。','1 千米等于 1,000 米。面积不能当作长度。'),
    ('2020 年甲地覆盖了 1,500 万人。','人数和剂数对应不同的计量对象。没有换算依据时，即使数字相同也只能报缺项。'),
    ('2020 年甲地参与率至少有 6%。','“至少”包含等号。两条相互冲突的记录需要先核查来源。'),
    ('2020 年甲地参与率低于 6%。','“低于”不含等号。2019 年和 2021 年的值不能填补 2020 年。'),
    ('去年甲地参与率为 6%。','发言日期是 2022 年 4 月 5 日。“去年”只对应 2021 年。'),
    ('从 2018 年到 2020 年，甲地到场率增长了 25%。','用 2020 年相对 2018 年的变化除以 2018 年的值。缺少基年就算不出相对变化。'),
    ('从 2018 年到 2020 年，甲地到场率增长到 5%。','终点要等于 5%，变化也要向上。仅靠终点不能确认涨跌。'),
    ('甲地到场率从 2018 年的 4% 上升到 2020 年的 5%。','两个读数及变化方向都应匹配。只要有一个明确不符就能反驳。'),
    ('2018 至 2020 年，甲地到场率每年都低于 6%。','一条同口径的反例就能反驳。要支持整句，三个年份必须齐全而且都符合。'),
    ('2019 至 2020 年，甲地到场率每年都高于乙地。','分别做 2019 年和 2020 年的两地对比。跨年拼凑不能证明“每年”。')]
REASONS = dict(missing_reference_year='乙地缺少同年读数',nonpositive_base='分母不为正，无法算出比值',
    different_dimensions='两个量的单位不可比',conflicting_observations='同年同项有相互冲突的读数',
    dimension_mismatch='记录的单位与主张不同，不能换算',missing_target='缺少目标年的读数',
    missing_reference='缺少起点年的读数')


def explain(out):
    t = out['trace']
    y = LABEL[out['verdict']]
    if 'annual' in t:
        return [f"{r['year']} 年　"+explain(r)[0] for r in t['annual']]
    if 'parts' in t:
        names = ['起点','终点','方向'] if len(t['parts'])==3 else ['终点','方向']
        return [label+'　'+explain(r)[0] for label,r in zip(names,t['parts'],strict=True)]
    if y=='U':
        return ['不足　'+REASONS[out['reason']]]
    from evidence_study.annual import readable
    unit = UNIT[t['unit']]
    op = dict(eq='等于',gt='大于',lt='小于',ge='不低于',le='不高于')[t['operator']]
    return [('满足' if y=='T' else '不满足')+'　实测 '+readable(t['computed'])+unit+
            '，要求'+op+' '+readable(t['expected'])+unit]


def walkthroughs():
    panels = []
    for entry,(text,note) in zip(review(),BLURBS,strict=True):
        by = {}
        for obj,result in zip(entry['examples'],entry['outcomes'],strict=True):
            lines = [['甲地' if r['entity']==A else '乙地',r['year'],r['value'],UNIT[r['unit']]]
                     for r in obj['observations']]
            by[LABEL[result['verdict']]] = dict(records=lines,checks=explain(result))
        require(set(by)==set('TFU'),'Missing explanation')
        panels.append(dict(title=entry['heading'],date=obj['date'],statement=obj['text'],
                           translation=text,principle=note,options=by))
    return panels
