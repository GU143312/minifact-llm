"""An intentionally bounded, proof-producing reader for the Eurostat unemployment layout.

Read only the visible release anchor, sentence and supplied rows. Numbers from the sentence
never select a table, series, month or region. No published text or study keys are imported.
"""
from dataclasses import dataclass
from decimal import Decimal
import re

from .shared import T, F, U

MONTHS = 'January February March April May June July August September October November December'.split()
DATE = r'(?:' + '|'.join(MONTHS) + r') 20\d\d'
TIME = r'(?:' + DATE + r'|the previous month|the same month (?:last year|a year earlier))'
NUM = r'(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?'
REGION = r'(?:EU|euro area)'
SERIES = {'all': 'total rate (%)', 'under25': 'youth rate (%)', 'men': 'male rate (%)',
          'women': 'female rate (%)', 'count': 'total persons (thousands)',
          'young': 'youth persons (thousands)'}
RATES = ('all', 'under25', 'men', 'women')
COUNTS = ('count', 'young')
SIGNS = {'up': 1, 'down': -1, 'stable': 0, 'increased': 1, 'decreased': -1, 'unchanged': 0}
DIGIT = re.compile(NUM)


class Outside(ValueError):
    """Unsupported phrase or invalid table. No partial coverage credit."""


def accept(ok):
    if not ok:
        raise Outside()


def parse_value(text):
    accept(re.fullmatch(NUM, text))
    return Decimal(text.replace(',', ''))


def month(text, current=None):
    if text == 'the previous month':
        return current - 1
    if text.startswith('the same month '):
        return current - 12
    accept(re.fullmatch(DATE, text))
    word, year = text.split()
    return 12 * int(year) + MONTHS.index(word)


def label(index):
    return f'{MONTHS[index%12]} {index//12}'


def decode(passages):
    table = {}
    report = None
    reverse = {v:k for k,v in SERIES.items()}
    for text in passages:
        header, *rows = text.splitlines()
        m = re.fullmatch(fr'Unemployment report for ({DATE})\. Seasonally adjusted data for ({DATE})\.', header)
        accept(m and rows)
        anchor = month(m[1])
        when = month(m[2])
        accept(report in (None, anchor) and when in (anchor, anchor-1, anchor-12))
        report = anchor
        for row in rows:
            area, *items = row.split(' | ')
            accept(area in ('EU','euro area') and items)
            for entry in items:
                factor, value = entry.rsplit(': ', 1)
                series = reverse[factor]
                k = area, series, when
                accept(k not in table)
                value = parse_value(value)
                accept(value <= 100 if series in RATES else value == value.to_integral_value())
                table[k] = value
    accept(report is not None)
    return report, table


@dataclass(frozen=True)
class Test:
    region: str
    series: str
    at: int
    operation: str
    before: int | None
    expected: Decimal
    positions: tuple

    def evaluate(self, data):
        a = data.get((self.region, self.series, self.at))
        b = None if self.before is None else data.get((self.region, self.series, self.before))
        result = None
        if a is not None and (self.before is None or b is not None):
            if self.operation == 'level':
                result = a
            elif self.operation == 'delta':
                result = a-b
            elif self.operation == 'direction':
                result = Decimal((a > b) - (a < b))
            else:
                raise Outside()
        def fmt(x):
            return str(x) if x is not None else None
        return dict(region=self.region, series=self.series, at=label(self.at), before=label(self.before)
                    if self.before is not None else None, operation=self.operation, left=fmt(a), right=fmt(b),
                    expected=fmt(self.expected), actual=fmt(result), positions=[list(x) for x in self.positions],
                    ok=None if result is None else result == self.expected)


def scaled(number, unit):
    return parse_value(number) * {'million': Decimal(1000), 'thousand': Decimal(1)}[unit]


def spans(m, *names):
    return tuple(m.span(k) for k in names if m[k] is not None)


def volumes(text, report):
    time_first = fr'(?:In (?P<start>{DATE}), )?'
    end = fr'(?: in (?P<end>{DATE}))?'
    count = fr'(?P<n>{NUM}) (?P<u>million|thousand)'
    alt = fr'(?P<m>{NUM}) (?P<v>million|thousand)'
    pattern = (time_first + r'(?:Eurostat estimates that )?' + count +
               r' (?P<y>young )?(?:people|persons)(?P<age> \(under 25\))?(?P<verb> were unemployed)?'
               r' in the (?P<eu>EU), of whom ' + alt +
               r'(?P<verb2> were)? in the (?P<ea>euro area)(?P<ending>, were unemployed)?' + end)
    m = re.fullmatch(pattern, text)
    accept(m and (bool(m['start']) != bool(m['end'])) and (m['verb'] or m['ending']))
    accept(not m['age'] or m['y'])
    period = month(m['start'] or m['end'])
    series = 'young' if m['y'] else 'count'
    for n, u, geo in [('n','u','eu'), ('m','v','ea')]:
        yield Test(m[geo], series, period, 'level', None, scaled(m[n], m[u]),
                   spans(m, n, u, geo, 'y', 'age', 'start', 'end'))


def changes(text, report):
    movement = r'(?:increased|decreased)'
    m = re.fullmatch(fr'Compared (?:with|to) (?P<old>{TIME}), (?P<y>youth )?unemployment '
            fr'(?P<first>{movement}) by (?P<n>{NUM}) (?P<u>thousand|million) in the (?P<geo>{REGION})'
            fr',? (?:and|but|while)(?: (?:it |unemployment )?(?P<second>{movement}))?'
            fr' (?:by )?(?P<m>{NUM}) (?P<v>thousand|million) in the (?P<geo2>{REGION})', text)
    accept(m and m['geo'] != m['geo2'])
    then = month(m['old'], report)
    accept(then < report)
    group = 'young' if m['y'] else 'count'
    for n, u, geo, name in [('n','u','geo','first'), ('m','v','geo2','second' if m['second'] else 'first')]:
        qty = scaled(m[n], m[u]) * SIGNS[m[name]]
        yield Test(m[geo], group, report, 'delta', then, qty, spans(m, 'old', 'y', n, u, geo, name))


class Cursor:
    def __init__(self, text):
        self.text = text
        self.offset = 0

    def take(self, pattern, *, required=True):
        m = re.compile(pattern).match(self.text, self.offset)
        if not m:
            if required:
                raise Outside()
            return None
        self.offset = m.end()
        return m

    @property
    def done(self):
        return self.offset == len(self.text)


def comparisons(reader, heads, report, both=False):
    last = None
    while not reader.done:
        delimiter = r'(?:,? and |, )'
        if both:
            delimiter += 'both '
        lead = reader.take(delimiter+r'(?:also )?(?P<word>stable|unchanged|up|down|from|with|compared with)\b')
        direction = lead['word']
        continued = direction in ('with', 'compared with')
        if continued:
            accept(last is not None and last['word'] in ('stable', 'unchanged'))
            direction = last['word']
            lead = last
        elif direction == 'from':
            accept(last is not None and last['word'] in ('up','down'))
            lead = last
            direction = last['word']
        else:
            last = lead
            if direction in ('up','down'):
                reader.take(r' from')
        level = None
        if direction in ('stable','unchanged'):
            if not continued:
                reader.take(r' (?:compared (?:with|to)|from)')
        else:
            level = reader.take(fr' (?P<n>{NUM})% in')
        date = reader.take(fr' (?P<d>{TIME})')
        before = month(date['d'], report)
        for who, what, period, scope in heads:
            accept(before < period)
            where = scope + spans(date, 'd')
            if level:
                yield Test(who, what, before, 'level', None, parse_value(level['n']),
                           where + spans(level, 'n'))
            yield Test(who, what, period, 'direction', before, Decimal(SIGNS[direction]),
                       where + spans(lead,'word'))
        if len(heads) > 1 or reader.text[reader.offset:].startswith(
                (', and the unemployment rate', ' and the unemployment rate', ', and the rate', ' and the rate')):
            break
        if re.match(fr',? and (?:at )?{NUM}% in the ', reader.text[reader.offset:]):
            break


def rates(text, report):
    reader = Cursor(text)
    start = reader.take(fr'In (?:(?P<d>{DATE})|the (?P<geo>{REGION})), ', required=False)
    anchor = month(start['d']) if start and start['d'] else report
    location = start['geo'] if start else None
    common = spans(start, 'd','geo') if start else ()
    first = reader.take(fr'[Tt]he (?:(?P<geo>{REGION}) )?(?:seasonally adjusted )?'
                        r'(?P<young>youth )?unemployment rate(?: for (?P<sex>women|men))? was ')
    expect_pair = bool(first['young'] or first['sex'])
    accept(not (first['young'] and first['sex']))
    heads = []
    for j in range(1 + int(expect_pair)):
        if j:
            reader.take(r',? and (?:at )?')
            second = None
            if first['sex']:
                second = reader.take(r'the (?:unemployment )?rate for (?P<sex>men|women) was ')
                accept(first['sex'] != second['sex'])
        level = reader.take(fr'(?P<n>{NUM})%')
        conditions = reader.take(fr' in (?:(?P<d>{DATE})|the (?P<geo>{REGION}))',
                                 required=False)
        where = [x for x in (location, first['geo'], conditions['geo'] if conditions else None) if x]
        if first['sex'] and j and not where:
            where = [heads[0][0]]
            if first_location:
                scope_carry = spans(first_location,'geo')
            else:
                scope_carry = ()
        else:
            scope_carry = ()
        if not j:
            first_location = conditions
        accept(where and len(set(where)) == 1)
        who = where[0]
        period = month(conditions['d']) if conditions and conditions['d'] else anchor
        scope = common + scope_carry + spans(first, 'geo', 'young')
        if conditions:
            scope += spans(conditions, 'geo', 'd')
        what = 'under25' if first['young'] else 'all'
        if first['sex']:
            sex = first if not j else second
            what = sex['sex']
            scope += spans(sex, 'sex')
        heads.append((who, what, period, scope))
        yield Test(who, what, period, 'level', None, parse_value(level['n']), scope+spans(level, 'n'))
        if not j and expect_pair:
            rest = reader.text[reader.offset:]
            if re.match(fr',? and (?:(?:at )?{NUM}% in the |the (?:unemployment )?rate for )', rest):
                continue
        shared = reader.text[reader.offset:].startswith(', both ')
        accept(not shared or len(heads) == 2)
        yield from comparisons(reader, heads if shared else heads[-1:], report, shared)
    accept(reader.done)
    if first['young']:
        accept(len({head[0] for head in heads}) == 2)


def read_statement(text, report):
    accept(text.endswith('.'))
    core = text[:-1]
    rule = changes if core.startswith('Compared ') else rates if '%' in core else volumes
    tests = list(rule(core, report))
    accept(tests)
    for m in DIGIT.finditer(text):
        accept(any(i <= m.start() and m.end() <= j for t in tests for i,j in t.positions))
    return tests


def judge(values):
    if any(x is False for x in values):
        return F
    return T if values and all(x is True for x in values) else U


def evaluate(doc):
    text = doc['text']
    try:
        report, table = decode([item['answer'] for item in doc['evidence']])
        tests = read_statement(text, report)
        checks = [t.evaluate(table) for t in tests]
    except (KeyError, IndexError, Outside, ValueError):
        return dict(parsed=False, checks=[], B=U, first=U, presence=U)
    results = [e['ok'] for e in checks]
    # A shortcut which ignores both the region and dates and does not compute differences.
    found = [t.expected.copy_abs() in table.values() for t in tests if t.operation != 'direction']
    return dict(parsed=True, checks=checks, B=judge(results), first=judge(results[:1]),
                presence=judge(found))
