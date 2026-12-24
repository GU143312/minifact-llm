"""Select comparable windows, with BGE-only and keyword selection kept as separate controls."""
from argparse import ArgumentParser
from .core import RUN,OUT, code, ident, key, keyed, locked, need, read, save, sha, stamp
from .inputs import packet,write_panel,SPLITS
from .conditions import attributes, adjustment, marks
from .pairs import id_for,replay
from .passages import pick_two,spans
from .lexicon import grams

MODES = ('literal','semantic','aligned')
BLOCK = RUN/'chosen'


def choose(r, scores):
    q = r['text']
    data = keyed(r['passages'],'doc')
    s = {k:scores[id_for(q,v['text'])]['logits'][0] for k,v in data.items()}
    d = {k:attributes(q,p['text']) for k,p in data.items()}
    adjusted = {k:s[k]+adjustment(d[k]) for k in data}
    order = sorted(data,key=lambda k:-s[k])
    base = pick_two(order,data)
    first = max(data,key=adjusted.get)
    # On the second page, also value conditions unaddressed by the first page.
    def complement(k):
        m = sum(d[k][a]*(1-d[first][a]) for a in ('year','month','unit','basis'))
        missing = marks(q)[5] - marks(data[first]['text'])[5]
        n = len(missing&marks(data[k]['text'])[5])/max(1,len(marks(q)[5]))
        return adjusted[k]+.5*m+.8*n
    order2 = [first]+sorted((k for k in data if k!=first),key=lambda k:-complement(k))
    aligned = pick_two(order2,data)
    return dict(id=r['id'],literal=r['literal'],semantic=base,aligned=aligned,
                bge_order=order,scope_order=order2)


def run(name, create):
    rows, sig = spans(name)
    samples = [(r['text'],s['text']) for r in rows for s in r['passages']]
    scores, bound = replay(name,'bge',samples,sig)
    out = [choose(r,scores) for r in rows]
    file = save(BLOCK/name/'selected.json',out,create)
    files = ['conditions.py','select.py','pairs.py','passages.py']
    spec = dict(sources=sig,bge=bound,code=code(*files),choices=file,protocol=sha(OUT/'METHOD.md'))
    proof = stamp(BLOCK/name/'plan.json',spec,create)
    panels = []
    for x,z in zip(rows,out,strict=True):
        data = keyed(x['passages'],'doc')
        panels.append((x['id'],{k:packet(x['text'],[data[i]['text'] for i in z[k]]) for k in MODES}))
    return write_panel(name,panels,dict(selection=proof),files,create)


def selected(name):
    file = BLOCK/name/'selected.json'
    spec, link = locked(BLOCK/name/'plan.json')
    need(sha(file)==spec['choices'] and sha(OUT/'METHOD.md')==spec['protocol'],'Selection changed')
    return keyed(read(file)), link


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('name',choices=SPLITS)
    parser.add_argument('mode',choices=('create','verify'))
    a = parser.parse_args()
    run(a.name,a.mode=='create')
