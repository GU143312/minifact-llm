"""Build a local cross-study view. Only compare methods that actually ran together."""
import csv
from direct_study.common import F,T,REPORT as PRIOR,ROOT,read,require,sha
from direct_study.dashboard import encode
from qa_study.base import REPORT
from transfer_study.base import REPORT as SECOND
from transfer_study.release import write_once

GROUPS = {
    'qa':('问答 · 二轮质检','AVeriTeC 的二轮质检样本。与旧题同源，纳入条件不同。'),
    'liar':('较早新闻','LIAR-PLUS 的记者核查片段。配平两类新闻。'),
    'time':('较晚新闻','LIAR2 的 2017 至 2023 年核查片段。按年份和媒体线索配平。'),
    'quantemp':('数字与时间','QuanTemp 的检索片段，未必足以核实整句。'),
    'av':('历史问答回归','曾用于项目迭代的 200 条历史题。这里的 D 是本次重跑。'),
    'av_risk':('问答反例','沿用原问答条件的新增反例。'),
    'risk':('较晚新闻反例','LIAR2 额外抽取的 400 条反例。'),
    'extra':('二轮质检额外反例','未进入平衡主组的另外 145 条反例。'),
    'all_negative':('二轮质检全部反例','包含二轮质检主组 67 条反例及额外 145 条。不要重复相加。')
}
CODES = {T:'T',F:'F','NOT_ENOUGH_INFO':'U',None:'I','INVALID':'I'}


def entry(result):
    pair = result['pair']
    risk = {k:dict(new=v['new'],removed=v['removed'],upper=v['net_upper95_iid'])
            for k,v in pair['risk_changes'].items()}
    return dict(old=result['before'],new=result['after'],intervals=pair['delta_ci95'],
                risk=risk,robust=result.get('robust_nonincrease') or
                {k:pair['risk_changes'][k]['nonincrease_supported'] for k in ['strict','missed']},
                wins=pair.get('wins'),losses=pair.get('losses'))


def pack(name,records,by_method):
    title,meaning = GROUPS[name]
    labels = ['D','C']+(['H'] if 'H_vs_D' in by_method else ['S'] if 'S_vs_D' in by_method else [])
    rows = [[r['case'],CODES[r['truth']],*[CODES[r[s]] for s in labels]] for r in records]
    require(len(rows)==len({r[0] for r in rows}) and all(r[1] in ('T','F') for r in rows),
            'Unknown or duplicate news row')
    comparisons = {k:entry(v) for k,v in by_method.items()}
    for key,summary in comparisons.items():
        b,a = [2+labels.index(m) for m in key.split('_vs_')]
        for i,label in [(a,'old'),(b,'new')]:
            res = summary[label]
            require(res['n']==len(rows) and
                    res['strict']==sum(r[1]=='F' and r[i]=='T' for r in rows) and
                    res['missed']==sum(r[1]=='F' and r[i]!='F' for r in rows) and
                    res['abstain']==sum(r[i]=='U' for r in rows),'Dashboard risk does not agree')
            if 'correct' in res:
                require(res['correct']==sum(r[i]==r[1] for r in rows) and
                        res['fp']==sum(r[1]=='T' and r[i]=='F' for r in rows),'Accuracy mismatch')
    return dict(title=title,note=meaning,labels=labels,cases=rows,comparisons=comparisons)


def payload():
    earlier = read(PRIOR/'results.json')['panels']
    current = read(SECOND/'results.json')['scores']
    qa = read(REPORT/'results.json')
    with (PRIOR/'pairs.csv').open(encoding='utf-8-sig',newline='') as stream:
        original = [dict(r,C=r['candidate']) for r in csv.DictReader(stream)]
    second = [r for r in read(SECOND/'decisions.json') if r['panel'] in ('time','risk')]
    third = read(REPORT/'decisions.json')
    out = {}
    for key in GROUPS:
        if key in earlier:
            v = earlier[key]
            comp = dict(C_vs_D=dict(before=v['D'],after=v['candidate'],pair=v['pair']))
            rows = [r for r in original if r['panel']==key]
        elif key in ('time','risk'):
            comp = current[key]
            rows = [r for r in second if r['panel']==key]
        else:
            group = 'main' if key=='qa' else key
            comp = qa['scores'][group]
            rows = [r for r in third if r['truth']==F] if key=='all_negative' else [
                r for r in third if r['panel']==group]
        out[key] = pack(key,rows,comp)
    require(len(original)==960 and len(second)==780 and len(third)==279 and
            sum(len(v['cases']) for k,v in out.items() if k not in ('all_negative','av'))==1819,
            'News census mismatch')
    return dict(groups=out,winner=qa['method'])


def render(data):
    text = (ROOT/'qa_study/dashboard.html').read_text(encoding='utf8')
    require(text.count('__SCORES__')==1,'HTML placeholder changed')
    return text.replace('__SCORES__',encode(data)).encode('utf8')


if __name__=='__main__':
    output = REPORT/'review.html'
    write_once(output,render(payload()))
    print('Verified',sha(output))
