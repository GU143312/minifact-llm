"""Post-registration challenge to the narrow wording of the original numeric templates."""
import argparse
from collections import Counter
import re

from direct_study.boundary import bind, stamp
from .catalog import catalog, KINDS
from .shared import PREP, T, F, U, key, inputs, seal_inputs, order, sha, packet, require

CODE = ['alignment_study/' + x + '.py' for x in ['shared', 'wording', 'catalog']] + [
    'docs/ALIGNMENT_WORDING.md']
DIGITS = re.compile(r'(?<![\w.])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?!\w)')


def render(row, doc, needed, restricted=False):
    x = needed[0]
    birth = 'BIRTH' in x.series
    type_word = 'live births' if birth else 'deaths'
    topic = 'live births to first-time mothers' if birth else 'deaths in hospital'
    what = topic if restricted else type_word
    reverse = int(order('rewrite', row['group'], row['twin'])[:4], 16) % 2
    digits = DIGITS.findall(doc['text'])
    yy = [str(z.year) for z in needed]
    for y in yy:
        digits.remove(y)
    amount = digits[0]
    num = amount.replace(',', '')
    if len(needed) == 2:
        require(len(digits) == 1 and ('more' in doc['text']) != ('fewer' in doc['text']), 'Bad delta')
        high = 'more' in doc['text']
        if reverse:
            pre = 'higher' if high else 'lower'
            source = (f'Compared with {yy[1]}, the {yy[0]} count for {what} in {x.name} was {amount} {pre}.')
            dates = [yy[1], yy[0]]
            first_high = not high
        else:
            diff = 'exceeded' if high else 'fell short of'
            source = (f"The {yy[0]} total for {what} in {x.name} {diff} the {yy[1]} total by {amount}.")
            dates = list(yy)
            first_high = high
        op = ('I' if first_high else 'J') if birth else ('K' if first_high else 'L')
    elif x.series in ('LBIRTH', 'DEATH'):
        require(len(digits) == 1, 'Bad count')
        source = (f'The tally of {what} for {x.name} came to {amount} in {x.year}.' if reverse else
                  f'According to the {x.year} figures, {amount} {what} were registered in {x.name}.')
        dates = list(yy)
        op = 'A' if birth else 'B'
    else:
        require(len(digits) == 2, 'Bad rate')
        base = int(digits[1].replace(',', ''))
        group = {100: 'hundred', 1000: 'thousand', 10000: 'ten thousand'}[base]
        if reverse and base != 10000:
            unit = '%' if base == 100 else '‰'
            source = (f'The number of {what} in {x.name} in {x.year} was {amount}{unit} '
                      f'of its annual average population.')
        else:
            source = (f'For every {group} people in the average population of {x.name}, the table '
                      f'shows {amount} {what} in {x.year}.')
        dates = list(yy)
        op = {100: 'EF', 1000: 'CD', 10000: 'GH'}[base][0 if birth else 1]
    require(len(DIGITS.findall(source)) == len(dates) + 1, 'Extra quantities')
    return source, dict(action='X' if restricted else op, value=num, years=dates, area=x.area)


def create_cases():
    by = {d['id']: d for d in inputs('records_test')}
    offsets = {r.offset: r for r in catalog().index.values()}
    documents = {}
    rows = []
    for entry in key('records_test')['rows']:
        complete = by[entry['cases']['equal']['doc']]
        needs = [offsets[n] for n in entry['required']]
        for restrictive in [False, True] if entry['label'] == T else [False]:
            text, expected = render(entry, complete, needs, restrictive)
            links = {}
            for role in ['equal'] if restrictive else ['equal', 'gap']:
                parent = entry['cases'][role]['doc']
                doc = packet(text, [e['answer'] for e in by[parent]['evidence']])
                require(doc['id'] not in documents, 'Duplicate rewording')
                documents[doc['id']] = doc
                links[role] = doc['id']
            rows.append(dict(parent=entry['id'], id=order('reword', text)[:16], group=entry['group'],
                             axis=entry['axis'], label=U if restrictive else entry['label'],
                             limited=restrictive, cases=links, expected=expected))
    require(len(documents) == 1440 and len(set(x['id'] for x in rows)) == 864, 'Wording grid mismatch')
    return [documents[z] for z in sorted(documents)], sorted(rows, key=lambda z: z['id'])


def make(create=False):
    docs, rows = create_cases()
    print('claims', len(rows), 'inputs', len(docs), Counter(r['expected']['action'] for r in rows))
    stage = seal_inputs('wording_test', docs, dict(rows=rows), create)
    return stamp(PREP / 'wording.lock.json', dict(parent=sha(PREP / 'records.lock.json'),
                 sources=bind(CODE), stages={'wording_test': stage}), create)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--create', action='store_true')
    print(make(p.parse_args().create))
