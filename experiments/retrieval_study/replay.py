"""Offline checks. Rerun arithmetic from frozen embeddings, logits and measurement journals."""
import argparse
import math

from direct_study.common import read, require
from .core import PREP, STUDIES, WEIGHTS, verify_files


def verify_order(ranking, fresh):
    require(set(ranking) == {*fresh, 'relevance', 'logits'}
            and all(ranking[k] == v for k, v in fresh.items()), 'Search changed')
    items = list(zip(fresh['fused'], ranking['logits'], strict=True))
    require(all(math.isfinite(x) for _, x in items), 'Non-finite cross-encoder logit')
    require([i for i, _ in sorted(items, key=lambda pair: -pair[1])] == ranking['relevance'],
            'Logits and reranker order do not match')


def retrieval(name):
    from . import packets, rescore, search
    docs = read(PREP / (name + '.pool.json'))
    queries = read(PREP / (name + '.json'))
    query = [r['text'] for r in queries]
    search.signature(name)
    ds, qs = search.embeddings(name, docs, query)
    ranking = read(search.SEARCH / name / 'ranking.json')
    require(list(ranking) == [x['id'] for x in queries], 'Search IDs differ')
    for row, lex, vec in zip(queries, search.bm25(docs, query), search.dense_rank(ds, qs), strict=True):
        verify_order(ranking[row['id']], search.screen(docs, row['text'], lex, vec))
    # Recompute both NLI sorts and packet assignments. Do not call a model in replay.
    rescore.evaluate(name)
    return packets.build(name)


def inputs():
    from . import blind, prepare, repeat, trace
    verify_files(WEIGHTS)
    prepare.freeze(False)
    for name in STUDIES:
        print(retrieval(name), flush=True)
    blind.prepare()
    blind.seal()
    for name in STUDIES:
        repeat.prepare(name)
        print(name, 'readings', repeat.seal(name), flush=True)
    docs, mapping = trace.inputs()
    require(read(trace.ROOT_DIR / 'links.json') == mapping and
            read(trace.FOLDERS / trace.STAGE / 'inputs.json') == docs, 'Trace packets changed')
    print('trace', trace.identity(), flush=True)


def outputs():
    from . import judge, trace
    for name in STUDIES:
        print(name, judge.apply(name, 'verify'), flush=True)
    print('trace', trace.execute('verify'), flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('stage', choices=['inputs', 'outputs', 'all'])
    stage = cli.parse_args().stage
    if stage != 'outputs':
        inputs()
    if stage != 'inputs':
        outputs()
