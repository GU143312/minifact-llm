"""Secondary audit of HTML cells and exact counterfactual edits without using the reader."""
from collections import Counter
from decimal import Decimal
from html.parser import HTMLParser
import re

from . import bulletin_plan as plan
from .bulletin_source import TOPICS, REGIONS, calendar_name, load, show
from .shared import inputs, key, require, read


class Tables(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.inside = False
        self.text = None

    def handle_starttag(self, tag, attrs):
        if tag == 'table':
            require(not self.inside, 'Nested source table')
            self.inside = True
            self.tables.append([])
        elif self.inside and tag == 'tr':
            self.tables[-1].append([])
        elif self.inside and tag in ('th','td'):
            self.text = []

    def handle_data(self, data):
        if self.text is not None:
            self.text.append(data)

    def handle_endtag(self, tag):
        if tag == 'table':
            self.inside = False
        if self.inside and tag in ('th','td'):
            self.tables[-1][-1].append(' '.join(''.join(self.text).split()))
            self.text = None


def number(text):
    return Decimal(text.replace(',', ''))


def target(text, spans):
    return [text[lo:hi] for lo,hi in spans]


def edit_trace(source, changed, actions):
    previous = current = 0
    for action in actions:
        lo,hi = action['source']
        a,b = action['revised']
        require(previous <= lo < hi <= len(source) and current <= a < b <= len(changed)
                and source[previous:lo] == changed[current:a] and source[lo:hi] != changed[a:b],
                'Untracked edit')
        previous,current = hi,b
    require(actions and source[previous:] == changed[current:], 'Truncated audit')
    return tuple(target(s, [v[k] for v in actions]) for s,k in
                 [(source,'source'), (changed,'revised')])


def volumes(text):
    mult = {'million':1000, 'thousand':1}
    return [number(x)*mult[y] for x,y in re.findall(r'([\d,.]+) (thousand|million)',text)]


def proof(r,x,y,t,j,data):
    """Verify a contradiction for each type and preserve the order of any printed comparisons."""
    a,b = edit_trace(x,y,r['positions'])
    k = r['edit']
    eu,ea = REGIONS
    if k == 'period':
        field = 1 if j in (3,4) else 3
        require(set(a+b) == {calendar_name(t-1),calendar_name(t-12)} and
                any(data[t-1,g,field] != data[t-12,g,field] for g in REGIONS), 'Wrong month')
    elif k == 'direction':
        require(j in (3,4,7,8) and set(a+b) == {'decreased','increased'}
                and 'by 0 thousand' not in x, 'Empty change')
    elif k == 'region':
        require(j in (0,1) and set(a+b) == {eu,ea} and
                data[t,eu,0] != data[t,ea,0], 'Nonconflicting region')
    elif k == 'population':
        geo = eu if j==9 else ea
        require(j in (9,10) and a == ['women','men'] and b == ['men','women']
                and data[t,geo,4] != data[t,geo,5], 'Nonconflicting swap')
    elif k in ('amount','unit'):
        first,second = volumes(y)
        require(j in (2,5) and first == volumes(x)[0] and second != volumes(x)[1] and
                0 < second < first and second*1000 == int(second*1000), 'Unit or amount mismatch')
    elif k == 'rate':
        require(len(a) == 1 and number(a[0]) != number(b[0]), 'Unchanged rate')
        # A synthetically changed quantity must respect directions in the same sentence.
        parts = [y] if j in (0,1) else re.split(r',? and (?:the unemployment rate for men was |(?=[0-9.]+%))',y)
        require(len(parts) == (1 if j in (0,1) else 2), 'Unresolved shared subject')
        for part in parts:
            values = [number(s) for s in re.findall(r'(\d+\.\d+)%',part)]
            signs = re.findall(r'\b(up|down) from',part)
            if ' and from ' in part:
                signs.append(signs[0])
            require(len(values) == len(signs)+1 and all((values[0]>v if sign=='up' else values[0]<v)
                    for v,sign in zip(values[1:],signs)), 'Inconsistent comparison')
    else:
        require(False, 'Unknown edit')


def verify():
    docs = {d['id']: d for d in inputs(plan.PHASE)}
    meta = key(plan.PHASE)['rows']
    index = {(r['release'],r['topic']): r for r in meta}
    cells = {x['key']: x['table'] for x in read(plan.WORK/'cells.json')}
    checked = Counter()
    for t,source,text,data,_ in load():
        name = source['key']
        doc = Tables()
        doc.feed((plan.DIR/(name+'.html')).read_text(encoding='utf8'))
        doc.close()
        require(len(doc.tables) >= 3 and len(cells[name]) == 36, 'Different cell count')
        for r in cells[name]:
            row = doc.tables[r['table']-1][r['row']-1]
            require(row[0] == r['area'] and row[r['column']-1] == r['printed'], 'Cell provenance')
            checked['cells'] += 1
        if source['development']:
            continue
        for j, x in enumerate(text):
            r = index[name,TOPICS[j]]
            y = docs[r['changed']]['text']
            proof(r,x,y,t,j,data)
            checked['altered'] += 1
            if 'equivalent' in r:
                z = docs[r['equivalent']]['text']
                edit_trace(x,z,r['conversion'])
                require(volumes(x) == volumes(z) and len(volumes(z)) == 2,
                        'Equivalent unit shift changed magnitude')
                checked['conversions'] += 1
            for view in ('original','changed','incomplete','changed_gap','equivalent'):
                if view not in r:
                    continue
                item = docs[r[view]]
                require(item['text'] == (y if view.startswith('changed') else z if view=='equivalent' else x),
                        'Wrong statement')
                keep = range(6)
                if view in ('incomplete','changed_gap'):
                    keep = (1,3) if '%' in x else (0,2,4,5)
                require([e['answer'] for e in item['evidence']] == show(data,t,keep), 'Wrong material')
                checked['inputs'] += 1
    require(checked == dict(cells=972, inputs=1150, altered=275, conversions=50), 'Audit count differs')
    return dict(checked)
