"""One inference packet has no split, IDs, labels, URLs, sites, ranks or dates from metadata."""
from argparse import ArgumentParser
from .core import RUN, OUT, code, ident, key, keyed, locked, need, read, save, sha, stamp
from .cohort import get

PACK = RUN / 'inputs'
OUTPUT = RUN / 'runs'
SPLITS = ('fit','cal','recent','earlier')


def packet(text, excerpts):
    need(isinstance(text,str) and text.strip() and isinstance(excerpts,list)
         and len(excerpts)<=4 and all(isinstance(s,str) and s.strip() for s in excerpts),
         'Expected one claim and a list of passages')
    return dict(id=ident('observation',text,excerpts), text=text, passages=excerpts)


def write_panel(name, index, parents, programs, create, notes=None):
    items, links = {}, []
    for qid, mapped in index:
        refs = {}
        for k, r in mapped.items():
            need(r==packet(r['text'],r['passages']) and items.setdefault(r['id'],r)==r, 'Malformed row')
            refs[k] = r['id']
        links.append(dict(id=qid, views=refs))
    keyed(links)
    need(links and all(r['views'] for r in links), 'Empty links')
    p = PACK/name
    inputs = sorted(items.values(),key=lambda r:key('infer',r['id']))
    a = save(p/'blind.json',inputs,create)
    b = save(p/'links.json',links,create)
    meta = dict(panel=name, code=code('inputs.py',*programs), upstream=parents,
                n=len(inputs), claims=len(links), blind=a, links=b, notes=notes or {})
    digest = stamp(p/'plan.json',meta,create)
    print(name,'claims',len(links),'distinct',len(inputs),digest,flush=True)
    return digest


def panel(name):
    folder = PACK/name
    p, sig = locked(folder/'plan.json')
    file = folder/'blind.json'
    need(sha(file)==p['blind'] and p['panel']==name, 'Wrong panel')
    rows = read(file)
    need(len(keyed(rows))==p['n'] and all(r==packet(r['text'],r['passages']) for r in rows),
         'Altered model packet')
    return rows, sig


def links(name):
    meta, sig = locked(PACK/name/'plan.json')
    file = PACK/name/'links.json'
    need(sha(file)==meta['links'], 'Changed packet routing')
    links = read(file)
    need(len(keyed(links))==meta['claims'], 'Links missing')
    return links, sig


def bare(name, create):
    rows, sig = get(name)
    return write_panel('empty_'+name,[(r['id'],dict(none=packet(r['text'],[]))) for r in rows],
                       dict(sample=sig), ['cohort.py','lexicon.py'], create)


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('name',choices=SPLITS)
    cli.add_argument('mode',choices=['create','verify'])
    args = cli.parse_args()
    bare(args.name, args.mode=='create')
