"""Seal the arithmetic and retrieval predictions before reading the benchmark answers."""
from argparse import ArgumentParser
from direct_study.boundary import bind, stamp
from .shared import inputs, RUN, PREP, sha, check
from .ledger import verify
from .catalog import catalog

FILES = ['alignment_study/' + p + '.py' for p in ('lookup', 'catalog', 'ledger', 'shared')]
DIR = RUN / 'lookup'


def execute(create=False):
    docs = inputs('records_test')
    db = catalog()
    rows = []
    table = {k: r.prose() for k, r in db.index.items()}
    for doc in docs:
        v = [e['answer'] for e in doc['evidence']]
        given = verify(doc['text'], v, db.names)
        searched = verify(doc['text'], v, db.names, table.get)
        rows.append(dict(id=doc['id'], same=given, search=searched))
    seal = check(DIR / 'predictions.json', rows, create)
    return stamp(DIR / 'lock.json', dict(predictions=seal, cohort=sha(PREP / 'records.lock.json'),
                                        sources=bind(FILES)), create)


if __name__ == '__main__':
    parser = ArgumentParser()
    parser.add_argument('--create', action='store_true')
    print(execute(parser.parse_args().create))
