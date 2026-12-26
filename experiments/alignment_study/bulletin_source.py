"""Independent release audit. No import of the candidate reader or its features.

Check months, populations, cells and all figures against each release by regenerating
the regular prose from table values, allowing for observed editorial variants.
"""
from calendar import month_abbr, month_name
from decimal import Decimal
import html
import re

from .bulletin_plan import DIR, catalog
from .shared import require

SECTION = {'Overview':5, 'Youth unemployment':4, 'Unemployment by sex':2}
TOPICS = ('area_rate','eu_rate','total','monthly','annual','under25','youth_rate',
          'youth_monthly','youth_annual','eu_sex','area_sex')
RATES = (0,1,6,9,10)
COUNTS = (2,5)
CHANGES = (3,4,7,8)
REGIONS = ('EU','euro area')
TITLES = ['Seasonally adjusted unemployment, totals',
          'Seasonally adjusted youth (under 25s) unemployment',
          'Seasonally adjusted unemployment rates (%), by sex']
LABELS = ('total rate (%)','total persons (thousands)','youth rate (%)','youth persons (thousands)',
          'male rate (%)','female rate (%)')
DATE = r'\b(?:'+'|'.join(month_name[1:])+r') \d{4}\b'


def calendar_name(t):
    return f'{month_name[t%12 + 1]} {t//12}'


def plain(text):
    return ' '.join(html.unescape(re.sub('<[^>]*>', '', text)).split())


def passages(raw):
    headings = [(plain(x[1]), x.start(), x.end()) for x in
                re.finditer(r'<h[23]\b[^>]*>(.*?)</h[23]>', raw, re.S|re.I)]
    groups, out = [], []
    for j, (title, _, start) in enumerate(headings):
        if title not in SECTION:
            continue
        view = raw[start:headings[j+1][1]]
        paragraphs = [plain(m) for m in re.findall(r'<p\b[^>]*>(.*?)</p>', view, re.S)]
        sentences = [s for p in paragraphs for s in re.split(r'(?<=\.) ', p) if s]
        all_numeric = [s for s in sentences if '%' in s or 'million' in s or 'thousand' in s]
        require(len(all_numeric) == SECTION[title] and all(s.endswith('.') for s in all_numeric),
                'Review changed in-scope sentences')
        groups.append(title)
        out.extend(all_numeric)
    require(groups == list(SECTION) and len(out) == len(TOPICS), 'Missing release sections')
    return out


def header(cells, slot, t):
    ix = next(i for i,r in enumerate(cells) if r[0].startswith('Euro area'))
    require(cells[0][0] == TITLES[slot] and ix in (3,4), 'Unexpected table')
    names = [v for v in cells[1] if v]
    require(names == (['Males','Females'] if slot == 2 else
                      ['Rates (%)','Number of persons (in thousands)']), 'Bad series labels')
    periods = [t-12,t-3,t-2,t-1,t]
    if ix == 4:
        years = [v for v in cells[2] if v]
        require(len(years) % 2 == 0 and years[:len(years)//2] == years[len(years)//2:],
                'Unpaired year headings')
        # Some consecutive year cells are merged, and some are repeated at the year boundary.
        half = list(dict.fromkeys(years[:len(years)//2]))
        require(half == [str(t//12-1),str(t//12)], 'Year mismatch')
    columns = [c.replace('Sept','Sep') for c in cells[ix-1] if c]
    expected = [month_abbr[v%12+1] + (f'-{v//12%100:02d}' if ix == 3 else '') for v in periods]
    require(columns == expected * 2, 'Wrong date columns')


def table(raw, t):
    tables = re.findall(r'<table\b[^>]*>(.*?)</table>', raw, re.S|re.I)[:3]
    require(len(tables) == 3, 'Missing table')
    result, lineage = {}, []
    for slot, body in enumerate(tables):
        rows = [[plain(c) for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', row, re.S)]
                for row in re.findall(r'<tr\b[^>]*>(.*?)</tr>',body,re.S)]
        header(rows,slot,t)
        if any(x.isdigit() for x in rows[2]):
            raw_row = re.findall(r'<tr\b[^>]*>(.*?)</tr>',body,re.S)[2]
            years = [plain(x) for attrs,x in re.findall(r'<t[dh]([^>]*)>(.*?)</t[dh]>',raw_row,re.S)
                     for _ in range(int(re.search(r'colspan="(\d+)"',attrs)[1]))]
            years = years[-10:]
            expected = [str(v//12) for v in (t-12,t-3,t-2,t-1,t)]*2
            # March 2025 release: the unused December female column has a blank year.
            require(len(years) == 10 and all(years[j] == expected[j] for j in (0,3,4,5,8,9)),
                    'Year spanning wrong column')
        for region in REGIONS:
            name = region if region == 'EU' else 'Euro area'
            if region == 'euro area' and not any(r[0] == name for r in rows):
                # The release reports pre-2026 periods as EA20 until Jan 2026 becomes the anchor.
                name += ' 20' if t < 2026*12 else ' 21'
            take = [i for i,r in enumerate(rows) if r[0] == name]
            require(len(take) == 1 and len(rows[take[0]]) == 11, 'Missing geography')
            for v in (0,1):
                for j, when in [(1,t-12),(4,t-1),(5,t)]:
                    col = 5*v+j
                    raw_number = rows[take[0]][col]
                    kind = 2*slot + v
                    numeric = raw_number.replace(' ', '')
                    require(re.fullmatch(r'\d+' if kind in (1,3) else r'\d+\.\d', numeric),
                            'Unusable estimate')
                    key = (when,region,kind)
                    require(key not in result, 'Duplicate table key')
                    result[key] = Decimal(numeric)
                    lineage.append(dict(table=slot+1, row=take[0]+1, column=col+1, series=kind,
                                        area=name, when=calendar_name(when), printed=raw_number))
    require(len(result) == 36, 'Incomplete release')
    return result, lineage


def load():
    for i, meta in enumerate(catalog()):
        anchor = 2024*12+7+i
        raw = (DIR/(meta['key']+'.html')).read_text(encoding='utf-8')
        text = passages(raw)
        require(calendar_name(anchor) in text[0], 'Monthly release discontinuity')
        data, links = table(raw, anchor)
        yield anchor, meta, text, data, links


def show(data, t, keep):
    docs = []
    for when in (t-12, t-1, t):
        lines = [f'Unemployment report for {calendar_name(t)}. Seasonally adjusted data for {calendar_name(when)}.']
        for area in REGIONS:
            values = [f'{LABELS[k]}: {data[when,area,k]}' for k in keep]
            lines.append(' | '.join([area, *values]))
        docs.append('\n'.join(lines))
    return docs


def trend(data,t,r,k,other):
    value = data[t,r,k]
    former = data[other,r,k]
    date = calendar_name(other)
    if value == former:
        return f'stable compared with {date}'
    change = 'up' if value > former else 'down'
    return f'{change} from {former}% in {date}'


def amount(data,t,r,k,other):
    diff = data[t,r,k] - data[other,r,k]
    if diff == 0:
        return 'remained unchanged'
    return ('increased' if diff > 0 else 'decreased') + f' by {abs(diff)} thousand'


def generate(data,t,j):
    """Determine all expected quantities and relationships from cells and publication slots."""
    eu, area = REGIONS
    when = calendar_name(t)
    def change(r,k,prior=1):
        return trend(data,t,r,k,t-prior)
    if j in (0,1):
        r = eu if j else area
        rate = data[t,r,0]
        main = (f'The EU unemployment rate was {rate}% in {when}' if j else
                f'In {when}, the euro area seasonally adjusted unemployment rate was {rate}%')
        return f'{main}, {change(r,0)} and {change(r,0,12)}.'
    if j in COUNTS:
        k = 1 if j == 2 else 3
        n = f'{data[t,eu,k]/1000:.3f}'
        m = f'{data[t,area,k]/1000:.3f}'
        if j == 2:
            return (f'Eurostat estimates that {n} million persons in the EU, of whom {m} million in the '
                    f'euro area, were unemployed in {when}.')
        return (f'In {when}, {n} million young persons (under 25) were unemployed in the EU, '
                f'of whom {m} million were in the euro area.')
    if j in CHANGES:
        k = 1 if j in (3,4) else 3
        series = 'youth unemployment' if k == 3 else 'unemployment'
        old = t - (1 if j in (3,7) else 12)
        return (f'Compared with {calendar_name(old)}, {series} {amount(data,t,eu,k,old)} in the EU '
                f'and {amount(data,t,area,k,old)} in the euro area.')
    if j == 6:
        return (f'In {when}, the youth unemployment rate was {data[t,eu,2]}% in the EU, {change(eu,2)} '
                f'and {data[t,area,2]}% in the euro area, {change(area,2)}.')
    require(j in (9,10), 'Unknown topic')
    r = eu if j == 9 else area
    prefix = f'In {when}' if j == 9 else 'In the euro area'
    region = ' in the EU' if j == 9 else ''
    return (f'{prefix}, the unemployment rate for women was {data[t,r,5]}%{region}, {change(r,5)} '
            f'and the unemployment rate for men was {data[t,r,4]}%, {change(r,4)}.')


def canonical(text, t, j):
    phrase = (text.replace('the previous month',calendar_name(t-1)).replace('seasonally-adjusted','seasonally adjusted')
                   .replace('also ','').replace(', and ',' and ').replace('compared to ','compared with ')
                   .replace('as well as ', 'and ').replace('both in the EU','in the EU'))
    if j in (0,1):
        phrase = phrase.replace(' and with ', ' and stable compared with ')
        if ' and from ' in phrase:
            word = re.search(r', (up|down) from ', phrase)[1]
            phrase = phrase.replace(' and from ', f' and {word} from ')
        if ' and in ' in phrase:
            prefix = re.search(r', ((?:up|down) from [\d.]+% in) ',phrase)[1]
            phrase = phrase.replace(' and in ', f' and {prefix} ')
    if j in CHANGES:
        phrase = phrase.replace(', while it ', ' and ')
        if ' and by ' in phrase:
            word = re.search(r'(increased|decreased) by', phrase)[1]
            phrase = phrase.replace(' and by ', f' and {word} by ')
        if ' and in the euro area' in phrase:
            action = re.search(r'unemployment (.+?) in the EU',phrase)[1]
            phrase = phrase.replace(' and in the euro area',f' and {action} in the euro area')
    if j == 10:
        phrase = phrase.replace(f'% in {calendar_name(t)}', '%')
    if ', both stable compared with ' in phrase:
        first, shared = phrase.split(', both ')
        a,b = first.split(' and ')
        phrase = a+', '+shared[:-1]+' and '+b+', '+shared
    return phrase


def audit(source,t,j,data):
    rendered = generate(data,t,j)
    actual = canonical(source,t,j)
    if rendered == actual:
        return 'matched'
    return 'manual_review'


def mismatches():
    for t,meta,text,data,links in load():
        for j,x in enumerate(text):
            if audit(x,t,j,data) != 'matched':
                yield t, j, x, canonical(x,t,j), generate(data,t,j)
