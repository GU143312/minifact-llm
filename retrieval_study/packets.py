"""Build blinded model packets; model variants only see text, never reference codes."""
import argparse
from contextlib import contextmanager

from direct_study.common import QUESTION, U, put, read, require
from direct_study.predict import normalize
from evidence_study import measure
from .core import PREP, RUN, STUDIES, code, lock, token
from .rescore import RANK, verify
from .search import SEARCH, choose

FOLDERS = RUN / 'measure'
PLAN = RUN / 'plan'
EMPTY = 'No evidence is available.'
COMMON = ('B', 'H', 'P')
QUANTITY = (*COMMON, 'O', 'M')
CLIMATE = (*COMMON, 'H1', 'P1', 'Q1', 'L1', 'R1', 'N1', 'E')


@contextmanager
def experiment(name):
    require(name in STUDIES, 'Unexpected stage')
    old, old_dir = measure.ALLOWED, measure.RUN
    try:
        measure.ALLOWED = (name,)
        measure.RUN = FOLDERS
        yield
    finally:
        measure.ALLOWED, measure.RUN = old, old_dir


def diagnostic(k, available, refs, target):
    ids = {e['pos'] for e in refs if e['verdict'] == target and e['pos'] in available}
    return sorted(ids, key=lambda i: token('diagnostic', k, i))[:1]


def variants(name, row, docs, search, rank, key=None):
    k = row['id']
    b, h, p = search['lexical'], search['relevance'], rank['decisive']
    pick = dict(B=choose(docs, b), H=choose(docs, h), P=choose(docs, p))
    extra = {}
    if name == 'quantity':
        old = [e['answer'] for e in row['evidence']]
        pick.update(O=[], M=choose(docs, h, start=old[:1], blocked=old))
        extra = dict(O=old, M=old[:1])
    else:
        # The oracle and neutral controls are the only arms assigned using a reference key.
        refs, y = key['references'], key['truth']
        avail = rank['restricted']
        correct = diagnostic(k, avail, refs, y) if y != U else []
        neutral = diagnostic(k, avail, refs, U)
        pick.update(H1=h[:1], P1=p[:1], Q1=avail[:1], L1=rank['local'][:1],
                    R1=correct, N1=neutral, E=[])
    require(tuple(pick) == (QUANTITY if name == 'quantity' else CLIMATE), 'Arm mismatch')
    return pick, extra


def packet(text, answers, identity=None):
    items = [dict(question=QUESTION, answer=s) for s in answers or [EMPTY]]
    return dict(id=identity or 'W-' + token('reading', text, items), text=text, context={}, evidence=items)


def materialize(name):
    docs = read(PREP / (name + '.pool.json'))
    query = read(PREP / (name + '.json'))
    search = read(SEARCH / name / 'ranking.json')
    ranks = read(RANK / name / 'shortlist.json')
    key = read(PREP / 'climate.key.json') if name == 'climate' else {}
    require(len(query) == len(search) == len(ranks), 'Missing query')
    links, unique = {}, {}
    for item in query:
        k = item['id']
        pick, extra = variants(name, item, docs, search[k], ranks[k], key.get(k))
        links[k] = {}
        for arm, positions in pick.items():
            prefix = extra.get(arm, [])
            answers = prefix + [docs[i] for i in positions]
            row = packet(item['text'], answers)
            if name == 'quantity' and row['evidence'] == item['evidence']:
                row = item.copy()
            require(unique.setdefault(row['id'], row) == row, 'Packet hash collision')
            links[k][arm] = dict(packet=row['id'], positions=positions, original=len(prefix))
    packets = sorted(unique.values(), key=lambda r: token('order', r['id']))
    require(len(links) == len(query) and normalize(packets) == packets, 'Invalid batch')
    return packets, links


def spec(name):
    return dict(code=code('packets'), relevance=verify(name))


def signature(name, create=False):
    return lock(PLAN / name, spec(name), ['arms.json'], create)


def build(name, create=False):
    spec(name)
    packets, links = materialize(name)
    path = PLAN / name / 'arms.json'
    if create:
        put(path, links)
    require(read(path) == links, 'Different packets')
    plan = signature(name, create)
    with experiment(name):
        init = measure.register(name, packets, dict(plan=plan), create)
    return dict(stage=name, inputs=init, distinct=len(packets), full=sum(map(len, links.values())))


def check(name):
    root = FOLDERS / name
    require(read(root / 'input.lock.json')['spec'] == {'plan': signature(name)}, 'Different method')
    with experiment(name):
        return measure.open_rows(name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('name', choices=STUDIES)
    parser.add_argument('--create', action='store_true')
    args = parser.parse_args()
    print(build(args.name, args.create))
