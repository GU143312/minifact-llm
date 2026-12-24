"""Select real public claims, never infer missing evidence or article IDs from a label."""
from collections import Counter, defaultdict
import argparse
import json
import re

from direct_study.boundary import bind, stamp
from direct_study.external import clean, cue, statement_reason
from direct_study.overlap import terms, words, shingles
from .shared import T, F, RAW, PREP, require, seal_inputs, packet, order, sha, read

SRC = RAW / 'domain' / 'Snopes'
DIGESTS = {'claims': '0f6ae18fe8b8e83380cd64da6d74d9b6fd2fdf2056132e62b06e433146216712',
           'evidence': '6929b8ab52ec9e1f9e0a7f7250a843d4f34384618885417f1cbf5138c537d6e5'}
RELEASE = '155fcf5b48bc675711310af39b572c3fea84c609'
FILES = ['alignment_study/' + p + '.py' for p in ('shared', 'claims')] + [
    'direct_study/overlap.py', 'direct_study/external.py', 'transfer_study/materials.py',
    'docs/ALIGNMENT_CLAIMS.md']
MEDIA = re.compile(r'\b(photo(?:graph)?s?|pictures?|image|video|audio|footage|shown|pictured|depicts?|'
                   r'meme|screen ?shot|recording|see below|above)\b', re.I)
DIRECT = re.compile(r'\b(?:our investigation|fact[- ]?check(?:ing|ers?)?|the claim (?:is|was)|'
                    r'rumou?r has it|rumou?r (?:is|was)|scam alert|claim rating|'
                    r'legend|satire|fabricated|this story (?:is|was))\b|^\s*(?:claim|status|origins?):', re.I)


def records(name):
    path = SRC / name
    require(sha(path) == DIGESTS[name], 'Unexpected derived Snopes snapshot')
    return [json.loads(line) for line in path.read_text('utf8').splitlines() if line.strip()]


def filtered(statement, raw):
    if statement_reason(statement) or DIRECT.search(statement):
        return 'out_of_scope', []
    usable = []
    for x in raw:
        value = clean(x['text'])
        if not 8 <= len(value.split()) <= 310 or len(value) > 2200:
            continue
        if cue(value) or DIRECT.search(value):
            continue
        a, b = terms(statement), terms(value)
        if len(b - a) < 4 or not a & b or any(words(old[1]) == words(value) for old in usable):
            continue
        if len(usable) and sum(len(v.split()) for _, v in usable) + len(value.split()) > 680:
            continue
        usable.append((x['id'], value))
        if len(usable) == 5:
            break
    return (None if usable else 'no_usable_excerpts'), usable


def pool(stats):
    claims = records('claims')
    materials = records('evidence')
    require(len(claims) == len({c['id'] for c in claims}) == 5810 and len(materials) == 15206,
            'Unexpected source population')
    by = defaultdict(list)
    for r in materials:
        by[r['ref_id']].append(r)
    require(set(by) == {c['id'] for c in claims}, 'Missing or unrelated excerpts')
    for c in claims:
        domain = c['domain']
        if c['label'] not in (1, 2):
            stats[domain + '/neutral_excluded'] += 1
            continue
        y = {2: T, 1: F}[c['label']]
        name = domain + '/' + y + '/'
        text = clean(c['text'])
        drop, excerpts = filtered(text, by[c['id']])
        if drop:
            stats[name + drop] += 1
            continue
        yield dict(upstream=c['id'], label=y, domain=domain, text=text, data=excerpts,
                   media=bool(MEDIA.search(text)), number=bool(re.search(r'\d', text)))


def index():
    from .news import history, raw
    from transfer_study.materials import old_index
    ix, _ = old_index({})
    previous = history()
    ix.evidence.update(previous.evidence)
    for txt in sorted(previous.texts):
        ix.add(' '.join(txt))
    news = set()
    for r in raw('source_info'):
        if r['task_type'] == 'Summary':
            news.add(r['source_id'])
            ix.evidence.update(shingles(r['source_info']))
    for r in raw('response'):
        if r['source_id'] in news:
            ix.add(r['response'])
    return ix


def select():
    ix = index()
    stats = Counter()
    candidates = list(pool(stats))
    selection = []
    for item in sorted(candidates, key=lambda x: (x['domain'] != 'news', order('news', x['upstream']))):
        text = item['text']
        snippets = [e[1] for e in item['data']]
        why = ix.reason(text, snippets=snippets)
        stats[item['domain'] + '/' + item['label'] + '/' + (why or 'included')] += 1
        if why:
            continue
        ix.add(text, snippets=snippets)
        selection.append(item)
    require(sum(stats.values()) == 5810, 'Wrong cohort counts')
    return selection, dict(stats)


def mach(x):
    return (x['number'], x['media'])


def paired(entries):
    def k(x):
        return order('match', x['upstream'])
    choose = {x['upstream']: x for x in entries if x['label'] == F}
    good = sorted((x for x in entries if x['label'] == T), key=k)
    require(len(choose) >= len(good), 'Too few negatives')
    pairs, rest = [], []
    for row in good:
        same = [x for x in choose.values() if mach(x) == mach(row)]
        if not same:
            rest.append(row)
            continue
        pairs.append((row, choose.pop(min(same, key=k)['upstream'])))
    for row in rest:
        alt = min(choose.values(), key=lambda x: (row['media'] != x['media'],
                                                  row['number'] != x['number'], k(x)))
        pairs.append((row, choose.pop(alt['upstream'])))
    return sorted(pairs, key=lambda p: order('pair', p[0]['upstream'])), sorted(choose.values(), key=k)


def swap(docs, pool):
    others = [(x, terms(x['text'] + ' ' + ' '.join(e[1] for e in x['data'])))
              for x in sorted(pool, key=lambda v: order('donor', v['upstream']))]
    used = set()
    for item in sorted(docs, key=lambda x: order('swap', x['upstream'])):
        important = terms(item['text'])
        donor = next(x for x, vocab in others if x['upstream'] not in used and important.isdisjoint(vocab))
        used.add(donor['upstream'])
        require(donor['upstream'] != item['upstream'], 'Wrong swap donor')
        yield item, donor


def pack(name, pairs, extra, create, pool=None):
    corpus, keys = {}, []
    primary = [item for pair in pairs for item in pair]
    donors = {row['upstream']: src for row, src in swap(primary, pool)} if pool is not None else {}
    for i, item in enumerate(primary + extra):
        sid = item['upstream']
        doc = packet(item['text'], [x[1] for x in item['data']])
        require(doc['id'] not in corpus, 'Repeated real statement')
        corpus[doc['id']] = doc
        group = order('proxy', name, i // 2 if i < len(primary) else i)[:16]
        row = dict(id=order('original', sid)[:16], doc=doc['id'], label=item['label'], group=group,
                   domain=item['domain'], media=item['media'], number=item['number'], upstream=sid,
                   excerpt_ids=[x[0] for x in item['data']], extra=i >= len(primary))
        if sid in donors:
            donor = donors[sid]
            second = packet(item['text'], [x[1] for x in donor['data']])
            row.update(swap=second['id'], swap_source=donor['upstream'])
            require(second['id'] not in corpus, 'Swap had no effect')
            corpus[second['id']] = second
        keys.append(row)
    print(name, 'balanced', len(primary), 'extra', len(extra), 'swaps', len(donors),
          'unmatched strata', sum(mach(a) != mach(b) for a, b in pairs))
    return seal_inputs(name, [corpus[k] for k in sorted(corpus)], dict(rows=sorted(keys, key=lambda r: r['id'])),
                       create)


def make(create=False):
    selection, counts = select()
    general = [r for r in selection if r['domain'] == 'general']
    target = [r for r in selection if r['domain'] == 'news']
    learn, plus = paired(general)
    holdout, more = paired(target)
    require(len(learn) >= 500 and len(plus) >= 300 and len(holdout) >= 120, 'Not enough isolated claims')
    stages = {
        'claims_fit': pack('claims_fit', learn[:400], [], create),
        'claims_dev': pack('claims_dev', learn[400:], plus[:300], create),
        'claims_test': pack('claims_test', holdout, more, create, target)}
    return stamp(PREP / 'claims.lock.json', dict(sources=bind(FILES), release=RELEASE, raw=DIGESTS,
                                                stages=stages, counts=counts, unused=len(plus) - 300), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(make(cli.parse_args().create))
