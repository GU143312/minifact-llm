"""Read-only local check for two Eurostat tables. No study labels, examples or model state."""
import argparse
from datetime import date
from decimal import Decimal, DecimalException
from hashlib import sha256
from functools import lru_cache
import json
import re
import sys

from . import bulletin_plan as pages, bulletin_reader as reader, bulletin_source as source
from . import catalog, ledger
from .shared import OUT, T, F, U, object_sha, read, require

CHAIN = '241f02ae4ef0f0732da15beb1f05bf8d88b216d84fe567e815b85f5e15374f9b'
REASONS = {
    'exact': '所列各项与该版统计表一致。',
    'value_conflict': '至少一项与该版统计表有明确冲突。',
    'missing_fields': '该版统计表缺少所需的地区、时段或指标。',
    'unavailable_edition': '未收录指定的发布日期，未改用相邻版本。',
    'outside_grammar': '无法覆盖整句或其中的限定，不作判断。',
    'ambiguous_period': '时间锚点不唯一，无法确定比较期。',
    'not_available': '缺少本地快照或文件核验失败，无法作答。'
}
TITLES = {T: '表内支持', F: '表内反驳', U: '证据不足'}


def editions():
    index = OUT / 'bulletins.json'
    chain = read(index)['source'] if index.is_file() else read(pages.WORK / 'selection.json')['chain']
    require(object_sha(chain) == CHAIN, 'Release catalog changed')
    return {r['published']: (2024 * 12 + 7 + i, r) for i, r in enumerate(chain)}


def snapshot(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, 'Wrong source edition')
    return data


def quote(text, positions):
    require(all(0 <= a < b <= len(text) for a, b in positions), 'Span outside sentence')
    return [dict(start_idx=a, end_idx=b, quote=text[a:b]) for a, b in sorted(set(map(tuple, positions)))]


def concluded(checks):
    verdict = reader.judge([x['ok'] for x in checks])
    return dict(verdict=verdict, reason={T: 'exact', F: 'value_conflict', U: 'missing_fields'}[verdict],
                checks=checks)


def decline(reason):
    return dict(verdict=U, reason=reason, checks=[])


@lru_cache(maxsize=1)
def population_table(validated_bytes):
    return catalog.Catalog(json.loads(validated_bytes))


@lru_cache(maxsize=2)
def edition_table(validated_bytes, at):
    return source.table(validated_bytes.decode('utf8'), at)


def population(text):
    """Resolve only geography, series and requested years. Never search for the claimed number."""
    db = population_table(snapshot(catalog.SNAP, catalog.DIGEST))
    query = ledger.parse(text, db.names)
    if not query:
        return decline('outside_grammar')
    cells = []
    for geo, year, series in query.keys():
        row = db.index.get((geo, year, series))
        cells.append(dict(geo=geo, region=db.names[geo], year=year, series=series,
                          jsonstat_index=row.offset if row else None, value=str(row.value) if row else None,
                          unit=catalog.KINDS[series][1]))
    result = ledger.verify(text, [], db.names, lambda k: db.index[k].prose() if k in db.index else None)
    require(result['verdict'] in (T, F) or result['reason'] == 'missing_fields', 'Lookup failed')
    op = 'delta' if len(cells) == 2 else 'rescale' if query.base else 'level'
    unit = f'per {query.base:,} people' if query.base else 'count'
    check = dict(region=db.names[query.code], series=query.series, operation=op, expected=str(query.reported),
                 actual=result.get('observed'), output_unit=unit, records=cells,
                 ok=None if result['verdict'] == U else result['verdict'] == T,
                 positions=quote(text, [(0, len(text))]))
    return dict(source=dict(url=catalog.URL, sha256=catalog.DIGEST, snapshot='2026-07-21'),
                **concluded([check]))


@lru_cache(maxsize=2)
def earlier_table(validated_bytes, at):
    from . import earlier_source
    return earlier_source.table(validated_bytes.decode('utf8'), at)


def monthly(text, published, *, expanded=False):
    """Only the specified publication is read. Audit every operand against its original HTML cell."""
    release = editions().get(published)
    folder, decode, evaluate = pages.DIR, edition_table, reader.evaluate
    if expanded:
        from . import earlier_source, earlier_plan, ellipsis
        evaluate = ellipsis.evaluate
        if not release:
            release = earlier_source.releases().get(published)
            folder, decode = earlier_plan.RAW_DIR, earlier_table
    if not release:
        return decline('unavailable_edition')
    at, meta = release
    raw = snapshot(folder / (meta['key'] + '.html'), meta['raw'])
    data, lineage = decode(raw, at)
    visible = source.show(data, at, range(6))
    report = reader.label(at)
    provenance = dict(url=meta['url'], sha256=meta['raw'], published=published, reference=report,
                      euro_area_size=20 if at < 2026 * 12 else 21, seasonally_adjusted=True)
    observed = evaluate(dict(text=text, evidence=[dict(answer=s) for s in visible]))
    if not observed['parsed']:
        return dict(source=provenance, **decline('outside_grammar'))
    # Relative dates in the publisher's grammar are anchored to the report month.
    # Reject conflicting explicit anchors in user-supplied prose.
    tests = observed['checks']
    leading = re.match(fr'In ({reader.DATE}), ', text)
    relative = 'previous month' in text or 'the same month ' in text
    primary = set()
    for i, c in enumerate(tests):
        following = tests[i+1] if i+1 < len(tests) else None
        is_reference = (c['operation'] == 'level' and following and
                        following['operation'] == 'direction' and following['before'] == c['at']
                        and following['series'] == c['series'] and following['region'] == c['region'])
        if not is_reference:
            primary.add(c['at'])
    if len(primary) != 1 or (leading and leading[1] not in primary) or (relative and report not in primary):
        return dict(source=provenance, **decline('ambiguous_period'))
    if any(c['operation'] == 'delta' and Decimal(c['expected']) == 0 for c in tests):
        return dict(source=provenance, **decline('outside_grammar'))
    rows = {}
    for v in lineage:
        series = source.LABELS[v['series']]
        region = 'EU' if v['area'] == 'EU' else 'euro area'
        rows[region, series, v['when']] = v
    checks = []
    for c in observed['checks']:
        field = reader.SERIES[c['series']]
        units = 'thousand persons' if c['series'] in reader.COUNTS else '%'
        cells = []
        for when, value in [(c['at'], c['left']), (c['before'], c['right'])]:
            if when is None:
                continue
            loc = rows.get((c['region'], field, when))
            require((loc is None and value is None) or
                    (loc is not None and value is not None and
                     Decimal(loc['printed'].replace(' ', '')) == Decimal(value)), 'Untraceable value')
            address = {k: loc[k] for k in ('table', 'row', 'column', 'area', 'printed')} if loc else None
            cells.append(dict(period=when, unit=units, value=value, address=address))
        checks.append(dict(region=c['region'], series=field, operation=c['operation'],
                           output_unit='sign' if c['operation'] == 'direction' else units,
                           expected=c['expected'], actual=c['actual'], ok=c['ok'], records=cells,
                           positions=quote(text, c['positions'])))
    answer = concluded(checks)
    require(answer['verdict'] == observed['B'], 'Verdict drift')
    return dict(source=provenance, **answer)


def check(text, published=None, *, expanded=False):
    """Publication is an explicit ISO date for monthly reports. Without it use demo_r_gind3 only."""
    out = dict(text=text, publication=published,
               dataset='unemployment' if published is not None else 'demo_r_gind3')
    if expanded:
        out['expanded'] = True
        if published is None:
            return dict(**out, **decline('unavailable_edition'))
    if (not isinstance(text, str) or not text.strip() or len(text) > 1200 or not text.isprintable()
            or any(len(re.sub(r'\D', '', n)) > 18 for n in re.findall(r'[0-9.,]+', text))):
        return dict(**out, **decline('outside_grammar'))
    if published is not None:
        try:
            require(date.fromisoformat(published).isoformat() == published, 'Expected YYYY-MM-DD')
        except (ValueError, TypeError):
            return dict(**out, **decline('unavailable_edition'))
    try:
        analysis = monthly(text, published, expanded=expanded) if published is not None else population(text)
    except (ValueError, OSError, KeyError, IndexError, TypeError, DecimalException, OverflowError):
        analysis = decline('not_available')
    return dict(**out, **analysis)


def display(result):
    head = [TITLES[result['verdict']] + '　' + REASONS[result['reason']]]
    info = result.get('source')
    if info:
        if 'published' in info:
            head.append(f"发布日 {info['published']}　统计期 {info['reference']}　"
                        f"季节调整　欧元区按 {info['euro_area_size']} 国")
        else:
            head.append(f"地区人口表　快照日期 {info['snapshot']}")
        head.append(info['url'])
    symbol = {True: '✓', False: '×', None: '?'}
    operations = dict(delta='前者减后者', rescale='换算', level='原值', direction='比较方向')
    for c in result['checks']:
        def describe(n):
            if n is None:
                return '缺项'
            if c['output_unit'] == 'sign':
                return {'-1': '下降', '1': '上升', '0': '持平'}[n]
            return f"{n} {c['output_unit']}"
        head.append(f"{symbol[c['ok']]} {c['region']}  {c['series']}  {operations[c['operation']]}  "
                    f"声明 {describe(c['expected'])}　核算 {describe(c['actual'])}")
        for r in c['records']:
            if 'year' in r:
                where = f"{r['geo']}  {r['year']}"
                pointer = f"JSON-stat [{r['jsonstat_index']}]" if r['value'] is not None else '未收录'
            else:
                where = r['period']
                p = r['address']
                pointer = f"第 {p['table']} 表 {p['row']} 行 {p['column']} 列" if p else '未收录'
            head.append(f"    {where}  {r['value'] if r['value'] is not None else '—'} {r['unit']}  {pointer}")
    return '\n'.join(head)


def main(argv=None):
    cli = argparse.ArgumentParser(description='从封存的 Eurostat 表格核查一句英文统计声明。只读取本地资料。')
    cli.add_argument('text', nargs='?', help='人口表为默认来源。月报需另给发布日期。')
    cli.add_argument('--published', help='失业月报发布日期，格式 YYYY-MM-DD')
    cli.add_argument('--editions', action='store_true', help='列出已登记的发布日期与统计月份')
    cli.add_argument('--json', action='store_true', help='输出结论、单位、原表位置和句内位置')
    cli.add_argument('--expanded', action='store_true', help='月报试验版，支持省略和较早的七期月报')
    args = cli.parse_args(argv)
    if args.editions:
        if args.text is not None or args.published is not None:
            cli.error('查看目录时无需提供声明或日期。')
        index = editions()
        if args.expanded:
            from . import earlier_source
            index = {**earlier_source.releases(), **index}
        data = [dict(published=k, reference=reader.label(at), url=m['url'])
                for k, (at, m) in index.items()]
        print(json.dumps(data, indent=2) if args.json else
              '\n'.join(f"{r['published']}  {r['reference']:16}  {r['url']}" for r in data))
        return 0
    if args.text is None:
        cli.error('需要一句英文声明。')
    if args.expanded and not args.published:
        cli.error('月报试验版请同时指定 --published 和日期。')
    value = check(args.text, args.published, expanded=args.expanded)
    print(json.dumps(value, ensure_ascii=False, indent=2) if args.json else display(value))
    return int(value['reason'] == 'not_available')


if __name__ == '__main__':
    sys.exit(main())
