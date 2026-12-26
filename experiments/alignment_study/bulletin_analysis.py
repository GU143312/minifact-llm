"""Release-level numerical comparison. Anonymous outputs have no sentences, table values or prompts."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import stamp, bind
from . import bulletin_audit as audit, bulletin_plan as plan, bulletin_reader as reader, stats
from .bulletin_plan import WORK, PHASE
from .diagnose import minimum
from .shared import T, F, U, PREP, OUT, require, inputs, key, read, sha, check

FILES = ['alignment_study/bulletin_analysis.py', 'alignment_study/bulletin_audit.py',
         'alignment_study/diagnose.py', 'alignment_study/stats.py', 'direct_study/metrics.py']
RESULT = OUT/'decisions/bulletin_test.json'
METRICS = OUT/'metrics/bulletin_test.json'
INDEX = OUT/'bulletins.json'
METHODS = ('D','C','B','route','first','presence')


def predict(create=False):
    check_source = plan.register()
    require(read(PREP/'bulletin.lock.json')['register'] == check_source, 'Unregistered reader')
    checked = audit.verify()
    observations = {d['id']:reader.evaluate(d) for d in inputs(PHASE)}
    return stamp(WORK/'predictions.lock.json',dict(programs=bind(FILES), selection=check_source,
                 freeze=sha(PREP/'bulletin.lock.json'), audit=checked, n=len(observations),
                 readings=check(WORK/'observations.json',observations,create)),create)


def summarize(out, dc):
    main = dict(**dc, **{m:out[m] for m in ['B','first','presence']})
    main['route'] = main['B'] if out['parsed'] else main['D']
    return main


def point(out, edits, length):
    positions = set()
    for check_result in out['checks']:
        if check_result['ok'] is False:
            for a,b in check_result['positions']:
                require(0 <= a < b <= length, 'Bad reading index')
                positions.add((a,b))
    marked = [sorted(u) for u in sorted(positions)]
    spans = [q['revised'] for q in edits]
    return dict(length=length, positions=marked, changed=spans)


def location(case):
    item = case['point']
    changed = item['changed']
    marks = item['positions']
    def covered(intervals):
        return set().union(*(set(range(a,b)) for a,b in intervals))
    require(changed and all(0 <= a < b <= item['length'] for a,b in changed+marks),
            'Invalid intervention location')
    flagged = covered(marks)
    edited = covered(changed)
    return dict(hit=bool(flagged & edited), all_changed=edited <= flagged,
                fraction=len(flagged)/item['length'])


def assemble():
    from .outcomes import base
    predict()
    dc = base(PHASE)
    raw = read(WORK/'observations.json')
    data = {d['id']:d for d in inputs(PHASE)}
    require(raw.keys() == dc.keys() == data.keys(), 'Different release packets')
    out = []
    for r in key(PHASE)['rows']:
        new = {k:r[k] for k in ('group','quarter','id','edit','kind','topic')}
        for view in ('original','changed','incomplete','changed_gap','equivalent'):
            if view not in r:
                continue
            k = r[view]
            item = raw[k]
            new[view] = summarize(item, dc[k])
            new[view+'_parsed'] = item['parsed']
            new[view+'_tests'] = len(item['checks'])
        doc = data[r['changed']]
        bundle = '\n'.join(e['answer'] for e in doc['evidence'])
        import re
        elements = re.findall(r'[a-z]+|\d+(?:\.\d+)?',bundle.casefold())
        # Exact changed surface tokens (including dates/groups), before unit conversion.
        changed_terms = [w for s in r['positions'] for w in re.findall(
            r'[a-z]+|\d+(?:\.\d+)?',doc['text'][slice(*s['revised'])].casefold())]
        new['visible'] = bool(changed_terms) and set(changed_terms) <= set(elements)
        new['point'] = point(raw[r['changed']],r['positions'],len(doc['text']))
        out.append(new)
    return out


def flatten(cases):
    return [dict(id=r['id']+'-'+v,truth=y,group=r['group'],quarter=r['quarter'],
                 main=r[v],gap=r[missing],parsed=r[v+'_parsed'])
            for r in cases for v,missing,y in (('original','incomplete',T),('changed','changed_gap',F))]


def paired(cases,m):
    def complete(r):
        return r['original'][m] == T and r['changed'][m] == F
    def gap(r):
        return r['incomplete'][m] == r['changed_gap'][m] == U
    return dict(n=len(cases), both=sum(complete(x) for x in cases), gap_both=sum(gap(x) for x in cases),
                all_four=sum(complete(x) and gap(x) for x in cases),
                same=sum(x['original'][m] == x['changed'][m] for x in cases))


def section(cases):
    rows = flatten(cases)
    return dict(n=len(cases), parsed=sum(r['parsed'] for r in rows),
                metrics=stats.distributions(rows,METHODS),
                pairs={m:paired(cases,m) for m in METHODS})


def sizes(cases):
    return {m:stats.table([T]*len(cases), [r['equivalent'][m] for r in cases]) for m in METHODS}


def report(cases):
    require(len(cases) == len({r['id'] for r in cases}) == 275 and
            set(Counter(r['group'] for r in cases).values()) == {11}, 'Monthly panel drift')
    for r in cases:
        require(('equivalent' in r) == (r['kind'] == 'count'), 'Missing unit rewording')
        for k in ('original', 'changed', 'incomplete', 'changed_gap', 'equivalent'):
            if k not in r:
                continue
            v = r[k]
            require(set(v) == set(METHODS) and set(v.values()) <= set(stats.VOTE) and
                    r[k+'_parsed'] == (r[k+'_tests'] > 0) and
                    v['route'] == (v['B'] if r[k+'_parsed'] else v['D']) and
                    (r[k+'_parsed'] or v['B'] == v['first'] == v['presence'] == U), 'Invalid prediction')
        require(r['original_parsed']==r['incomplete_parsed'] and r['changed_parsed']==r['changed_gap_parsed']
                and (r['changed']['B'] == F) == bool(r['point']['positions']), 'Unjustified decision')
    rows = flatten(cases)
    overall = stats.cohort(rows,METHODS,'B',sponsor='quarter')
    gaps = {m:stats.table([U]*len(rows),[r['gap'][m] for r in rows]) for m in METHODS}
    pairs = {m:paired(cases,m) for m in METHODS}
    shots = [location(c) for c in cases]
    pts = dict(any_change=sum(a['hit'] for a in shots), full_change=sum(a['all_changed'] for a in shots),
               n=len(shots), refuted=overall['counts']['B']['false_hit'],
               marked_fraction=stats.fraction(sum(a['fraction'] for a in shots),overall['counts']['B']['false_hit']))
    ablation = {k:{str(kind):section([r for r in cases if r[k]==kind])
                    for kind in sorted({x[k] for x in cases})} for k in ('kind','edit','visible','topic')}
    parsed = {str(k):stats.distributions([r for r in rows if r['parsed']==k], METHODS)
              for k in (True,False)}
    conversions = [r for r in cases if 'equivalent' in r]
    alternate = dict(original=stats.distributions([dict(truth=T,main=c['original']) for c in conversions],METHODS),
                     rewrite=sizes(conversions), both={m:sum(r['original'][m]==r['equivalent'][m]==T
                     for r in conversions) for m in METHODS})
    no_parse = Counter(r['topic'] for r in cases if not (r['original_parsed'] and r['changed_parsed']))
    short = {m:minimum(v,overall['counts']['D']) for m,v in overall['counts'].items()}
    accept = dict(pair_gap90=pairs['B']['gap_both']*10>=9*len(cases),
                  all_four90=pairs['B']['all_four']*10>=9*len(cases),
                  original=overall['vs_D']['B']['all_numerical'])
    return dict(main=overall,quarters=len({r['quarter'] for r in cases}), pairs=pairs,gap=gaps,
                parsed=parsed,unread_pairs=dict(no_parse), edits=ablation, conversion=alternate, positions=pts,
                shortfall=short, checks=accept)


def publish(create=False):
    cases = assemble()
    stamp_data = read(WORK/'predictions.lock.json')
    meta = read(WORK/'selection.json')
    index = dict(source=meta['chain'], locked=meta['utc'], verify=stamp_data['audit'], scored=stamp_data['utc'],
                 seal=sha(WORK/'predictions.lock.json'))
    return dict(index=check(INDEX,index,create), rows=check(RESULT,cases,create),
                metrics=check(METRICS,report(cases),create))


def verify():
    m = read(INDEX)
    require(len(m['source']) == 27 and sum(not a['development'] for a in m['source']) == 25
            and m['locked'] < m['scored'] and m['verify']['inputs'] == 1150, 'Invalid bulletin inventory')
    require(report(read(RESULT)) == read(METRICS),'Release replay changed')


if __name__ == '__main__':
    cli = ArgumentParser()
    cli.add_argument('action',choices=['predict','publish'])
    cli.add_argument('--create',action='store_true')
    opt = cli.parse_args()
    print((predict if opt.action=='predict' else publish)(opt.create))
