"""When wording and statistical month are held fixed, can answers follow a changed edition?"""
from argparse import ArgumentParser
from collections import defaultdict

from . import stats, vintage_reader
from .vintage import BASE, PHASE, VIEWS, EDITIONS
from .shared import T, F, U, OUT, check, read, key, require, inputs

METHODS = ('D', 'C', *vintage_reader.RULES)
RESULT = OUT/'decisions/vintage_test.json'
METRICS = OUT/'metrics/vintage_test.json'


def assemble():
    from .outcomes import base
    vintage_reader.observe()
    rules = read(BASE/'predictions.json')
    dc = base(PHASE)
    docs = {r['id']:r for r in inputs(PHASE)}
    require(rules.keys() == docs.keys() == dc.keys(), 'Different release documents')
    out = []
    for r in key(PHASE)['rows']:
        row = {k:v for k,v in r.items() if k not in VIEWS}
        a,b,c = (docs[r[view]] for view in VIEWS)
        require(a['text']==b['text']==c['text'] and a['evidence']==list(reversed(b['evidence']))
                and c['evidence']==[a['evidence'][1-EDITIONS.index(r['requested'])]],
                'Not a matched intervention')
        for view in VIEWS:
            row[view] = dict(**rules[r[view]], **dc[r[view]])
        out.append(row)
    return out


def results(rows, method):
    originals = defaultdict(list)
    same_value = defaultdict(list)
    same_edition = defaultdict(list)
    for row in rows:
        originals[row['original']].append(row)
        same_value[row['original'],row['content']].append(row)
        same_edition[row['original'],row['requested']].append(row)
    def good(r,view):
        return r[view][method] == (U if view == 'missing' else r['truth'])
    def all_good(group, views):
        return all(good(r,v) for r in group for v in views)
    ordered = dict()
    for view in ('forward','reverse'):
        ordered[view] = dict(asked_dates=sum(all_good(g,[view]) for g in same_value.values()),
                             switched=sum({r[view][method] for r in g} == {T,F} for g in same_value.values()),
                             both_values=sum(all_good(g,[view]) for g in same_edition.values()),
                             entire=sum(all_good(g,[view]) for g in originals.values()),
                             early=stats.summarize([r for r in rows if r['requested']=='early'], method, view),
                             late=stats.summarize([r for r in rows if r['requested']=='late'], method, view))
    return dict(originals=len(originals), orders=ordered, switches=len(same_value), questions=len(rows),
                order_changed=sum(r['forward'][method]!=r['reverse'][method] for r in rows),
                both_orders=sum(all_good([r],VIEWS[:2]) for r in rows),
                both_dates_orders=sum(all_good(g,VIEWS[:2]) for g in same_value.values()),
                all_eight=sum(all_good(g,VIEWS[:2]) for g in originals.values()),
                all_twelve=sum(all_good(g,VIEWS) for g in originals.values()),
                missing=stats.table([U]*len(rows),[r['missing'][method] for r in rows]))


def report(rows):
    groups = defaultdict(list)
    require(len(rows)==len({r['id'] for r in rows})==200 and sum(r['changed_area'] for r in rows)==8
            and len({r['group'] for r in rows})==25, 'Missing release group')
    for r in rows:
        groups[r['original']].append(r)
        require(r['truth']==(T if r['requested']==r['content'] else F) and
                all(set(r[v])==set(METHODS) and set(r[v].values())<=set(stats.VOTE) for v in VIEWS),
                'Wrong version verdict')
    require(len(groups)==50 and all(len(g)==4 and len({r['group'] for r in g})==1 and
                {(r['requested'],r['content']) for r in g}=={(x,y) for x in EDITIONS for y in EDITIONS}
                for g in groups.values()),'Incomplete edition crossing')
    masks = {k: [r for r in rows if r['changed_area']==v] for k,v in
             [('same_composition',False),('different_composition',True)]}
    masks.update({f:[r for r in rows if r['field']==f] for f in sorted({r['field'] for r in rows})})
    return dict(paired={v:stats.cohort(rows,METHODS,'V',view=v) for v in VIEWS[:2]},
                behavior={m:results(rows,m) for m in METHODS},
                strata={k:{v:stats.distributions(group,METHODS,view=v) for v in VIEWS[:2]}
                        for k,group in masks.items()})


def publish(create=False):
    rows = assemble()
    return dict(decisions=check(RESULT,rows,create), metrics=check(METRICS,report(rows),create))


def verify():
    require(report(read(RESULT))==read(METRICS), 'Edition analysis drift')


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(publish(cli.parse_args().create))
