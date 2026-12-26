"""A factorial intervention on the release date of actual statistical statements."""
from argparse import ArgumentParser
from datetime import date
import re

from direct_study.boundary import stamp, bind
from . import bulletin as bulletin, bulletin_plan as previous, bulletin_source as src
from .shared import T,F,U, check, key, order, packet, PREP, RUN, require, seal_inputs, sha

PHASE = 'vintage_test'
FILES = [*bulletin.FILES,'docs/ALIGNMENT_VINTAGE.md','alignment_study/vintage.py',
         'alignment_study/vintage_reader.py']
BASE = RUN/'vintage'
PREFIX = 'Use the estimates in the Eurostat release dated '
VIEWS = ('forward','reverse','missing')
EDITIONS = ('early','late')


def numbers(t, data, field):
    return [data[t,area,field] for area in src.REGIONS]


def replace_both(text, values):
    updated = text
    matches = list(re.finditer(r'(\d+\.\d+) million', text))
    require(len(matches) == len(values) == 2 and values[0]>values[1]>0, 'Two nested populations required')
    for match,n in reversed(list(zip(matches,values))):
        start,end = match.span(1)
        updated = updated[:start] + f'{n/1000:.3f}' + updated[end:]
    return updated


def phrase(date_iso):
    when = date.fromisoformat(date_iso)
    return f'{when.day} {src.month_name[when.month]} {when.year}'


def evidence(t, meta, table):
    head = f"Eurostat release dated {phrase(meta['published'])}. "
    lines = [head + f'Seasonally adjusted unemployment data for {src.calendar_name(t)}.']
    for area in src.REGIONS:
        lines.append(' | '.join([area, *(f'{src.LABELS[k]}: {table[t,area,k]}' for k in (1,3))]))
    return '\n'.join(lines)


def build(t, early, late, j, text):
    """Return four crossed questions sharing the same two snapshots and reference date."""
    field = 1 if j == 2 else 3
    dates = [phrase(d[1]['published']) for d in (early,late)]
    require(early[0] == t == late[0]-1 and early[1]['published'] < late[1]['published'], 'Bad issue order')
    values = [numbers(t,r[3],field) for r in (early,late)]
    snippets = [evidence(t,r[1],r[3]) for r in (early,late)]
    require(all(a!=b for a,b in zip(*values)), 'No change in estimates')
    variants = [replace_both(text,x) for x in values]
    require(variants[0] == text and text != variants[1], 'Source mismatch')
    for k, sentence in enumerate(variants):
        for e, requested in enumerate(dates):
            claim = PREFIX + requested + '. ' + sentence
            refs = (snippets, list(reversed(snippets)), [snippets[1-e]])
            items = {v:packet(claim,context) for v,context in zip(VIEWS,refs)}
            yield k,e,items


def make(create=False):
    before = previous.register()
    older = key(previous.PHASE)['rows']
    orig = {(r['release'],r['topic']):r for r in older}
    pages = list(src.load())
    for _,meta,_,_,_ in pages:
        raw = (previous.DIR/(meta['key']+'.html')).read_text(encoding='utf8')
        published = re.findall(r'"datePublished"\s*:\s*"(\d{4}-\d\d-\d\d)',raw)
        require(published == [meta['published']], 'Wrong issue date')
    rows, docs, traces = [], {}, []
    for early,late in zip(pages,pages[1:]):
        t, info, sentences, _, _ = early
        if info['development']:
            continue
        for j in src.COUNTS:
            link = orig[info['key'],src.TOPICS[j]]
            for k,e,items in build(t,early,late,j,sentences[j]):
                for d in items.values():
                    docs[d['id']] = d
                uid = order('version',link['id'],k,e)[:16]
                rows.append(dict(id=uid, original=link['id'], group=link['group'], quarter=link['quarter'],
                                 field=src.TOPICS[j], requested=EDITIONS[e], content=EDITIONS[k],
                                 changed_area=t==2025*12+11, truth=T if e == k else F,
                                 **{name:doc['id'] for name,doc in items.items()}))
            traces.append(dict(id=link['id'], early=info['key'],late=late[1]['key'],month=t,topic=j))
    require(len(rows) == len({r['id'] for r in rows}) == 200 and len(docs)==600 and
            sum(r['changed_area'] for r in rows)==8, 'Registration drift')
    corpus = seal_inputs(PHASE,[docs[k] for k in sorted(docs)],
                         dict(rows=sorted(rows,key=lambda r:r['id'])),create)
    counts = dict(questions=len(rows), originals=len(traces), months=len({r['group'] for r in rows}))
    print(counts)
    return stamp(PREP/'vintage.lock.json',dict(sources=bind(FILES), registers=before, counts=counts,
                 trace=check(BASE/'trace.json',traces,create), origin=sha(PREP/'bulletin.lock.json'),
                 stages={PHASE:corpus}),create)


if __name__ == '__main__':
    cmd = ArgumentParser()
    cmd.add_argument('--create',action='store_true')
    print(make(cmd.parse_args().create))
