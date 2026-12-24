"""Select untouched time cohorts and generate independent, content-only search requests."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from datetime import date
from urllib.parse import unquote
import re
from .core import (DATA, OUT, RUN, PRIOR_HASH, OLD, code, key, ident, keyed, locked,
                   need, raw_check, read, save, sha, stamp, visit)
from .lexicon import canonical, grams, safe_query

SETS = RUN / 'cohorts'
SIZES = {'recent': (200, 200, 120), 'earlier': (200, 200, 120),
         'cal': (140, 140, 100), 'fit': (520, 0, 240)}
YEARS = {'recent': (2023, 2024), 'earlier': (2022,), 'cal': (2020, 2021), 'fit': (2020, 2021)}
TRI = 'SRU'
DATE = re.compile(r'(?<!\d)(?:19|20)\d{2}\s*年(?:\d{1,2}\s*月(?:\d{1,2}\s*[号日])?)?')
UNITS = re.compile(r'[%％℃]|(?:\d|[一二三四五六七八九十百千万亿])[余多]?(?:亿|万|元|人|辆|家|件|例|吨|米|斤|倍|岁|枚|名|场|个|所|次|条|公里)')
SPEECH = re.compile(r'宣称|称|发言|声称|说|表示|报道|回应|宣布|承认|否认|报告|发布|透露')
NEG = re.compile(r'不|无|未|没|否|禁止|拒绝|从未|并非|辟谣|取消')
MULTI = re.compile(r'[，,、；;]|还将|不仅|以及|并且|而且|同时|分别')


def flags(s):
    rest = DATE.sub('', s)
    return dict(year=bool(DATE.search(s)), number=bool(re.search(r'\d', rest)),
                unit=bool(UNITS.search(rest)), speech=bool(SPEECH.search(s)),
                negation=bool(NEG.search(s)), multi=bool(MULTI.search(s)))


def normalized_url(url):
    if not isinstance(url, str) or not url.strip():
        return ''
    return re.sub(r'^https?://(?:www\.)?', '', unquote(url.strip())).rstrip('/')


def exclusion(s):
    no_date = DATE.sub('', s)
    tokens = grams(re.sub(r'[^\u3400-\u9fffA-Za-z]+', '', no_date), (2,))
    return tokens if len(tokens) >= 4 else grams(s, (2,))


def related(a, b):
    common = len(a & b)
    return bool(common and (100*common >= 38*(len(a)+len(b)-common)
                            or common >= 6 and common*5 >= min(len(a),len(b))*4))


class Seen:
    def __init__(self):
        self.used = set()
        self.by = defaultdict(list)
        self.quoted = set()

    def add(self, v, seen_example=False):
        t = v['text']
        u = {('index', v['doc']), ('claim', canonical(t).replace(' ', ''))}
        for k in ('origin', 'ref_url', 'title'):
            if len(v.get(k, '')) >= 5:
                u.add(('url' if k != 'title' else 'title', v[k]))
        # Two exact interior character runs also catch syndicated copies.
        material = canonical(v['excerpt']).replace(' ', '')
        n = len(material)
        quotes = {material[j:j+60] for j in (0, n//3, n//2, n-60) if 0 <= j <= n-60}
        g = frozenset(exclusion(t))
        if not seen_example:
            if not u.isdisjoint(self.used):
                return 'same_article_or_topic'
            if not quotes.isdisjoint(self.quoted):
                return 'repeated_text'
            known = set()
            for token in sorted(g):
                for past in self.by[token]:
                    if past not in known and related(g, past):
                        return 'similar_claim'
                    known.add(past)
        self.used.update(u)
        self.quoted.update(quotes)
        for token in g:
            self.by[token].append(g)
        return None


def group(rows):
    counts = Counter()
    targets = {r['evidence']['target_idx'] for r in rows if 'target_idx' in r['evidence']}
    lib = {i: (url, text) for i, url, text, _ in visit(targets)}
    need(len(lib) == len(targets), 'Invalid reference set')
    previous = Seen()
    pool = []
    for i,r in enumerate(rows):
        e = r['evidence']
        if 'target_idx' not in e:
            counts['different_evidence_schema'] += 1
            continue
        url, body = lib[e['target_idx']]
        text = r['claim'].strip()
        v = dict(id=ident('claim', text), source=i, text=text, domain=r['domain'],
                 origin=normalized_url(r.get('url')), title=canonical(r.get('ori_title','')).replace(' ',''),
                 doc=e['target_idx'], ref_url=normalized_url(e['url']), excerpt=e['text'])
        if i < 15:
            previous.add(v, True)
            counts['previewed'] += 1
            continue
        if not re.fullmatch('[0-9]{4}-[0-9]{2}-[0-9]{2}', r.get('date','')):
            counts['bad_date'] += 1
            continue
        try:
            d = date.fromisoformat(r['date'])
        except ValueError:
            counts['bad_date'] += 1
            continue
        if d.year not in range(2020, 2025) or not safe_query(text):
            counts['bad_form'] += 1
            continue
        if (not v['ref_url'] or url != e['url'] or len(e['text'].strip()) < 30
                or e['text'] not in body):
            counts['untraceable'] += 1
            continue
        if v['origin'] and v['origin'] == v['ref_url']:
            counts['same_page'] += 1
            continue
        start = body.index(e['text'])
        v.update(start=start, end=start+len(e['text']), year=d.year, tags=flags(text))
        pool.append(v)

    usable = []
    for v in sorted(pool, key=lambda x: (-x['year'], key('screen', x['id']))):
        reject = previous.add(v)
        if reject:
            counts[reject] += 1
            continue
        # Identity, evidence trace and event deduplication are decided before reading the label.
        r = rows[v['source']]
        need(type(r['label']) is int and r['label'] in range(3), 'Unexpected label')
        usable.append(dict(**v, truth=TRI[r['label']]))
    counts['accepted'] = len(usable)
    need(sum(counts.values()) == len(rows), 'Unexpected attrition')
    return usable, dict(counts)


def make_pairs(pool):
    bins = defaultdict(list)
    for v in pool:
        bins[v['year'], v['domain'], v['truth']].append(v)
    pairs = []
    for year, domain in sorted({(y, d) for y, d, _ in bins}):
        true = bins[year, domain, 'S']
        false = bins[year, domain, 'R']
        small,big = sorted((true,false), key=len)
        other = {r['id']:r for r in big}
        for x in sorted(small,key=lambda z:key('pick',z['id'])):
            def loss(y):
                diff = [x['tags'][f] != y['tags'][f] for f in ('year','number','unit','speech','multi')]
                return sum(diff), abs(len(x['text'])-len(y['text'])), key('pair',x['id'],y['id'])
            b = min(other.values(),key=loss)
            other.pop(b['id'])
            gid = ident('group',x['id'],b['id'])
            pairs.append([dict(z, part='balanced',pair=gid) for z in (x,b)])
    return sorted(pairs,key=lambda ab:key('draw',ab[0]['pair']))


def capacity(rows):
    for years in [(2020,2021),(2022,),(2023,2024)]:
        pool = [r for r in rows if r['year'] in years]
        print('capacity',years,Counter(r['truth'] for r in pool), 'matched',len(make_pairs(pool)),flush=True)


def sample(rows):
    parts = {n:[] for n in YEARS}
    seen = set()
    for names in [('recent',), ('earlier',), ('cal','fit')]:
        pool = [v for v in rows if v['year'] in YEARS[names[0]]]
        pairs = make_pairs(pool)
        for name in names:
            n = SIZES[name][0]
            need(len(pairs) >= n, 'Insufficient pairs '+name)
            for pair in pairs[:n]:
                parts[name].extend(pair)
                seen.update(v['id'] for v in pair)
            pairs = pairs[n:]
        for name in names:
            for part, y, n in zip(('risk','unknown'), 'RU', SIZES[name][1:]):
                eligible = [v for v in pool if v['truth']==y and v['id'] not in seen]
                need(len(eligible)>=n,'Insufficient '+part+' '+name)
                for v in sorted(eligible,key=lambda v:key('remaining',name,v['id']))[:n]:
                    seen.add(v['id'])
                    parts[name].append(dict(v,part=part,pair=ident(part,v['id'])))
    need(len(seen)==sum(map(len,parts.values())), 'Duplicated sampling')
    return parts


def verify_split(rows, name):
    n, k, u = SIZES[name]
    expected = Counter({('balanced','R'):n, ('balanced','S'):n, ('risk','R'):k, ('unknown','U'):u})
    need(Counter((v['part'], v['truth']) for v in rows)==expected, 'Incorrect sample counts')
    grouped = defaultdict(list)
    for r in rows:
        need(r['year'] in YEARS[name] and r['end']-r['start']==len(r['excerpt']), 'Year or span')
        grouped[r['pair']].append(r)
    for pair in grouped.values():
        if pair[0]['part']=='balanced':
            need(len(pair)==2 and {p['truth'] for p in pair}=={'S','R'} and
                 len({(p['year'],p['domain']) for p in pair})==1, 'Broken match')
        else:
            need(len(pair)==1, 'Risk item incorrectly paired')


def build(action):
    raw = raw_check()
    need(sha(OLD/'manifest.json')==PRIOR_HASH, 'Previous stage modified')
    allrows = read(DATA)
    need(len(allrows)==7643, 'Changed release')
    eligible, reasons = group(allrows)
    print('counts',reasons)
    capacity(eligible)
    if action=='capacity':
        return
    create = action=='create'
    chosen = sample(eligible)
    used = []
    sheets = {}
    for name, rows in chosen.items():
        verify_split(rows,name)
        queries = sorted([dict(id=r['id'], text=r['text']) for r in rows],key=lambda r:key('query',r['id']))
        private = sorted([{k:v for k,v in r.items() if k!='text'} for r in rows],key=lambda r:key('hide',r['id']))
        a = save(SETS/name/'queries.json',queries,create)
        b = save(SETS/name/'private.json',private,create)
        sheets[name] = dict(public=a, secret=b, sizes=list(SIZES[name]))
        used.extend(rows)
    for k in ('id','doc','ref_url'):
        need(len(used)==len({v[k] for v in used}), 'Cross-cohort reuse')
    print('cohorts',stamp(SETS/'plan.json',dict(raw=raw,prior=PRIOR_HASH,
        code=code('cohort.py','lexicon.py'),plan=sha(OUT/'SAMPLING.md'),counts=reasons,
        sets=sheets,n=len(used)),create),flush=True)


def get(name, secret=False):
    info, sig = locked(SETS/'plan.json')
    path = SETS/name/('private.json' if secret else 'queries.json')
    need(sha(path)==info['sets'][name]['secret' if secret else 'public'], 'Cohort changed')
    rows = read(path)
    keyed(rows)
    if not secret:
        need(all(set(r)=={'id','text'} and r['id']==ident('claim',r['text']) for r in rows),
             'Extra fields in queries')
    return rows, sig


if __name__ == '__main__':
    ap = ArgumentParser()
    ap.add_argument('action', choices=('capacity','create','verify'))
    build(ap.parse_args().action)
