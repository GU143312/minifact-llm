"""Describe the locked risk bounds, without selecting a prediction or threshold."""
from functools import lru_cache
import argparse
from .core import OUT,require
from .crosscheck import above,fetch,risk_sets,vote
from .export import write_blob


@lru_cache(maxsize=1024)
def quantile(k,n):
    return above(k,n)


def upper(add,remove,n):
    require(add>=0 and remove>=0 and add+remove<=n,'Invalid paired changes')
    return quantile(add,n)+quantile(n-remove,n)-1.


def minimum(n,old,now):
    """Smallest number of existing risk events to fix for a *single* fixed comparator."""
    new=len(now-old)
    removed=len(old-now)
    shared=len(now & old)
    require(len(old | now)<=n,'More events than cases')
    if upper(0,len(old),n)>0:
        return None
    # Correcting a new harm reduces added. Correcting a shared harm raises removed.
    for cost in range(len(now)+1):
        for x in range(max(0,cost-shared),min(cost,new)+1):
            if upper(new-x,removed+cost-x,n)<=0:
                return cost
    raise ValueError('A perfect fix would pass')


def rows(name):
    docs=fetch(name)['rows']
    out=[]
    for group,title in [('balanced','主组'),('risk','额外')]:
        group_r=[v for v in docs if v['panel']==group and v['truth']=='R']
        n=len(group_r)
        require(n==200,'Incorrect denominator')
        truth=['R']*n
        now=risk_sets(truth,vote(group_r,'focus','X'))
        for mode,label in [('lex','关键词'),('focus','综合')]:
            old=risk_sets(truth,vote(group_r,mode,'D'))
            for code,m in [('strict','假判真'),('missed','未检出')]:
                a,b=old[code],now[code]
                diff=len(b-a),len(a-b)
                high=upper(*diff,n)
                needed=minimum(n,a,b)
                require((high<=0)==(needed==0),'Cost and upper bound disagree')
                out.append((title,label,m,len(a),len(b),*diff,f'{100*high:+.2f}',
                            '无解' if needed is None else needed))
    return out


def make():
    require(upper(0,8,200)>0 and upper(0,9,200)<0,'Incorrect limit example')
    body="""# 观察到的漏检减少，足以排除风险上升吗

[主报告](REPORT.md) · [准确率与风险](NEWS.md) · [门槛](EXPERIMENT.md) · [计算](../../grounding_study/risk_profile.py)

每行比较同一组 200 条反例。前两列说明样本和 D 如何选段。X 始终用综合两段。“新增”只计原先没有、这次才发生的事件，“消除”只计原来有、这次不再发生的事件。X 与 D 总数之差等于新增减消除。假判真是未检出的一部分，不能相加。

“上界”单位是百分点，计算的是 X 减 D。非正才通过该项。正数只说明还无法排除上升，不等于实际增加了这么多。末列是附加解释，**只问本行的上界**。如果能事后把 X 的部分错误直接改为正确，至少要改几条才有可能使上界不再为正？不同时检查其他行、绝对门槛或准确率。各行可能是相同的题，不能相加，也不能把最小数当成模型能做到的承诺。
"""
    for name,title in [('article','配套核查稿'),('search','短搜索材料')]:
        measurements=rows(name)
        body+=f"""
## [{title}]({name}.json)

| 反例 | D 选段 | 事件 | D | X | 新增 | 消除 | 上界 | 至少改几条 |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
"""
        for row in measurements:
            body+='| '+' | '.join(map(str,row))+' |\n'
        ok=sum(row[-1]==0 for row in measurements)
        fail=sum(row[-1]=='无解' for row in measurements)
        body+=f'\n八项中有 {ok} 项上界达到要求。'
        if fail:
            body+=f'另有 {fail} 项在当前分母和对照下，即使候选完全消除该事件，也无法通过这套保守上界。'
        body+='\n'
    body+=f"""
## 为什么会有这样的限制

按登记的规则，分别计算新增事件比例的单侧 97.5% 二项上界、消除比例的单侧 97.5% 二项下界，两者相减。每次比较都用 200 作分母。把一条新增事件改对，新增数减一。把双方都有的一条事件改对，消除数加一。程序按改动条数从小到大枚举这两种可能，首次达到要求就停。

例如零新增、消除 8 条的上界为 {100*upper(0,8,200):+.2f} 个百分点，消除 9 条时为 {100*upper(0,9,200):+.2f} 个百分点。因此若 D 在某项上原本只有 8 条或更少，这一项即使 X 完全正确也无法满足。这个现象来自已选的保守计算方法。它不意味着业务上必须比 D 少漏 9 条，也不意味着其他样本量下结论相同。

表中是逐个比较的上界，没有承诺同时覆盖全部比较。来自同一作者或网站的题目也可能有相关性。不能在看到这批结果后改动本轮规则。下一次可以先用开发数据估计可观察的事件数量，再确定需要收集多少不重复的事件。
"""
    return body.encode('utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('verb',choices=('save','verify'))
    write_blob(OUT/'GUARD.md',make(),parser.parse_args().verb=='save')
