"""Cross-check fact keys without using the generator, and adversarially test the table boundary."""
from collections import Counter
from decimal import Decimal
from itertools import product
from fractions import Fraction
import argparse
import re

from direct_study.boundary import bind, stamp
from .catalog import catalog, SNAP
from .ledger import verify, parse
from .shared import PREP, RUN, T, F, U, inputs, key, require, read, sha, check

CODE = ['alignment_study/' + p + '.py' for p in ('crosscheck', 'ledger', 'catalog', 'shared')]


def original():
    source = read(SNAP)
    dimensions = [source['dimension'][k]['category'] for k in source['id']]
    sequence = [sorted(x['index'], key=x['index'].get) for x in dimensions]
    # Independent Cartesian decoder of the source JSON-stat cells.
    archive = {}
    for i, (interval, series, geo, year) in enumerate(product(*sequence)):
        raw = source['value'].get(str(i))
        if raw is None or str(i) in source['status']:
            continue
        archive[i] = ((geo, int(year), series), Fraction(str(raw)))
    return archive


def observed(references, facts):
    report = []
    for i in references:
        require(i in facts, 'A missing or flagged cell was used')
        report.append(facts[i])
    return report


def affirm(text, needed, truth, directory):
    parsed = parse(text, directory)
    require(parsed and parsed.keys() == [k for k, _ in needed], 'Wording does not encode the actual keys')
    x = needed[0][1]
    if len(needed) == 2:
        x -= needed[1][1]
    if parsed.base:
        x *= Fraction(parsed.base, 1000)
    require((x == Fraction(parsed.reported)) == (truth == T), 'Recomputed outcome differs')


def intervene(text, observed_lines, remove, drop, names, substitute):
    verified = {}
    permuted = list(reversed(observed_lines))
    for name, material in [('reverse', permuted), ('duplicate', [*permuted, remove])]:
        verified[name] = verify(text, material, names)['verdict']
    # Fabricated conflicts are used only for a unit test and are never saved as evidence.
    fields = remove.split(' | ')
    fields[4] = str(Decimal(fields[4]) + 1)
    collision = verify(text, [*observed_lines, ' | '.join(fields)], names)
    verified['collision'] = collision['verdict'] == U and collision['reason'] == 'conflicting_records'
    verified['unavailable'] = verify(text, drop, names, lambda k: None)['verdict'] == U
    verified['wrong_return'] = verify(text, drop, names, lambda k: substitute)['verdict'] == U
    verified['unexpected_text'] = verify(text + ' An independent second claim.', observed_lines, names)['verdict'] == U
    return verified


def inspect(create=False):
    db = catalog()
    facts = original()
    require(all(facts[row.offset] == (row.key, Fraction(row.value)) for row in db.index.values()),
            'Raw table and typed view differ')
    documents = {r['id']: r for r in inputs('records_test')}
    tests, refs = Counter(), set()
    count = 0
    for item in key('records_test')['rows']:
        cases = item['cases']
        needs = observed(item['required'], facts)
        expected = {k for k, _ in needs}
        texts = {documents[v['doc']]['text'] for v in cases.values()}
        require(len(texts) == 1, 'Assertion changed across interventions')
        text = next(iter(texts))
        affirm(text, needs, item['label'], db.names)
        for name, arm in cases.items():
            actual = set()
            for offset, snippet in zip(arm['rows'], documents[arm['doc']]['evidence'], strict=True):
                k, x = facts[offset]
                require(db.index[k].prose() == snippet['answer'], 'Citation content changed')
                refs.add(offset)
                actual.add(k)
            require((expected - actual == {needs[0][0]}) if name == 'gap' else expected <= actual,
                    'Gap not exactly the intervened record')
        def lines(view):
            return [e['answer'] for e in documents[cases[view]['doc']]['evidence']]
        gap, equal, append = lines('gap'), lines('equal'), lines('append')
        require(append[:-1] == gap and len(equal) == len(gap) and
                len(set(equal) - set(gap)) == 1 and append[-1] in equal, 'Not a single-key intervention')
        trial = intervene(text, equal, append[-1], gap, db.names, gap[0])
        for tag, value in trial.items():
            tests[tag] += int(value == item['label'] if tag in ('reverse', 'duplicate') else value)
        count += 1
    result = dict(cases=count, valid_table_cells=len(db.index), consulted_cells=len(refs),
                  tests=dict(tests), source=sha(SNAP), original=sha(PREP / 'records.lock.json'))
    print(result)
    return stamp(RUN / 'lookup/validation.json', dict(code=bind(CODE), result=result), create)


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--create', action='store_true')
    print(inspect(cli.parse_args().create))
