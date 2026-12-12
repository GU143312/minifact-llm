"""Publish compact campaign evidence; full traces and model files stay on E:."""
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from next_eval.common import read,sha,encoded,require,now
from scripts.relation_semantic import same_or_new
from scripts import grounded_acceptance as accept

E=Path('E:/MiniFact-LLM-runtime/experiments')
OUT=ROOT/'reports/grounded_validation_20261202'
STAGES={'localization':E/'grounded_localization_20261202','nli':E/'grounded_nli_dev_20261202',
        'arithmetic_dev':E/'grounded_arithmetic_dev_20261202','acceptance':E/'grounded_acceptance_20261202'}


def table(cells,names):
    lines=['| 方法 | 支持 / 12 | 反驳 / 12 | 证据不足 / 12 | 总计 / 36 | 锚点 / 9 |',
           '|---|---:|---:|---:|---:|---:|']
    for k,label in names:
        c=cells[k];b=c['by_class']
        lines.append(f"| {label} | {b['supports']['correct']} | {b['contradicts']['correct']} | {b['unresolved']['correct']} | {c['correct']} | {c['anchors_correct']} |")
    return '\n'.join(lines)


def main():
    OUT.mkdir(parents=True,exist_ok=True);reg=accept.validate(STAGES['acceptance'])
    metrics={k:read(v/'metrics.json') for k,v in STAGES.items() if k!='acceptance'}
    metrics['fresh']=read(STAGES['acceptance']/'fresh_metrics.json');metrics['news']=read(STAGES['acceptance']/'news_metrics.json')
    require(metrics['fresh']['actual_generation_records_replayed']==417 and metrics['news']['actual_generation_records_replayed']==200,'Incomplete acceptance')
    for key,value in metrics.items():same_or_new(OUT/(key+'.metrics.json'),value)
    same_or_new(OUT/'fresh_cases.json',{'scope':reg['scope'],'inputs':reg['inputs'],'references':reg['expectations'],
        'typed_references':reg['typed_references'],'boundary_inputs':reg['boundary_inputs'],'boundary_references':reg['boundary_expectations'],
        'stress_inputs':reg['stress_inputs'],'stress_references':reg['stress_expectations']})
    freezes={k:{'registration_sha256':sha(v/'registration.json'),'version':read(v/'registration.json')['version'],
                'created_at_utc':read(v/'registration.json')['created_at_utc'],'sources':read(v/'registration.json')['sources']} for k,v in STAGES.items()}
    same_or_new(OUT/'registrations.public.json',{'scope':'Compact projections, not executable original registrations; full registrations/traces on E:',
        'freezes':freezes,'selected_model':reg['model'],'selected_candidate':reg['selected_candidate'],
        'nli_models':{k:{'repo_id':v['repo_id'],'revision':v['revision']} for k,v in read(STAGES['nli']/'registration.json')['models'].items()}})
    same_or_new(OUT/'cli_check.json',read(E/'grounded_cli_check_20261202/checks.json'))
    loc,nli,dev,fresh,news=(metrics[x] for x in ('localization','nli','arithmetic_dev','fresh','news'))
    costs={}
    for stage in ('fresh','news'):
        run=read(STAGES['acceptance']/stage/'run.json')
        inputs={r['id']:r for k in ('inputs','boundary_inputs','stress_inputs','news_inputs') for r in reg[k]}
        observed=sum(c['elapsed_seconds'] for r in run['results'] for c in r['calls'].values())
        reused=sum(r['calls']['minimal-0']['elapsed_seconds'] for r in run['results']
                   if accept.calc.verify(inputs[r['id']])['status']=='out_of_scope')
        costs[stage]={'all_observed_generation_seconds':observed,
            'sum_of_baseline_generation_seconds_for_hybrid_fallback_rows':reused,
            'note':'Counterfactual reuse accounting, not independently timed hybrid end-to-end latency; parser/load/IO excluded.'}
    same_or_new(OUT/'cost_accounting.json',costs)
    c=fresh['cells']['hybrid-0'];b=fresh['cells']['minimal-0'];effect=fresh['effects']['minimal-0'];ex=fresh['extraction']
    st=fresh['order_stability'];pr=fresh['presentation_stability'];stress=fresh['stress']
    boundary_groups={g:[r for r in fresh['boundary'] if r['group']==g] for g in ('length','conflicting_evidence','missing_bridge')}
    failures=[k for k,v in fresh['gates'].items() if not v]
    lines=[
        '# 本轮验证与实现交付',
        '',
        '2026-12-02（UTC+8）。按顺序完成评价口径核对、两模型理想输入定位、两个 NLI 候选比较、受控数值实现、新样例验收和新闻迁移诊断。没有本项目微调，没有改动默认流程，没有提交或推送。',
        '',
        f"新样例中，数值计算加模型回退为 **{c['correct']}/36**，同期最简提示词基线为 **{b['correct']}/36**。修正 {effect['corrected']} 条、改坏 {effect['harmed']} 条，净变化 {effect['percentage_points']:.2f} 个百分点；按 12 个完整组重采样的 95% 百分位区间为 [{effect['group_bootstrap_95_percentile_pp'][0]:.2f}, {effect['group_bootstrap_95_percentile_pp'][1]:.2f}]。**{'通过全部主验收' if fresh['all_primary_gates_passed'] else '未通过全部主验收，不升级默认方法'}**。",
        '',
        '## 1. 评价依据',
        '',
        '评价的是完整主张与给定证据的关系，分别统计支持、反驳、证据不足。现实真伪、来源可靠性、矛盾证据和模型不确定性不与它混为一谈。EB12/EB29 澄清已收到；名单穷尽、事件日期、复用与短缺、复合否定等旧题仍未完成人工统一裁决，见 [状态记录](REFERENCE_STATUS.md)。',
        '',
        '60 条主张参考（81 个事实、154 项限定）已完成 Agent 辅助双人确认，但模型输出与参考的人工语义对齐尚未完成。本轮没有伪造这部分结果，也没有把公开空白模板当成最新人工稿。',
        '',
        '## 2. 分段理想输入定位',
        '',
        '下表均为旧的已曝光开发材料。两模型固定 revision、BF16/eager、greedy、16 token；每个模型 45×4=180 次实际新生成。expanded 和 structured 是 Agent 理想输入，不是自动抽取器。',
        '',
        table(loc['cells'],[(m+'-'+x,m.upper()+' / '+x) for m in ('3b','7b') for x in ('raw','expanded','structured','minimal')]),
        '',
        '补足语境或提供正确中间事实没有稳定解决判定问题；最好的自动输入对照是 3B/minimal。360 条生成轨迹、180 对跨模型相同提示经过重放核查。两模型各 45 条 raw 输出与历史 BF16 基线的 token 和 log-probability 完全复现。这里没有重新测量全部历史 logits；先前不同评分路径的 0.1 nat 容差问题仍未解决。',
        '',
        '## 3. 换成专门关系分类器的尝试',
        '',
        table(nli['cells'],[(x,x) for x in ('base-raw','large-raw','large-expanded')]),
        '',
        'base 为 cross-encoder/nli-deberta-v3-base；large 为 MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli。均固定 revision、FP32、官方三分类头、完整输入，不静默截断。135 条分类记录审计通过；large/expanded 仍是理想输入。两者都未超过 3B/minimal，因此没有选用。不同架构、训练、接口和精度同时变化，不能声称纯粹隔离了参数规模或训练目标。NLI 分数不是 Qwen token log-probability，也不是校准后的真假概率。',
        '',
        '## 4. 实现与开发结果',
        '',
        '新实现用严格完整记录语法提取四类数值关系，再以 Fraction 计算。主体、单位、时期、全部范围及未知操作数单独保存。引用位置来自实际匹配区间；额外限定、多个 QA 或未识别表达会退出计算。无法解析不等于证据不足。百分比基数为零需要复核。',
        '',
        '旧开发集：数值模块接管 12/45 条，主测试 30/36（支持 12/12、反驳 12/12、证据不足 6/12），锚点 8/9；比 3B/minimal 修正 6 条、改坏 0 条。12 条理想操作数计算也为 12/12；自动结构 12/12 完全匹配，字段 150/150、限定字段 89/89、原文位置 134/134。其余调用明确复用原来相同输入的实际轨迹，没有冒称重新运行。',
        '',
        '运行入口及命令见 [使用说明](../../docs/GROUNDED_VERIFIER_USAGE.md)。这是有明确语法边界的实验功能，不能概括为“通用事实推理已解决”。',
        '',
        '## 5. 冻结新样例验收',
        '',
        '36 条主测试（12 组×3 类）与 9 条锚点换了实体、数字和措辞，但保留概念类型。测试文本曾被同一实现 Agent 看到，不能称独立盲测；没有用测试输出调参。数值压力集另在实现冻结后按固定种子生成 48 条，以独立 Decimal/整数参考验证，仍属于受控模板，不代表自然新闻泛化。',
        '',
        table(fresh['cells'],[('raw-0','3B 原提示词'),('minimal-0','3B 最简提示词'),('hybrid-0','受控计算 + 最简回退')]),
        '',
        '| 稳定性 | 原提示词 | 最简提示词 | 计算 + 回退 |',
        '|---|---:|---:|---:|',
        f"| 三种选项顺序判定一致 /36 | {st['raw']['agreement']} | {st['minimal']['agreement']} | {st['hybrid']['agreement']} |",
        f"| 三种选项顺序都正确 /36 | {st['raw']['all_correct']} | {st['minimal']['all_correct']} | {st['hybrid']['all_correct']} |",
        f"| 三种证据呈现判定一致 /36 | 未测 | {pr['minimal']['agreement']} | {pr['hybrid']['agreement']} |",
        f"| 三种证据呈现都正确 /36 | 未测 | {pr['minimal']['all_correct']} | {pr['hybrid']['all_correct']} |",
        '',
        '证据呈现包括原形式、问答键顺序交换、增加明确无关 QA。后者会让严格单 QA 解析器退出，因而可以暴露回退依赖。选项顺序与证据呈现是两种不同稳定性指标，旋转不算独立样本。',
        '',
        f"未过门槛：`{', '.join(failures) if failures else '无'}`。门槛保留每类 ≥10/12、有效 ≥35/36、顺序一致 ≥33/36、三顺序全对 ≥30/36、锚点 9/9，以及相对最简基线净增 ≥6 且各类不退步。",
        '',
        '主测试剩余七个错误全部来自模型回退：开始与结束日期的区别、部分结果无法证明全称/否定范围、不同说话者的归因、时钟先后、允许与必须的区别，以及合取句中日期属于谁。其中特定时钟反例被误判支持，另六条是证据不足被误判。没有根据这些测试错误继续改规则。',
        '',
        '| 数值结构分项（12 条预定数值题） | 正确 / 总数 |',
        '|---|---:|',
        f"| 完整结构一致 | {ex['exact_records']['correct']} / {ex['exact_records']['total']} |",
        f"| 结构字段覆盖 | {ex['typed_field_recall']['correct']} / {ex['typed_field_recall']['total']} |",
        f"| 限定字段保留 | {ex['qualifier_field_retention']['correct']} / {ex['qualifier_field_retention']['total']} |",
        f"| 原文位置完全匹配 | {ex['exact_source_spans']['correct']} / {ex['exact_source_spans']['total']} |",
        '',
        f"全 45 条路由：{fresh['routes_all45']}。错误字段 {ex['wrong_field_values']}、多余字段 {ex['extra_fields']}。这些是受控数值结构的指标；**原始主张事实召回与限定保留的正式人工语义指标仍为 null**，不能用此表替代。",
        '',
        f"独立数值压力集：最简基线 {stress['cells']['minimal-0']['correct']}/48，计算加回退 {stress['cells']['hybrid-0']['correct']}/48；路由 {stress['routes']}。详见逐例账本，不合并进 36 条主测试。",
        '',
        '| 单列边界检查 | 通过 / 总数 |',
        '|---|---:|',
        *[f"| {name} | {sum(x['passed'] for x in boundary_groups[key])} / {len(boundary_groups[key])} |" for key,name in [('length','长证据，决定性信息在末尾'),('conflicting_evidence','矛盾证据应留待复核'),('missing_bridge','人数/剂次、现在/变化、机构/事件不可互换')]],
        '',
        '当前实现没有一般性的证据冲突检测器。对矛盾包给出三类之一不能算正确复核；相应失败保留。长度检查使用完整 Qwen 输入，NLI 的 512-token 不截断防护仅由适配器测试覆盖，不能冒称真实长新闻 NLI 已实测。',
        '',
        '## 6. 真实新闻迁移诊断',
        '',
        f"200 条旧新闻全部新跑最简判定。规则路由 {news['routes']}，相对这次基线改变 {news['hybrid_changed_baseline']} 条。输出分布：{news['prediction_counts']}。这是已曝光材料的迁移诊断。",
        '',
        '继承的二元现实真伪标签与严格三类证据关系不是同一参考；交叉表只用于诊断，不能当正式准确率。没有完成新的人工关系仲裁、检索或来源认证。本次规则覆盖为零，说明数值收益尚未迁移到这些自然新闻表达，不能宣传新闻准确率提高。',
        '',
        '## 7. 可据此得出的结论与后续',
        '',
        '单纯扩大至 7B、改标签或提供理想事实不足以解决当前语义边界。受控计算能在它覆盖的明确记录上减少可执行关系错误，但开放文本的缺证据、复合范围、归因和冲突处理仍是瓶颈。下一步应先为自然新闻建立独立裁决的严格三类参考，再测试源文支持的结构提取与矛盾检测；只在具备不重叠监督数据后考虑针对性训练。不要继续用已经曝光的这些测试选择提示词或扩充规则。',
        '',
        '## 8. 验证与证据',
        '',
        '本轮共 1,112 条实际生成/分类记录：定位 360、NLI 135、新样例与边界/压力 417、新闻 200；另有中性运行检查，不混入准确率。规则路由重用模型轨迹，不重复计数。147 个冻结源码/数据文件在各阶段检查；完整消息、token、log-probability 或分类 logits、journals、模型和缓存保留 E 盘。审计重建输入并复算保存分数/标签，没有重新前向计算所有 logits。',
        '',
        '混合路由的 metrics 中 elapsed_seconds=0 是未单独计时的占位值，不能解释成零成本。完整原始模型计时及回退样例的观察耗时求和见 [成本口径](cost_accounting.json)；后者排除了加载、解析和 IO，不是独立测量的端到端加速比。另有 CLI 集成检查的两次额外模型调用，不计入实验准确率。',
        '',
        '单元测试：`python -m unittest discover -s tests -v`，435 项，0 失败，1 项缺 tokenizer 路径跳过；随后提供固定 3B tokenizer 路径单跑 `tests.test_token_alignment.AlignmentTests.test_real_qwen_fast_chat_template`，通过。运行命令与哈希见 [交付检查](VERIFICATION.md) 和 [清单](artifact_manifest.json)。',
        '',
        '机器可读证据：[定位](localization.metrics.json)、[NLI](nli.metrics.json)、[开发](arithmetic_dev.metrics.json)、[新样例](fresh.metrics.json)、[新闻](news.metrics.json)、[冻结案例](fresh_cases.json)。公开投影不代替本地完整执行轨迹。原始失败和旧基线均保留。',
        ''
    ]
    (OUT/'REPORT.md').write_text('\n'.join(lines),encoding='utf8')
    raw={}
    for stage,directory in STAGES.items():
        for path in sorted(directory.rglob('*.json')):raw[str(path.relative_to(E)).replace('\\','/')]=sha(path)
    public=[p for p in OUT.iterdir() if p.is_file() and p.name not in ('artifact_manifest.json','delivery_check.json')]
    extra=['scripts/report_grounded_validation.py','scripts/verify_grounded.py','scripts/check_grounded_cli_model.py',
           'scripts/verify_grounded_delivery.py','tests/test_grounded_cli.py','configs/grounded_v1.json','docs/GROUNDED_VERIFIER_USAGE.md','README.md']
    manifest={'created_at_utc':now(),'raw_root':str(E),'raw_json_sha256':raw,'frozen_sources':reg['sources'],
        'delivery_sources':{p:sha(ROOT/p) for p in extra},'public_files':{p.name:sha(p) for p in public},
        'excluded_self_reports':['artifact_manifest.json','delivery_check.json'],
        'scope':'Local integrity manifest, not an independent accuracy or human-reference certification; final verifier output is outside its own hash scope.'}
    (OUT/'artifact_manifest.json').write_bytes(encoded(manifest))
    print(f'Published {len(metrics)} metrics files, {len(raw)} raw JSON hashes, {len(reg["sources"])} frozen sources')


if __name__=='__main__':main()
