"""Build and seal evidence for the numerical-runtime diagnostic and repair."""
import argparse
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,write_new,sha,require,now
from scripts.runtime_integrity import D,PARENT,validate,study
from scripts import runtime_integrity_confirm as confirm
from scripts import runtime_precision_probe as precision
from scripts import runtime_math_smoke as smoke
DEST=ROOT/'reports/runtime_integrity_20261203'

def group(rows):
    groups={}
    for x in rows:
        key=x['model']+'/'+x['arm'];t=groups.setdefault(key,{'n':0,'complete':0,'schema_valid':0,'exact_copy':0,'seconds':0})
        t['n']+=1
        for k in ('complete','schema_valid','exact_copy'):t[k]+=bool(x[k])
        t['seconds']+=x['seconds']
    return groups

def verify_rows(a,calls):
    for x,call in zip(a,calls):
        g=call['generation'];v=study.evaluate(g['raw_response'],g['ended_with_eos'],x['source'])
        require(x['raw_response']==g['raw_response'] and all(x[k]==v[k] for k in v),'Scores differ from raw generation')

def collect():
    r=validate();main=read(D/'audit.json');ca=read(confirm.H/'audit.json');pa=read(precision.H/'audit.json');sa=read(smoke.H/'audit.json')
    require(len(main['outputs'])==32 and len(ca['outputs'])==24 and len(pa['outputs'])==2 and len(sa['outputs'])==2,'Audit census')
    _,cp,decision=confirm.binding();_,pp=precision.binding();_,sp=smoke.binding();same_inputs=0;maps={}
    qualified=[arm for arm in cp['priority'] if all(x['exact_copy'] for x in main['outputs'] if x['arm']==arm)]
    require(decision['qualified']==qualified and decision['selected']==qualified[0],'Selection differs from frozen priority/gates')
    for directory,a,kind in [(D,main,'diagnostic'),(confirm.H,ca,'confirmation')]:
        index={}
        for n in ('3b','7b'):
            run=read(directory/n/'run.json');session=read(directory/n/'session.json');execution=session['execution']
            require(a['runs'][n]==sha(directory/n/'run.json') and run['session_sha256']==sha(directory/n/'session.json'),'Audit/run binding')
            require(execution['actual_dtype']=='torch.bfloat16' and execution['actual_revision']==r['models'][n]['model_revision'],'Runtime identity')
            if n in maps:require(maps[n]==execution['device_map'],'Placement changed within model')
            maps[n]=execution['device_map']
            specs=study.schedule() if kind=='diagnostic' else confirm.specifications(n,cp,decision)
            require(len(specs)==len(run['calls']),'Spec census')
            rows=[x for x in a['outputs'] if x['model']==n];require(len(rows)==len(specs),'Scored census')
            verify_rows(rows,run['calls'])
            for s,c,x in zip(specs,run['calls'],rows):
                require(c['spec']==s and x['id']==s['case']['id'] and x['arm']==s['arm'] and x['source']==s['case']['source'],'Output identity')
                require(c==read(directory/n/'journal'/(s['case']['id']+'_'+s['arm']+'.json')),'Journal differs')
                require(c['actual_attention']==s['settings']['attention'] and c['actual_bf16_reduction']==s['settings']['bf16_reduction'] and
                    c['sdpa_kernel']==('MATH' if s['arm']=='sdpa_math' else None),'Intervention binding')
                g=c['generation'];key=s['case']['id'];p=(g['messages'],g['prompt_input_ids'])
                if key in index:require(p==index[key],'Controlled inputs differ');same_inputs+=1
                else:index[key]=p
    old=read(D.parent/'minimal_claims_20261203/health/7b/journal/H1_free.json')['generation']
    baseline=read(D/'7b/journal/C0_baseline.json')['generation']
    require(baseline['prompt_input_ids']==old['prompt_input_ids'] and baseline['generated_token_ids']==old['generated_token_ids'],'Known failure did not reproduce token-exactly')
    pr=read(precision.H/'run.json');require(pa['run_sha256']==sha(precision.H/'run.json'),'Precision audit binding')
    verify_rows(pa['outputs'],pr['calls'])
    ps=read(precision.H/'session.json')
    require(pr['session_sha256']==sha(precision.H/'session.json') and ps['execution']['device_map']==maps['7b'] and
        ps['execution']['actual_dtype']=='torch.bfloat16','Precision probe placement/dtype')
    for c,call in zip(pp['cases'],pr['calls']):
        require(call['case']==c and call==read(precision.H/'journal'/(c['id']+'.json')) and
            call['observed_attention']=={'original_query_dtype':'torch.bfloat16','internal_dtype':'torch.float32','returned_output_dtype':'torch.bfloat16'},'Precision intervention differs')
    for n in ('3b','7b'):
        require(sa['runs'][n]==sha(smoke.H/(n+'.json')),'Adapter audit binding')
        s=read(smoke.H/(n+'.json'));ref=smoke.reference(n)['generation'];g=s['generation']
        require(g['prompt_input_ids']==ref['prompt_input_ids'] and g['generated_token_ids']==ref['generated_token_ids'],'Adapter output differs')
        require(s['execution']['device_map']==maps[n] and s['execution']['math_reduced_precision'] is False,'Adapter placement/precision')
        row=next(x for x in sa['outputs'] if x['model']==n);value=study.evaluate(g['raw_response'],g['ended_with_eos'],sp['sources'][n])
        require(row['raw_response']==g['raw_response'] and all(row[k]==v for k,v in value.items()),'Adapter score differs')
    logs={k:(D.parent/f'runtime_integrity_20261203_{k}.log').read_text(encoding='utf-8',errors='replace') for k in
        ('tests','full_tests','tokenizer_tests','adapter_state_tests')}
    require('Ran 4 tests' in logs['tests'] and '\nOK' in logs['tests'],'New diagnostic tests')
    require('Ran 467 tests' in logs['full_tests'] and 'OK (skipped=1)' in logs['full_tests'],'Full-suite evidence')
    require('test_real_qwen_fast_chat_template' in logs['tokenizer_tests'] and 'Ran 7 tests' in logs['tokenizer_tests'] and '\nOK' in logs['tokenizer_tests'] and 'skipped=' not in logs['tokenizer_tests'],'Tokenizer skip unresolved')
    require('Ran 3 tests' in logs['adapter_state_tests'] and '\nOK' in logs['adapter_state_tests'],'Runtime state tests')
    return {'registration_sha256':sha(D/'registration.json'),'diagnostic':main,'confirmation':ca,'precision_probe':pa,'adapter':sa,
        'diagnostic_totals':group(main['outputs']),'confirmation_totals':group(ca['outputs']),'decision':decision,
        'official_weights':r['official_weights'],'tokenizer_local_equality':{f:r['snapshot_hashes']['3b'][f]==r['snapshot_hashes']['7b'][f] for f in ('tokenizer.json','tokenizer_config.json','merges.txt','vocab.json')},
        'checked_input_equalities':same_inputs,'task_generations':60,
        'known_failure_reproduced_token_exactly':True,'news_accuracy':None,'production_promotion':False,
        'tests':{'full_discovered':467,'initial_passed':466,'initial_skipped':1,'tokenizer_module_rerun_passed':7,'new_diagnostic_tests_passed':4,'adapter_state_tests_passed':3}}

def render(s):
    t=s['confirmation_totals']
    lines=['# 7B 数字复制异常：运行配置诊断与修复复验','','日期：2026-12-03。',
      '', '本轮没有改模型权重、微调或重新挑选新闻答案。完成32次配置对照、24次新样例确认、2次机制探针和2次可复用入口测试，共60次生成。旧交付与失败结果全部保留。',
      '', f"**新样例确认：7B原配置 {t['7b/baseline']['exact_copy']}/8，7B MATH配置 {t['7b/sdpa_math']['exact_copy']}/8；3B原配置对照 {t['3b/baseline']['exact_copy']}/8。** 已实现并实际加载验证可复用的修复入口。这里的分数是逐字复制正确数，不是真实新闻准确率。",
      '', '## 已经确认的事实','',
      '前轮7B将2025抄成2225，本轮原配置逐token复现了这次失败。同一模型、输入、权重精度与设备分配下，只改变注意力实现即可改变复制结果。关闭缓存、关闭BF16矩阵累加的低精度选项都没有解决数字错误。',
      '', '## 四组受控对照','',
      'C0是前轮已知失败；D1–D3为新构造的诊断样例。它们用于定位和选择配置，不充当最终确认集。以下分母每组均为4，完整输出、JSON格式和逐字复制分别统计。',
      '', '| 模型/配置 | 完整输出 | JSON合格 | 逐字复制正确 | 秒 |','|---|---:|---:|---:|---:|']
    for k,t in s['diagnostic_totals'].items():lines.append(f"| {k} | {t['complete']}/{t['n']} | {t['schema_valid']}/{t['n']} | {t['exact_copy']}/{t['n']} | {t['seconds']:.1f} |")
    lines+=['', 'baseline为原eager路径；no_cache只关闭KV缓存；sdpa_math只切换至SDPA并强制MATH；full_reduction只关闭BF16 GEMM低精度累加。四组均保持BF16权重，seed42、greedy、cap96、TF32关闭。对照顺序按样例轮换。',
      '', '## 新样例确认','',
      '8条输入在最终选择配置前已经冻结，包含新年份、时刻、小数、带零的整数、金额、重复年份、引号及纯文字。选择门槛为两模型的该配置均4/4；候选优先级提前固定，只有sdpa_math符合条件。3B为原配置对照，7B同时跑原配置与候选配置。本表用于确认运行修复，不是模型能力排名。',
      '', '| 模型/配置 | 完整输出 | JSON合格 | 逐字复制正确 | 秒 |','|---|---:|---:|---:|---:|']
    for k,t in s['confirmation_totals'].items():lines.append(f"| {k} | {t['complete']}/{t['n']} | {t['schema_valid']}/{t['n']} | {t['exact_copy']}/{t['n']} | {t['seconds']:.1f} |")
    lines+=['', '| 新样例 | 原文 | 7B原配置复制内容 | 7B MATH复制内容 |','|---|---|---|---|']
    rows=s['confirmation']['outputs']
    for i in range(1,9):
        a=next(x for x in rows if x['model']=='7b' and x['arm']=='baseline' and x['id']==f'V{i}')
        b=next(x for x in rows if x['model']=='7b' and x['arm']=='sdpa_math' and x['id']==f'V{i}')
        clean=lambda v:(v if v is not None else '[JSON无效]').replace('|','\\|').replace('\n',' ')
        lines.append(f"| V{i} | {clean(a['source'])} | {clean(a['copied_text'])} | {clean(b['copied_text'])} |")
    lines+=['', '## 原因能够说明到哪一层','',
      '补充探针保留原eager算法和BF16权重，只将注意力中的Q/K/V及mask转成FP32，计算后把输出转回BF16。两个已知数字错误均恢复正确；这不是独立验证样例，而是对机制的事后核对。',
      '', '这些受控结果支持：本机当前软件栈的低精度eager注意力计算是数字异常的重要来源。不是重新训练，也不是让模型获得了新知识。尚未把误差进一步分解到QK乘法、概率舍入、PV乘法或某个底层内核，不能泛称所有eager/BF16或所有7B模型都有同一缺陷。',
      '', 'PyTorch 2.10文档说明，MATH注意力默认把FP16/BF16输入提升到FP32进行中间计算，以减轻数值误差，代价是额外内存和可能的耗时。本轮TF32关闭。参见[官方数值精度说明](https://docs.pytorch.org/docs/2.10/notes/numerical_accuracy.html#reduced-precision-reduction-for-fp16-and-bf16-in-scaled-dot-product-attention-sdpa)。',
      '', '## 文件完整性与环境','',
      '本轮通过官方文件页面取得全部4个7B权重分片的SHA-256，重新计算本地哈希后逐一一致，补齐了前轮尚未完成的权重校验。其他缓存文件保持本地冻结哈希一致；没有声称它们全部经过官方字节级校验。模型配置字段已对照[官方配置页](https://huggingface.co/Qwen/Qwen2.5-7B-Instruct/blob/a09a35458c702b33eeacc393d103063234e8bc28/config.json)，3B/7B的四个tokenizer相关文件本地哈希相同。',
      '', '| 权重文件 | SHA-256 | 官方来源 |','|---|---|---|']
    for x in s['official_weights']:lines.append(f"| {x['file']} | `{x['sha256']}` | [文件页]({x['url']}) |")
    lines+=['', 'Windows、RTX4060 Laptop 8GB；torch2.10.0+cu128、transformers4.57.6、accelerate1.15.0。模型revision沿用前轮；GPU预算5GiB，CPU预算3B/7B分别4/8GiB。各模型内部的所有对照、确认和入口测试使用相同设备映射。7B仍有CPU/磁盘卸载，耗时不是等硬件模型效率基准。',
      '', '## 已实现的修复入口','',
      '`runtime_sdpa_math.py`提供显式上下文入口：保持BF16权重，强制SDPA MATH，关闭math注意力的低精度中间计算；退出或异常时恢复相关后端与累加设置。不会偷偷使用其他SDPA后端。',
      '', '实际加载3B和7B各做一次入口集成测试，均与已核验的对应MATH调用生成完全相同的token序列。用法见[运行入口说明](../../docs/RUNTIME_SDPA_MATH_USAGE.md)。推理必须放在with上下文内部。项目默认配置没有切换。',
      '', '## 验证与边界','',
      f"- 核对60次实际生成及{s['checked_input_equalities']}次输入一致性比较；原始token、log-probability、失败JSON均保留在E盘。token审计不是重新计算全部模型logits。",
      '- 工程测试首次发现467项：466通过，1项因未提供本地tokenizer路径跳过。补齐路径后，对齐模块7项全部通过，覆盖该跳过项。新增诊断4项和最终运行状态恢复3项均通过。',
      '- 原有冻结交付没有修改；本轮无训练、无提交/推送、无生产模型升级。',
      '- 本轮检验的是原样复制与运行配置。没有测真实新闻准确率，也没有证明此前所有语义错误都来自这个问题。',
      '- MATH/FP32注意力在长上下文下的显存、吞吐和稳定性尚未验收。',
      '', '下一步应统一两边的MATH运行策略，使用无指代/总数歧义的新任务样例重新比较3B/7B，继续分别统计事实覆盖、条件保留、引文位置和证据关系。旧7B分数应注明原运行配置，不能再用于推断模型能力上限；复制恢复不等于事实核验准确率已经提高。',
      '', '复核：`python scripts/runtime_integrity.py audit`、`python scripts/runtime_integrity_confirm.py audit`、`python scripts/report_runtime_integrity.py verify`。','']
    return '\n'.join(lines)

def files():
    exact=['runtime_integrity.py','runtime_sdpa_math.py','scripts/runtime_integrity.py','scripts/runtime_integrity_confirm.py',
        'scripts/runtime_precision_probe.py','scripts/runtime_math_smoke.py','scripts/report_runtime_integrity.py',
        'tests/test_runtime_integrity.py','tests/test_runtime_sdpa_math.py','docs/RUNTIME_INTEGRITY_PROTOCOL.md','docs/RUNTIME_SDPA_MATH_USAGE.md',
        'data/runtime_integrity_confirmation_20261203.json']
    return {p.relative_to(ROOT).as_posix():sha(p) for p in [*(ROOT/x for x in exact),*sorted(DEST.glob('*'))] if p.is_file() and p.name!='manifest.json'}

def main(action):
    s=collect()
    if action=='build':
        write_new(DEST/'summary.json',s)
        for p in [D/'registration.json',confirm.H/'inputs.json',confirm.H/'decision.json',precision.H/'registration.json',smoke.H/'registration.json']:
            name=p.parent.name+'_'+p.name if p.parent!=D else p.name;write_new(DEST/name,read(p))
        (DEST/'REPORT.md').write_text(render(s),encoding='utf-8')
    elif action=='seal':
        require(read(DEST/'summary.json')==s and (DEST/'REPORT.md').read_text(encoding='utf-8')==render(s),'Report differs')
        raw={str(p):sha(p) for p in D.rglob('*.json')};raw.update({str(p):sha(p) for p in D.parent.glob('runtime_integrity_20261203*.log')})
        write_new(DEST/'manifest.json',{'sealed_at_utc':now(),'parent_sha256':sha(PARENT),'files':files(),'runtime':raw,'generations':60})
    else:
        m=read(DEST/'manifest.json');require(m['files']==files() and m['parent_sha256']==sha(PARENT),'Delivery differs')
        require(read(DEST/'summary.json')==s and (DEST/'REPORT.md').read_text(encoding='utf-8')==render(s),'Derived results differ')
        require(all(sha(Path(p))==h for p,h in m['runtime'].items()),'Runtime artifact differs')
        print({'result':'PASS','generations':60,'repository_files':len(m['files']),'runtime_files':len(m['runtime'])})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','seal','verify']);main(p.parse_args().action)
