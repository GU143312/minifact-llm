"""Deliver separate news diagnostic metrics without claiming human accuracy."""
import json
import sys
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,now,require
from news_structure.alignment import corrected_cells,INVALID
from news_structure.semantic_units import groups
from scripts import news_structure_amended as amended,news_structure_compact as compact

RUNTIME=Path('E:/MiniFact-LLM-runtime/experiments')
DEST=ROOT/'reports/news_structure_20261202'
RUNS={'dev_verbose':'news_structure_dev_capfix_20261202','dev_compact':'news_structure_dev_compact_20261202','validation':'news_structure_validation_20261202'}


def collect():
    summaries={};cases=[]
    for name,dirname in RUNS.items():
        path=RUNTIME/dirname;reg=(amended.validate if name=='dev_verbose' else compact.validate)(path)
        m=read(path/'metrics.json');run=read(path/'run.json');semantic=read(path/'semantic_audit.json');literal=read(path/'literal_audit.json');precision=read(path/'precision_audit.json')
        corrected=corrected_cells(m);raw=read(path/'raw_semantic_review.json') if name!='dev_verbose' else None
        require(m['actual_generation_records_replayed']==2*len(reg['inputs']),'Run audit incomplete')
        stats={};byid={r['id']:r for r in run['results']};ledger={r['id']:r for r in corrected['ledger']}
        for arm in ('direct','extract'):
            calls=[r['calls'][arm] for r in run['results']];scores=[t['raw_logprob'] for c in calls for t in c['generation']['token_trace'] if not t['special']]
            stats[arm]={'calls':len(calls),'generation_seconds':sum(c['elapsed_seconds'] for c in calls),
                'generated_tokens':sum(len(c['generation']['generated_token_ids']) for c in calls),
                'mean_nonspecial_token_logprob':sum(scores)/len(scores) if scores else None,
                'max_peak_cuda_allocated_bytes':max(c['peak_cuda_allocated_bytes'] for c in calls)}
        flips=Counter()
        for r in corrected['ledger']:
            if r['reference_relation']=='needs_review':continue
            a=r['predictions']['direct']==r['reference_relation'];b=r['predictions']['hybrid']==r['reference_relation']
            flips['corrected' if b and not a else 'harmed' if a and not b else 'unchanged_correct' if a else 'unchanged_wrong']+=1
        summaries[name]={'directory':str(path),'reference_class_counts':dict(Counter(r['reference_relation'] for r in reg['references'])),
            'cells':corrected['cells'],'status_counts':m['status_counts'],'valid_structure_count':sum(v['automatic']['status'] not in INVALID for v in m['structures'].values()),
            'total':len(reg['inputs']),'failure_causes':dict(Counter(v['automatic']['error'] for v in m['structures'].values() if v['automatic']['status'] in INVALID)),
            'semantic':{k:v for k,v in semantic.items() if k not in ('reviews','ledger')},
            'literal':literal['counts'],'raw_content':{k:v for k,v in raw.items() if k!='ledger'} if raw else None,
            'precision':{k:v for k,v in precision.items() if k!='ledger'},
            'hybrid_vs_direct_adjudicable_cases':dict(flips),'cost':stats,
            'registration_sha256':sha(path/'registration.json'),'run_sha256':sha(path/'run.json'),'metrics_sha256':sha(path/'metrics.json')}
        for row,ref in zip(reg['inputs'],reg['references']):
            o=byid[row['id']];z=ledger[row['id']];raw_review=next((x['review'] for x in raw['ledger'] if x['id']==row['id']),None) if raw else None
            raw_count=next((x['raw_identifiable_fact_units'] for x in raw['ledger'] if x['id']==row['id']),None) if raw else None
            parsed=m['structures'][row['id']]['automatic'];accepted=parsed['status'] not in INVALID
            try:wire=json.loads(o['calls']['extract']['generation']['raw_response'])
            except ValueError:wire=None
            claim_entries=(wire.get('C',wire.get('claim')) if isinstance(wire,dict) else None)
            cases.append({'stage':name,'id':row['id'],'input':row,'reference':ref,'relation_comparison':z,
                'counts':{'reference_independent_facts':len(groups(ref)),'reference_constraint_rows':len(ref['structure']['claim']),
                    'raw_claim_array_entries_not_independent_facts':len(claim_entries) if isinstance(claim_entries,list) else None,
                    'raw_identifiable_fact_contents':raw_count,'accepted_claim_records':len(parsed['structure']['claim']) if accepted else 0},
                'parsed':m['structures'][row['id']],'semantic_review':semantic['reviews'][row['id']],
                'raw_citation_audit':next(x for x in literal['ledger'] if x['id']==row['id']),
                'introduced_conditions_audit':next(x for x in precision['ledger'] if x['id']==row['id']),
                'raw_semantic_review':raw_review,'raw_response':o['calls']['extract']['generation']['raw_response'],
                'extraction_mean_logprob':o['calls']['extract']['generation']['mean_nonspecial_generated_logprob'],
                'direct_mean_logprob':o['calls']['direct']['generation']['mean_nonspecial_generated_logprob']})
    result={'created_at_utc':now(),'formal_human_accuracy':None,'production_promotion':False,'runs':summaries,
        'actual_task_generation_records_replayed':sum(2*s['total'] for s in summaries.values()),
        'engine_probes':{k:v for k,v in read(DEST/'engine_probes.json').items() if k not in ('records','semantic_boundary_probes')},
        'source_sha256':sha(Path(__file__))}
    write_new(DEST/'summary.json',result);write_new(DEST/'case_ledger.json',{'scope':'Agent draft references and nonblind reviews, not human gold; exact model text preserved without repairs','cases':cases})
    bundle=read(RUNTIME/'news_structure_selection_20261202/validation_bundle.json')
    write_new(ROOT/'data/news_structure_validation_20261202.json',bundle)
    write_new(DEST/'selection_screen.json',{k:v for k,v in bundle.items() if k not in ('inputs','references')})
    return result


def report(result):
    runs=result['runs'];dev=runs['dev_compact'];test=runs['validation']
    lines=['# MiniFact：真实新闻结构抽取与复验交付','',
        '已依次完成 12 条开发样本、同一计算器的参考结构/自动结构对照、冻结后的 24 条新新闻复验。没有训练或微调，没有更改生产默认。所有新参考结构与语义核对都是 Agent 草稿，正式人工准确率为空。','',
        '本轮要回答的不是数字能不能算对，而是模型能否完整、忠实地把新闻变成可供计算的事实，以及计算器能否覆盖新闻中的关系。结果分开看如下。','',
        '## 1. 抽取能否执行','',
        '| 数据/接口 | 可执行完整结构 | 总样本 |','|---|---:|---:|']
    for key,title in [('dev_verbose','开发：原接口'),('dev_compact','开发：简化接口'),('validation','新新闻：冻结简化接口')]:
        s=runs[key];lines.append(f"| {title} | {s['valid_structure_count']} | {s['total']} |")
    lines+=['','开发阶段按预定规则选择简化接口，没有在验证结果出来后改提示词、填默认字段、改引用或放宽解析器。JSON/字段/引文失败属于执行失败，不能因为最后要人工复核就记为正确识别了歧义。','',
        '## 2. 主张、限定条件和位置分开统计','',
        '| 指标 | 开发简化接口 | 新新闻复验 |','|---|---:|---:|']
    def pair(v,a,b):return f"{v.get(a,0)}/{v.get(b,0)}" if v.get(b,0) else 'N/A（分母为 0）'
    metric_rows=[('原始输出中可辨认的事实内容',lambda s:pair(s['raw_content']['fact_content_identified'],'count','total')),
        ('原始输出保留的限定条件',lambda s:pair(s['raw_content']['qualifier_content_retained'],'count','total')),
        ('可执行结构中的核心事实内容识别',lambda s:pair(s['semantic']['claim_fact_coverage'],'identified','total')),
        ('程序可用结构中的限定条件保留',lambda s:pair(s['semantic']['claim_qualifier_retention'],'retained','total')),
        ('可执行结构新加/写错的范围条件数（事后核对）',lambda s:str(s['precision']['introduced_or_wrong_scope_conditions'])),
        ('含新增条件检查的完整事实忠实度（事后核对）',lambda s:pair(s['precision']['fully_faithful_reference_fact_units'],'count','total')),
        ('原始可解析引文逐字定位',lambda s:pair(s['literal'],'exact_raw_citations','raw_citation_records')),
        ('整包接受后的精确引文数',lambda s:str(s['semantic']['literal_citation_check']['accepted']))]
    for title,get in metric_rows:lines.append(f'| {title} | {get(dev)} | {get(test)} |')
    lines+=['','原始内容核对允许人读懂格式错误的内容，但不把它修补后交给计算器；程序可用指标只算符合冻结契约的结构。两者不能互相替代。所有遗漏事实的条件仍留在分母。','',
        '独立事实按语义分组，不按 JSON 行数计：开发 17 个事实/22 条约束，复验 44 个事实/47 条约束。日期、地点、目的不因被拆成字段就自动成为新事实。限定项分母是预定字段和单列修饰行，并非已经由人评证明穷尽了所有隐含条件；主体、对象或谓词范围被改换的错误还记入逐例问题清单。这个分组本身也待独立人评。引文可以覆盖整句；逐字定位正确不证明最小范围、独立性、主语或推理正确。','',
        '## 3. 支持、反驳、证据不足与复核','',
        '下面按参考类别分别给出一致条数/该类总数；不把四类合成一个验收通过率。这里比较的是完整原句与所给 QA 的关系，不是直接沿用原基准的真假标签。','']
    for key,title in [('dev_compact','开发集'),('validation','新新闻复验')]:
        lines += [f'### {title}','','| 方法 | 支持 | 反驳 | 证据不足 | 语义需复核 |','|---|---:|---:|---:|---:|']
        for arm,label in [('direct','直接判定'),('oracle','Agent 参考结构＋同一计算器'),('automatic','自动结构＋同一计算器'),('hybrid','失败/复核时回退直接判定')]:
            cell=runs[key]['cells'][arm]['by_reference_class'];vals=[pair(cell[c],'agree','total') for c in ('supports','contradicts','unresolved','needs_review')]
            lines.append('| '+label+' | '+' | '.join(vals)+' |')
        lines.append('')
    flips=test['hybrid_vs_direct_adjudicable_cases']
    lines += [f"新新闻可判定的三类样本中，混合流程相对直接判定修正 {flips.get('corrected',0)} 条、损害 {flips.get('harmed',0)} 条；其余 {flips.get('unchanged_correct',0)+flips.get('unchanged_wrong',0)} 条正确性不变。语义需复核样本另计。",'',
        '**验证集没有支持类参考样本。** 这是固定顺序选样后的实际分布，未在看到标签后补齐类别。因此本轮不能验收支持类性能，也不能声称代表一般新闻准确率。直接判定只允许三个标签，不能输出第四类语义复核；表中明确展示这个能力边界。','',
        '## 4. 为什么没有达到改进目标','',
        '第一层是执行接口：小模型会漏字段、把固定宽度表格拆成单词、改写引文或把证据数值写进原句事实。开发轮 MFN-2414 把原句 5.5 million 换成证据的 5.38 million，并把选举开始改成上任开始；MFN-1486 把 7 billion 写成 70000000000。重复提示并没有解决这些具体问题。','',
        '第二层是语义：开发轮唯一能执行的 EB12 仍把“重新安排座位”写成笼统的“存在座位安排”，丢了改变和目的。整体证据不足碰巧与参考一致，不代表识别了关键差异。新新闻 NSV-0364 的三条引用均精确，但抽取把原句肯定改成否定，又把“没有报道”变成事件没发生；错误的两边相同，于是计算器输出支持。两个刻意构造的探针也表明，漏掉同位语或在两边同时编造同一个主语，仍可能通过位置检查并得到支持。','',
        '第三层是关系覆盖：即使用 Agent 参考结构，新新闻也暴露了明确否定数量命题、部分/整体、全称时间范围、公司成立前的行为、跨来源冲突等未实现的桥接。NSV-0333、0393、0385、0411、0307 在当前参考编码下不能靠相同字段的数值比较解决。换成恰当的布尔命题编码可能解决其中一部分，但正确的语义转换仍需验证；不能把编码差异全归因于模型推理能力。参考结构路线不是已经证明的准确率上限。','',
        '第四层是评价依据：草稿中存在需要独立核对的范围选择，例如 clemency 的人数与行为次数、历史时点能否使用稍后公布的证据、推荐与强制条件、整句同位语、带有“False posts claim”的元陈述。不能用当前 Agent 的一致率证明这些答案客观无误。','',
        '## 5. 验收与下一步','',
        '事实覆盖 ≥90%、限定条件 ≥95%、接受引文 100%、不编造数值、在自然新闻上提供有用且正确的判定，是分开的目标。本轮没有满足整体验收条件；正式人评与支持类验证也尚缺。维持已有生产默认，不宣传准确率已经提高。','',
        '下一轮应先隔离两件事：①保持语义任务不变，比较普通生成与约束 JSON 解码，确定格式失败减少多少；②原句抽取只看原句，证据抽取另一次调用，禁止证据调用回写原句结构。多条失败已经出现把证据数值/否定写进原句的来源混淆，拆开输入可以直接检验这一机制。约束解码仍不能保证引用或事实。先验收每侧的事实与条件，再接计算器；关系层明确支持的桥接类型和拒答边界，做最小对照，不按本批验证答案临时加规则。新接口稳定后，才用相同条件再比较 3B/7B；本轮没有证明 7B 对此接口无效。当前 24 条已曝光，应转入开发；下一次验收另选事件并补支持类。','',
        '## 6. 执行证据和限制','',
        f"完成 {result['actual_task_generation_records_replayed']} 条任务生成的逐 token 审计：两轮开发各 24 条，新新闻 48 条。Qwen2.5-3B-Instruct 固定 revision、BF16/eager、greedy；抽取 2048/判定 16 token 上限。没有量化或微调。",'',
        '| 运行 | 抽取生成 token | 抽取耗时（分钟） | 平均非特殊 token log-probability |','|---|---:|---:|---:|']
    for name,s in runs.items():
        a=s['cost']['extract'];lines.append(f"| {name} | {a['generated_tokens']} | {a['generation_seconds']/60:.2f} | {a['mean_nonspecial_token_logprob']:.4f} |")
    lines+=['','这些 log-probability 来自实际生成词的原始 logits，不是事实置信度。逐句提取情况、缺项、定位错误、直接/抽取 log-probability 和原始输出见 `case_ledger.json`。',
        '', '核心实现测试 449 项通过（无跳过）；确定性顺序/重复探针 36/36 保持不变，另 3 项探针确认了两个语义盲区及无引文数字拒绝边界。它们是工程和边界检查，不是 39 条新闻准确率。',
        '', '最初抽取上限被错误设成 16 tokens 的配置失败保留在独立目录，之后通过显式 2048 ceiling 修正。该失败抽取未保存完整原始输出，不计入以上可重放任务记录。六条中性参数检查，以及旧失败运行的 warmup 和一条已保存直接判定另留档。',
        '', '新样本来自 AVeriTeC dev500 的固定快照，CC BY-NC 4.0；先筛得 87 条，再检查前 37 条取 24 条。数字初筛误收 COVID-19、5G、机型、地址编号的情况，在推理前通过有记录的语义筛查排除；保留排除清单。历史重叠按文本、核查文章和 Agent 事件审查处理，不能声称排除了预训练数据重叠。保留的 QA 不截字，但仍是筛选后的证据包，不是完整网页检索。',
        '', '完整 token、日志和模型仍在 E 盘；仓库只含小型报告、标准 JSON 数据、精简逐例账本及哈希清单，没有共享文档内容。未在本轮提交、推送或合并。',
        '', '入口：`docs/NEWS_STRUCTURE_USAGE.md`；数据：`data/news_structure_validation_20261202.json`；指标：`summary.json`；逐例：`case_ledger.json`；溯源：`artifact_manifest.json`。','']
    (DEST/'REPORT.md').write_text('\n'.join(lines),encoding='utf-8')


if __name__=='__main__':report(collect())
