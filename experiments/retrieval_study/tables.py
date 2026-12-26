"""Tables in the narrative are recomputed from case rows and verified at every replay."""
from direct_study.common import F, T, U, read, require
from .core import OUT
from .coverage import separate
from .present import md_table

NAMES = dict(main='数字', extra='追加假例', binary='气候', nei='原标不足', paired='单句')


def title(key):
    return '保守拦截' if key == 'guard' else key


def pct(v, n=1):
    return f'{100*v/n:.2f}%'


def interval(data):
    return ' 至 '.join(f'{100*x:.2f}' for x in data)


def primary(panel, keys):
    table = panel['methods']
    lines = []
    for name in keys:
        t = table[name]
        joint = panel['joint'].get(name)
        lines.append([title(name), t['true_correct'], t['false_correct'], t['correct'],
                      pct(t['correct'], t['n']), t['strict'], t['missed'], t['fp'], t['abstain'],
                      joint['evidence_and_right'] if joint else '—'])
    return md_table(['流程', '真例答对', '假例答对', '合计', '准确率', '假判真', '未检出',
                     '真判假', '弃答', '同向且答对'], lines)


def gains(metrics):
    changes = []
    for g in ('main', 'binary'):
        for v in metrics[g]['primary'].values():
            z = v['pair']
            changes.append([NAMES[g]+' '+v['reference']+' → '+title(v['candidate_key']),
                            z['wins'], z['losses'], f"{z['net']:+d}",
                            f"{100*z['net']/metrics[g]['n']:+.2f}",
                            interval(z['delta_ci95_per_row']['accuracy']),
                            interval(z['delta_ci95']['accuracy'])])
    return md_table(['同题比较', '改对', '改错', '净增', '百分点', '按题 95%', '按来源 95%'], changes)


def risks(metrics):
    rows = []
    for g in ('main', 'extra', 'binary'):
        for v in metrics[g]['primary'].values():
            r = v['pair']['risk_changes']
            def cell(k):
                z = r[k]
                return f"{z['new']} / {z['removed']}"
            def upper(k):
                z = r[k]
                if z['pointwise_guarantee']:
                    return '逐题保证'
                return ' / '.join(f'{z[a]*100:+.2f}' for a in
                                  ('net_upper95_iid', 'upper_row', 'upper_group'))
            rows.append([NAMES[g]+' '+v['reference']+' → '+title(v['candidate_key']),
                         cell('strict'), upper('strict'), cell('missed'), upper('missed'),
                         cell('fp') if 'fp' in r else '—'])
    return md_table(['比较', '假判真', '假判真上限', '未检出', '未检出上限', '真判假'], rows)


def extra(metrics):
    neg = metrics['extra']['methods']
    return md_table(['300 条假例', '假判真', '未检出', '弃答', '无效'],
                    [[title(k), v['strict'], v['missed'], v['abstain'], v['invalid']]
                     for k, v in neg.items()])


def alarms(rows):
    out = []
    for a in 'OHP':
        pos = [r for r in rows if r['truth'] == T]
        for m in 'DC':
            selected = [r for r in pos if r['pred'][m+a] == F]
            b = [sum(r['reading'][a]['relation'] == s for r in selected) for s in 'SRIA']
            require(sum(b) == len(selected), 'Incomplete positive cross-tab')
            totals = [sum(r['reading'][a]['relation'] == s for r in pos) for s in 'SRIA']
            require(sum(totals) == len(pos), 'Incomplete evidence denominator')
            out.append([m+a, len(selected), *[f'{x}/{n}' if n else '—'
                                              for x, n in zip(b, totals, strict=True)]])
    return md_table(['流程', '真判假', '包支持', '包反驳', '不足', '歧义'], out)


def retrieval_diffs(panels):
    """Secondary intervals for retrieval changes, always keeping the classifier fixed."""
    from .metrics import pair
    output = []
    for g, start in [('main', 'CO'), ('binary', 'CB')]:
        for k in (start, 'CH'):
            z = pair(panels[g], k, 'CP')['pair']
            output.append([NAMES[g]+' '+k+' → CP', z['wins'], z['losses'],
                           interval(z['delta_ci95_per_row']['accuracy']),
                           *[interval(z['delta_ci95'][v]) for v in ('accuracy', 'missed', 'fp')]])
    return md_table(['只换材料', '改对', '改错', '按题准确率', '按来源准确率',
                     '按来源未检出', '按来源真判假'], output)


def abstentions(panels):
    rows = []
    for g, keys in [('main', 'OHP'), ('extra', 'P'), ('binary', 'EHP'), ('nei', 'EP')]:
        for a in keys:
            seq = [r for r in panels[g] if r['pred']['D'+a] == U]
            groups = {y: [r['pred']['C'+a] for r in seq if r['truth'] == y] for y in (T, F, U)}
            require(sum(row.count(U) for row in groups.values()) ==
                    sum(r['values'][a]['fallback'] for r in seq), 'Unexpected rejection policy')
            for y, tag in [(T, '真'), (F, '假'), (U, '不足')]:
                group = groups[y]
                if group:
                    rows.append([NAMES[g]+' '+a+' · '+tag, len(group), group.count(T),
                                 group.count(F), group.count(U), group.count(None)])
    return md_table(['材料与原标签', 'D 判不足', 'C 判支持', 'C 判反驳', 'C 保留不足', '无效'], rows)


def ceilings(ranges):
    rows = []
    for g in ('main', 'binary'):
        for key, tag in (('three', '三包'), ('expanded', '扩展')):
            data = ranges[g]['ranges'][key]
            for m in ('D', 'C', 'DC'):
                r = data[m]
                rows.append([NAMES[g]+tag+' '+m, r['any_right'], r['all_wrong'],
                             *[r['limits'][k] for k in ('strict', 'missed', 'fp')],
                             '可行' if r['possible_points'] else '不可行'])
    return md_table(['可选范围', '最多答对', '都没答对', '最少假判真', '最少未检出',
                     '最少真判假', '满足点估计'], rows)


def diagnostics(metrics):
    table = metrics['binary']['methods']
    lines = []
    for a in ('H1', 'P1', 'Q1', 'L1', 'E'):
        for m in 'DC':
            key = m+a
            t = table[key]
            lines.append([key, t['true_correct'], t['false_correct'], t['correct'],
                          t['strict'], t['missed'], t['fp'], t['abstain']])
    return md_table(['392 条', '真例答对', '假例答对', '合计', '假判真', '未检出',
                     '真判假', '弃答'], lines)


def nei(metrics):
    lines = []
    for k in ('DB', 'CB', 'DH', 'CH', 'DP', 'CP', 'guard', 'DN1', 'CN1', 'DE', 'CE'):
        v = metrics['nei'][k]
        lines.append([title(k), v['abstain'], v['returned_true'], v['returned_false'], v['invalid']])
    return md_table(['原标不足 160 条', '保留不足', '判支持', '判反驳', '无效'], lines)


def movement(metrics, crossed):
    lines = []
    for votes in ('0', '2', '3'):
        z = crossed[votes]
        for m in 'DC':
            t = z[m]['whole']
            val = t['as_labeled']
            match = metrics['binary']['controls'][votes]['neutral_checks'][m]
            lines.append([m+' · '+str(z['n']), val['R1'], val['N1'], val['E'], match['both_right'],
                          *[val[k] for k in ('RR', 'RN', 'NR', 'NN')], t['all_four'], t['all_seven']])
    return md_table(['流程与题数', 'R', 'N', '空', 'R 和 N', 'RR', 'RN', 'NR', 'NN',
                     '四格全对', '七种全对'], lines)


def changes(crossed):
    lines = []
    for key in ('R1-RN', 'R1-NR', 'RN-NR', 'R1-RR', 'N1-NN'):
        for m in 'DC':
            z = crossed['0'][m]['whole']['transitions'][key]
            diff = f"{z['more_appropriate']} / {z['less_appropriate']}"
            lines.append([m+' '+key.replace('-', ' → '), z['changed'], diff,
                          z['gained'], z['lost'], z['from_correct_to_false'],
                          z['from_correct_to_true']])
    return md_table(['比较', '改判', '按材料改对 / 改错', '原标签新增命中', '原标签失去命中',
                     '真对变判假', '假对变判真'], lines)


def split_votes(ref):
    rows = []
    for key, tag in (('no_vote', '零票'), ('minority_or_half', '有票未过半'), ('majority', '过半')):
        x = ref['n1'][key]
        rows.append([tag, x['n'], x['supported'], x['D']['kept'], x['C']['kept'],
                     x['D']['both'], x['C']['both']])
    return md_table(['投不足票', '题数', '原真例', 'D 判不足', 'C 判不足', 'D 两句都对', 'C 两句都对'], rows)


def swapped(sig):
    labels = dict(accuracy_count='原标签命中', strict='假判真', missed='未检出', fp='真判假',
                  reported_true='判支持', reported_false='判反驳', undecided='不足')
    rows = []
    for g in ('main', 'extra', 'binary', 'nei', 'paired'):
        for k, tag in labels.items():
            if k in sig[g]:
                z = sig[g][k]
                c = z['cells']
                rows.append([NAMES[g]+' '+tag, c['AA'], c['AB'], c['BA'], c['BB'],
                             f"{z['net']:+g}", f"{z['nli']:+g}", f"{z['other']:+g}", z['interaction']])
    return md_table(['指标', '原包', '只换推断', '只换其余', '全换', '净变',
                     '推断平均', '其余平均', '交互差'], rows)


def binding(t):
    lines, ranks = [], []
    for a in ('X', 'AB', 'BA'):
        z = t['all'][a]
        for m in 'DC':
            v = z[m]
            lines.append([m+' '+a, v['s'], v['r'], v['s']+v['r'], v['strict'], v['missed'],
                          v['fp'], v['no_info'], v['same_key'], v['whole_four'], v['whole_six']])
        r = z['rank']
        ranks.append([a, r['per_key'].get('up', 0), r['interaction'].get('up', 0),
                      r['interaction'].get('tied', 0), r['interaction'].get('down', 0),
                      r['both'], r['separated'], z['C']['whole_four']])
    return (md_table(['流程', '真对', '假对', '合计 / 76', '假判真', '未检出', '真判假',
                      '保留不足', '一对全对', '四题全对', '六题全对'], lines),
            md_table(['C 的输入', '单键排对 / 38', '总差正', '并列', '负', '双键排对',
                      '真分全高', '四题答对'], ranks))


def results():
    m, c, r, sig, vote, t = [read(OUT/(k+'.json')) for k in
                              ('metrics', 'crossed', 'ranges', 'signals', 'references', 'binding')]
    return tables(m, c, r, sig, vote, t, read(OUT/'materials.json'), read(OUT/'predictions.json'),
                  read(OUT/'score_limits.json'))


def tables(m, c, r, sig, vote, t, materials, predictions, bounds):
    from .score_limits import report_table
    from .outcomes import join
    panels = separate(join(materials, predictions, {v['id'] for v in read(OUT/'sources.json')}))
    base = ['DB', 'CB', 'DH', 'CH', 'DP', 'CP', 'guard']
    counts, ranking = binding(t)
    return {
        'REPORT': dict(
            quantity=primary(m['main'], ['DO', 'CO', *base[:-1], 'DM', 'CM', 'guard']),
            climate=primary(m['binary'], base), extra=extra(m), gains=gains(m), risks=risks(m),
            alarms=alarms(panels['main'])),
        'LIMITS': dict(ceilings=ceilings(r), boundaries=report_table(bounds)),
        'CONTROLS': dict(
            diagnostics=diagnostics(m), insufficient=nei(m), matched=movement(m, c),
            changes=changes(c), votes=split_votes(vote), swapped=swapped(sig),
            abstentions=abstentions(panels), retrieval=retrieval_diffs(panels)),
        'BINDING': dict(binding=counts, ranking=ranking),
    }


def verify():
    for filename, contents in results().items():
        text = (OUT/(filename+'.md')).read_text(encoding='utf-8')
        for name, table in contents.items():
            require(text.count(table) == 1, 'Missing or stale table in '+filename+': '+name)


if __name__ == '__main__':
    verify()
