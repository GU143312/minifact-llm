"""Render the final research note from audited numbers, not inferred successes."""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,require
from scripts.minimal_claims_report import DEST

def main():
    s=read(DEST/'summary.json');lines=['# MiniFact：最小抽取接口与3B/7B比较','',
    '日期：2026-12-03。主实验完成16次中性对照与48次双模型测试；另做8次事后原样复制诊断，共72次生成。没有微调。',
    '', '**本轮是新构造的虚构样例能力检验，不是真实新闻准确率测试。** 4条中性样例诊断模板和上下文，8条独立测试包覆盖13个参考事实和22个条件。参考与代码在推理前冻结，语义核对由同一Agent非盲完成；正式人工准确率为空。',
    '', '本轮结论：两字段接口可以稳定生成JSON，但两个模型都没有达到语义验收。保留精确引文定位器，暂不升级生产默认模型；7B当前配置的数字抄写和转述归因错误需要继续定位，不能解释成7B模型的一般能力结论。',
    '', '## 中性对照发现','', '以下16次均由3B执行，7B没有重复这组对照。发布日期/发布者/地区干扰只在这4条中性样例中检验，8条双模型样例没有这些元数据输入。', '',
    '| 输出形状描述 / 输入 | 空主张 | 非法JSON | 截断 | 元数据进入事实字段 |','|---|---:|---:|---:|---:|']
    for a,c in s['neutral_summary'].items():lines.append(f"| {a} | {c['empty']}/4 | {c['invalid_json']}/4 | {c['truncated']}/4 | {c['context_in_fields']}/4 |")
    lines+=['','empty 指旧提示词中含空数组的返回模板；description 只把这句换成文字说明。context/bare只差发布日、发布者、地区这些上下文。四组其余提示词、模型、精度、生成参数相同。',
    '', '结果显示“空数组模板＋上下文”的组合在这4例触发空输出；空数组模板单独存在时并不必然为空。文字说明消除了这组空输出，却保留了把发布者写进事实归因的错误；N4还将发布日期和地区写入事件。这是局部机制证据，不能据此断言所有空输出都来自同一原因。',
    '', '中性统计仅检查空输出、JSON和字段中的元数据，不意味着所有非空输出都通过了旧字段契约或语义验收。比如N4的description/bare仍漏掉目的地和Monday。',
    '', '## 新实现','',
    '模型只返回每条事实的 `text` 和 `quote`。text用于表达独立、完整的事实；quote必须是原文连续子串，两者不要求逐字相等。程序验证的是 `source[start_idx:end_idx] == quote`，语义忠实仍单独核对。',
    '', '原句端只看原句；证据端只看自身问题与答案。模型不再生成位置或重复序号。程序枚举全部精确匹配：唯一匹配给位置，多个匹配标歧义，没有匹配则拒绝；不做模糊匹配或擅自改正引文。重复原句中的“The gate is shut.”得到两个候选、没有默认选第一处。',
    '', '3B和7B使用同样提示词、schema、测试输入及上限（抽取384token、直接判定16token）；BF16/eager、greedy、seed42、TF32关闭。3B revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`；7B revision `a09a35458c702b33eeacc393d103063234e8bc28`。GPU预算同为5GiB，CPU预算4/8GiB，7B会卸载到E盘；因此耗时是本机运行描述，不是严格硬件等资源基准。',
    '', '## 分开的结果','',
    '| 指标 | 3B | 7B |','|---|---:|---:|']
    ts={n:s['models'][n]['totals'] for n in ('3b','7b')}
    rows=[('原句schema合格','claim_schema_valid','packets'),('找到对应事件/关系（可含错误）','identified_facts','reference_facts'),
      ('作为独立条目输出的参考事实','independently_identified_facts','reference_facts'),('限定条件保留','retained_qualifiers','reference_qualifiers'),
      ('内容完整忠实的事实（可仍未拆开）','fully_faithful_facts','reference_facts'),('原句引文唯一定位','claim_quotes_unique','generated_claims'),
      ('未拆开的生成条目','non_atomic_claims','generated_claims'),('新增错误断言','introduced_wrong_claims','generated_claims')]
    for label,key,den in rows:lines.append('| '+label+' | '+' | '.join(f"{ts[n].get(key,0)}/{ts[n][den]}" for n in ts)+' |')
    lines+=['','匹配只表示找到了同一事件或关系，不表示该断言正确；错误值另记新增错误和完整忠实。一句中提到了两个事实，内容覆盖可计两个，但没有拆开就不计作两个独立条目。完整忠实同时要求该事实的全部条件和没有新增错误；不把完整原文引文自动当作事实正确。所有样本均保留在分母。',
      '', '| 引文状态 | 3B | 7B |','|---|---:|---:|']
    for side in ('claim','evidence'):
        for status in ('unique','ambiguous','missing'):
            lines.append('| '+side+'/'+status+' | '+' | '.join(str(ts[n].get(side+'_quotes_'+status,0)) for n in ts)+' |')
    lines+=['','所有已解析出的候选位置均逐一验证切片相等。这个100%是程序的约束，不代表模型生成的每条引文都存在，更不代表其事实受到证据支持。证据端的语义问题保留在每例 evidence_review 中，本轮没有把它们混入原句事实指标。',
      '', '| 直接判定相对参考的一致性 | 3B | 7B |','|---|---:|---:|']
    for label in ('supports','contradicts','unresolved'):lines.append('| '+label+' | '+' | '.join(f"{ts[n].get('direct_agree_'+label,0)}/{ts[n]['direct_total_'+label]}" for n in ts)+' |')
    lines+=['','直接判定是独立控制，**没有使用新抽取结果**。本轮没有把最小接口转换成旧的类型引擎输入，因此不能声称新抽取管线提高了最终判定准确率。旧接口此前的新闻样例与这8条构造样例不是同一测试集，不能用跨轮分数计算新接口的提升幅度。',
      '', '## 参考答案边界与敏感性分析','',
      '以下问题在查看输出后的复核中发现，属于事后分析。冻结参考、原始输出和主表分母均未修改。T6的he在原句中并非唯一指向Oren；冻结参考选择Oren，因此该例抽取与反驳标签依赖这项假设。T7证据只说明5盏更换、门上一盏没换，没有排除其他未换的灯；支持完整原句需要额外假设总数恰为6。T7原句本身的抽取参考没有这个问题。',
      '', '补充排除T6的原句抽取指标，以及排除T6/T7的直接判定指标。这些是敏感性检查，不是重新挑选测试集，也不能补足独立人工金标。',
      '', '| 敏感性指标 | 3B | 7B |','|---|---:|---:|']
    ss={n:s['models'][n]['reference_sensitivity'] for n in ts}
    for label,key,den in [('独立事实（排除T6）','independently_identified_facts','reference_facts'),
        ('限定条件（排除T6）','retained_qualifiers','reference_qualifiers'),('引文唯一定位（排除T6）','claim_quotes_unique','generated_claims')]:
        lines.append('| '+label+' | '+' | '.join(f"{ss[n]['claim_totals'][key]}/{ss[n]['claim_totals'][den]}" for n in ts)+' |')
    for label in ('supports','contradicts','unresolved'):
        lines.append('| 直接判定/'+label+'（排除T6/T7） | '+' | '.join(f"{ss[n]['direct_totals'].get('direct_agree_'+label,0)}/{ss[n]['direct_totals']['direct_total_'+label]}" for n in ts)+' |')
    lines+=['', '## 逐例核对','',
      '事实识别与条件按冻结参考计算，T6的解释限制如上；各行的引文位置分母为该模型实际输出的条数。缺失和多义引文不进入唯一定位分子。',
      '', '| 样例/模型 | 独立事实 | 条件 | 引文唯一定位 | 新增错误断言 | 直接标签 | 原句平均原始log-probability |',
      '|---|---:|---:|---:|---:|---|---:|']
    for n in ts:
        for c in s['models'][n]['cases']:
            t=c['metrics'];o=c['outputs']
            lines.append(f"| {c['id']}/{n} | {t.get('independently_identified_facts',0)}/{t['reference_facts']} | {t.get('retained_qualifiers',0)}/{t['reference_qualifiers']} | {t.get('claim_quotes_unique',0)}/{t['generated_claims']} | {t.get('introduced_wrong_claims',0)} | {o['direct']['output']['label']} | {o['claim']['mean_raw_logprob']:.4f} |")
    lines+=['', '## 7B数字异常的补充诊断','',
      '查看T1/T2后发现7B把2020改成2021、把2024抄成2244，新增两条中性复制任务，各模型各跑有/无JSON约束。补充协议和代码在这8次生成前单独冻结，但这是事后排查，不是预注册的能力胜负测试；原64次结果没有替换或选择性重试。',
      '', '| 原样复制（两例：数字句、纯文字句） | 完整输出 | JSON合格 | 逐字相同 |','|---|---:|---:|---:|']
    for n in ts:
        for arm in ('free','schema'):
            rr=[x for x in s['health_diagnostic']['rows'] if x['model']==n and x['arm']==arm]
            lines.append(f"| {n}/{arm} | {sum(x['complete'] for x in rr)}/2 | {sum(x['schema_valid'] for x in rr)}/2 | {sum(x['exact_copy'] for x in rr)}/2 |")
    lines+=['', '3B四次均逐字正确。7B纯文字句在两种模式均正确，数字句在两种模式都将2025写成2225。因此，JSON约束不是这条数字错误发生的必要条件；当前7B配置未通过这一基本复制检查，不能用主表直接推断模型规模的能力收益。',
      '', '随后仅重新加载模型检查位置编码频率缓冲，没有新增生成或改动权重。两者的inv_freq与original_inv_freq均为FP32、有限值，且与本地配置推导值逐项相同（最大绝对差0）；没有发现这两个缓冲被错误降精度或加载错误的证据。这个有限检查没有覆盖全部权重或全部运行逻辑。',
      '', '官方文件校验未完成：Hugging Face revision元数据请求连接超时，网页读取备用渠道也不可用。只能确认本轮本地文件始终与冻结哈希一致，不能声称已经与官方校验和比对通过。失败日志和未核实状态都保留。']
    numeric=s['models']['7b']['token_diagnostics']['T1_claim_numeric_tokens']
    lines+=['',f"T1的7B原句抽取中，{sum(x['raw_argmax_allowed'] for x in numeric)}/{len(numeric)}个数字token的原始最高分候选未被语法掩码排除。这说明记录中的年份错误不是在这些位置由掩码直接强制替换数字；不等于排除了此前格式约束对生成上下文的间接影响。",
      '', '这一小检查只能缩小故障范围。不能仅凭它判定所有模型权重、数值计算和运行位置都等价，也不能把当前配置的坏结果推广为7B模型的一般能力。',
      '', '## 验收与下一步','']
    for n,t in ts.items():
        gates={'独立事实≥90%':t['independently_identified_facts']/t['reference_facts']>=.9,
          '条件≥95%':t['retained_qualifiers']/t['reference_qualifiers']>=.95,'无新增错误断言':t['introduced_wrong_claims']==0}
        lines.append(n+'：'+'；'.join(k+('达到' if v else '未达到') for k,v in gates.items())+'。')
    lines+=['','模型返回空数组、合并多事实、丢掉条件或生成不存在的引文，都各自留痕。不能只看格式或内容提及数就宣布通过。只有达到既定条件后，才适合进入新的真实新闻复验；更换默认模型和实际新闻准确率提升仍需独立证据。',
      '', '下一步先为7B恢复可信的运行基线：补齐官方文件校验，在新冻结的数字复制样例上对比运行后端/精度或卸载方式，每次只改一个因素，重新验证健康检查后再做模型能力比较。本轮没有证明数字异常的根因，也没有证明BF16或磁盘卸载就是原因。',
      '', '并行的研究准备是另建无指代/总数歧义的参考样例，保留本轮原件。3B的后续实现重点是例外范围、独立拆分、转述归因和缺少记录与否定的区分，每次改动再用新的样例验收。引文定位机制可以保留，但找不到引文必须明确失败，不能用修位置掩盖语义错误。后续协议还需单独约定引文覆盖率门槛；“已接受位置100%正确”不能代替引文覆盖。',
      '', '## 成本、核验与交付','', '| 模型/调用 | 输入token | 输出token | 秒 |','|---|---:|---:|---:|']
    for n,t in ts.items():
        for side in ('claim','evidence','direct'):lines.append(f"| {n}/{side} | {t[side+'_input_tokens']} | {t[side+'_output_tokens']} | {t[side+'_seconds']:.1f} |")
    rr=s['neutral_outputs']
    lines.append(f"| 3b/neutral（16次） | {sum(x['input_tokens'] for x in rr)} | {sum(x['output_tokens'] for x in rr)} | {sum(x['seconds'] for x in rr):.1f} |")
    for n in ts:
        for arm in ('free','schema'):
            rr=[x for x in s['health_diagnostic']['rows'] if x['model']==n and x['arm']==arm]
            lines.append(f"| {n}/health-{arm}（2次） | {sum(x['input_tokens'] for x in rr)} | {sum(x['output_tokens'] for x in rr)} | {sum(x['seconds'] for x in rr):.1f} |")
    lines+=['','逐次原始log-probability保存在summary.json的outputs中；它不是事实正确概率。模型输入/输出token、完整原文、逐例Agent语义核对和失败结果均保留。',
      '', '- 核心接口加入后460项工程测试通过，无跳过。之后新增的报告/补充诊断脚本做语法检查和实际产物核验；72次生成的提示token、输出token和约束掩码逐步复核；主实验24对、补充诊断4对双模型输入一致。复核没有重新运行模型前向计算logits，原始log-probability来自实际生成时保存的记录。',
      '- 原有冻结交付已核验；README既有修改未动。本轮没有提交、推送或改生产默认。',
      '- `minimal_claims.py`：最小接口和定位器；`data/minimal_claims_20261203.json`：8条标准化合成测试包。',
      '- 本目录summary.json含逐例输出、分母和核对；registration.json含冻结来源和配置；manifest.json验证交付。',
      '- 模型、运行轨迹、卸载文件、日志均在 `E:/MiniFact-LLM-runtime/`。',
      '', '复核命令：`python scripts/minimal_claims_run.py audit --model 3b`、`python scripts/minimal_claims_run.py audit --model 7b`、`python scripts/verify_minimal_claims.py`。','']
    p=DEST/'REPORT.md';require(not p.exists(),'Report already exists');p.write_text('\n'.join(lines),encoding='utf-8')

if __name__=='__main__':main()
