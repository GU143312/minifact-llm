"""Join measurements only after precommitted choices and answer-free predictions are fixed."""
import argparse
from collections import Counter
import re

from direct_study.boundary import bind, stamp
from . import compare, lookup, interpret, verifier, readback, stats
from .catalog import catalog
from .observe import LOGS
from .segments import load, WORK
from .select import choices, projections, decide
from .shared import T, F, U, RUN, LOG, OUT, PREP, require, order, read, sha, inputs, key, check

PANELS = ('news_test', 'news_reserve', 'claims_test', 'records_test', 'wording_test', 'legacy_check')


def clean_id(ident):
    return order('public', ident)[:16]


def base(phase):
    compare.execute(phase, 'verify')
    return {r['id']: dict(D=r['baseline'], C=r['experimental']) for r in read(LOG / phase / 'DC.json')}


def frozen(phase, docs):
    plan = choices()
    data = projections(phase, [plan['main']])[plan['main']]
    require(set(data) == set(docs), 'Wrong transfer coverage')
    return {k: row['label'] for k, row in data.items()}


def summaries(phase):
    plan = choices()
    settings = {v['model']: v for v in plan['selected']}
    data = projections(phase)
    conditions = dict(local=plan['main'], frozen='frozen', joint=plan['joint'],
                      plain=plan['plain'], matched_epoch=plan['twin'])
    dc = base(phase)
    items = {r['id']: r for r in inputs(phase)}
    segments = {r['id']: r for r in load(phase)}
    require(segments.keys() == dc.keys() == items.keys() and all(t.keys() == items.keys() for t in data.values()),
            'Wrong measurement IDs')
    answers = key(phase)
    paired = set(answers['pairs']) | set(answers['pairs'].values())
    out = []
    for item in answers['rows']:
        k = item['doc']
        main = {**dc[k], **{t: data[m][k]['label'] for t, m in conditions.items()}}
        local = {t: data[m][k]['peaks'] for t, m in conditions.items()}
        main['same_gate'] = decide(local['matched_epoch'], settings[plan['joint']])
        segment = segments[k]
        text = items[k]['text']
        require(all(0 <= left < right <= len(text) for peaks in local.values() for p in peaks
                    for left, right in [p['interval']]), 'Bad location interval')
        fractions = [(p['start']-2) / segment['size'] for p in segment['parts']]
        out.append(dict(id=clean_id(item['id']), group=clean_id(item['group']), article=clean_id(item['article']),
                        paired=item['id'] in paired, mate=clean_id(answers['pairs'][item['id']])
                        if item['id'] in answers['pairs'] else None, collection=item['collection'],
                        truth=item['label'], main=main, spans=item['spans'], number=bool(re.search(r'\d', text)),
                        overlap=bool(item['overlap']), local=local, tokens=segment['size'],
                        parts=len(segment['parts']), fraction=sum(fractions)/len(fractions)))
    return out


def natural_claims(phase):
    readback.complete()
    dc = base(phase)
    local = frozen(phase, dc)
    f = verifier.DIR / 'predictions.json'
    locked = read(verifier.DIR / 'predictions.lock.json')
    require(locked['data'] == sha(f) and locked['plan'] == sha(verifier.DIR / 'choice.json'), 'Different forecast')
    cases = {r['input']['doc']: r for r in read(f)}
    require(cases.keys() == dc.keys(), 'Unpaired claim results')
    notes = {v: read(readback.FOLDER / 'notes' / (k + '.json'))
             for k, v in read(readback.FOLDER / 'links.json').items()}
    result = []
    for r in key(phase)['rows']:
        def get(doc):
            candidate = cases[doc]
            y, x = candidate['outcome'], candidate['input']
            require(dc[doc] == {k: x[k] for k in ('D', 'C')}, 'Original D/C mismatch')
            return {**dc[doc], 'local': local[doc], **{m: y[m] for m in [*verifier.MODES, 'anchor']}}
        item = cases[r['doc']]
        keys = dict(id=clean_id(r['id']), truth=r['label'], group=r['group'], extra=r['extra'],
                    number=r['number'], media=r['media'], size=len(r['excerpt_ids']), main=get(r['doc']),
                    point=item['outcome']['cite'], reason=item['outcome']['reason'],
                    overlap=item['input']['lexical'])
        if not r['extra']:
            keys.update(changed=get(r['swap']), changed_overlap=cases[r['swap']]['input']['lexical'])
        if r['id'] in notes:
            keys['review'] = {k: v for k, v in notes[r['id']].items() if k != 'note'}
        result.append(keys)
    require(sum(bool(x.get('review')) for x in result) == 60, 'Lost masked cases')
    return result


def tables(phase):
    lookup.execute()
    dc = base(phase)
    local = frozen(phase, dc)
    data = {r['id']: r for r in read(lookup.DIR / 'predictions.json')}
    db = catalog()
    offsets = {r.offset: r.prose() for r in db.index.values()}
    require(data.keys() == dc.keys(), 'Wrong numeric cohorts')
    results = []
    for r in key(phase)['rows']:
        row = dict(id=r['id'], truth=r['label'], axis=r['axis'], group=r['group'],
                   country=r['country'], twin=r['twin'])
        for phase_name, alias in [('gap', 'gap'), ('equal', 'main'), ('append', 'append')]:
            sid = r['cases'][phase_name]['doc']
            v = data[sid]
            row[alias] = dict(**dc[sid], local=local[sid], ledger=v['same']['verdict'])
            if alias == 'gap':
                row.update(retrieved=v['search']['added'] == [offsets[r['target']]],
                           after_search=v['search']['verdict'])
        results.append(row)
    return results


def paraphrases(phase):
    interpret.translate()
    dc = base(phase)
    parsed = {r['id']: r for r in read(interpret.ROOT / 'answers.json')}
    original = {r['id']: r for r in tables('records_test')}
    require(dc.keys() == parsed.keys(), 'Missing paraphrase')
    identity = {r['id']: r['target'] for r in key('records_test')['rows']}
    valid = {r.offset: r.prose() for r in catalog().index.values()}
    docs = {d['id']: d for d in inputs(phase)}
    results = []
    for r in key(phase)['rows']:
        a = parsed[r['cases']['equal']]
        row = dict(id=r['id'], axis=r['axis'], group=r['group'], truth=r['label'], limited=r['limited'],
                   previous=original[r['parent']]['main'], action=a['choice'] == r['expected']['action'],
                   parsed=a['frame'] == r['expected'])
        for name, doc in r['cases'].items():
            v = parsed[doc]
            require(v['frame'] == a['frame'] and v['choice'] == a['choice'], 'Evidence reached parser')
            observed = {float(e['answer'].split(' | ')[4]) for e in docs[doc]['evidence']}
            raw = interpret.quantities(docs[doc]['text'], catalog().names)
            value_only = (T if float(raw['value']) in observed else F) if raw else U
            row['main' if name == 'equal' else 'gap'] = dict(**dc[doc], ledger=v['direct']['verdict'],
                               parsed=v['read']['verdict'], value_only=value_only)
            if name == 'gap':
                adds = v['queried']['added']
                row.update(restored=v['queried']['verdict'], lookups=len(adds),
                           misdirected=bool(adds) and adds != [valid[identity[r['parent']]]])
        results.append(row)
    return results


def old(phase):
    local = frozen(phase, {d['id'] for d in inputs(phase)})
    return [dict(id=r['id'], group=r['group'], truth=r['label'], panel=r['panel'],
                 main=dict(D=r['D'], C=r['C'], local=local[r['doc']])) for r in key(phase)['rows']]


def produce(phase, create=False):
    mapping = dict(news=summaries, claims=natural_claims, records=tables, wording=paraphrases, legacy=old)
    data = mapping[phase.split('_')[0]](phase)
    digest = check(OUT / 'decisions' / (phase + '.json'), data, create)
    scores = stats.report({phase: data})[phase]
    saved = check(OUT / 'metrics' / (phase + '.json'), scores, create)
    print(phase, len(data), digest, saved, flush=True)
    return scores


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('phase', choices=PANELS)
    cli.add_argument('--create', action='store_true')
    args = cli.parse_args()
    produce(args.phase, args.create)
