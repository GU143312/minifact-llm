"""Check the optional CLI against frozen results. This regression is not a new benchmark."""
from collections import Counter
from datetime import datetime

from . import check_claim as tool
from . import bulletin_plan, vintage
from .shared import T, F, U, inputs, require, key, read


def inspect(text, expected, published=None):
    row = tool.check(text, published)
    require(row['verdict'] == expected and row['reason'] != 'not_available', 'CLI verdict drift')
    if expected != U:
        require(row['source'] and row['checks'] and
                (expected == T) == all(item['ok'] for item in row['checks']), 'Missing provenance')
    for check in row['checks']:
        require(check['positions'] and all(text[p['start_idx']:p['end_idx']] == p['quote']
                                            for p in check['positions']), 'Untraceable excerpt')
        for cell in check['records']:
            require(cell['value'] is not None and (cell['address'] if published else
                    cell['jsonstat_index'] is not None), 'Missing pointer')
    return row['reason']


def replay():
    counts = {}
    def docs(phase):
        return {d['id']: d['text'] for d in inputs(phase)}

    text = docs('records_test')
    tally = Counter()
    for row in key('records_test')['rows']:
        tally[inspect(text[row['cases']['equal']['doc']], row['label'])] += 1
    counts['population'] = dict(tally)

    text = docs(bulletin_plan.PHASE)
    frozen = read(bulletin_plan.WORK / 'observations.json')
    tally = Counter()
    for row in sorted(key(bulletin_plan.PHASE)['rows'], key=lambda r: r['release']):
        date = bulletin_plan.publication(row['release']).isoformat()
        for v in ('original', 'changed', 'equivalent'):
            if v in row:
                code = row[v]
                tally[inspect(text[code], frozen[code]['B'], date)] += 1
    counts['monthly'] = dict(tally)

    text = docs(vintage.PHASE)
    tally = Counter()
    for row in sorted(key(vintage.PHASE)['rows'], key=lambda r: r['group']):
        when, claim = text[row['forward']].split('. ', 1)
        date = datetime.strptime(when.removeprefix(vintage.PREFIX), '%d %B %Y').date()
        tally[inspect(claim, row['truth'], date.isoformat())] += 1
    counts['vintages'] = dict(tally)
    require([sum(x.values()) for x in counts.values()] == [576, 600, 200], 'Incomplete regression')
    return counts


if __name__ == '__main__':
    print(replay())
