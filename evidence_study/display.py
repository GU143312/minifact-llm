"""Small, de-identified aggregate views for the offline report."""
from direct_study.common import read,require
from evidence_study.base import PUBLIC
from evidence_study.countercheck import inspect


def metrics(name):
    return read(PUBLIC/(name+'_metrics.json'))


def controls():
    results = []
    for r in read(PUBLIC/'countercheck_examples.json'):
        check = inspect(**r)
        results.append(dict(**r,**check))
    require([n for n,r in enumerate(results,1) if r['veto']]==[1,4,8],'Example drift')
    return results


def basic():
    raw = metrics('basis')['all']
    target = metrics('target')
    pool = metrics('pool')['groups']
    matched = target['matched']
    runs = {k:{m:r['correct_by_basis'] for m,r in raw[k]['methods'].items() if m in ('C','D')}
            for k in ('raw','full')}
    totals = {k:{'support':matched[k]['relations']['S'],
              'raw':matched[k]['coverage']['by_original']['S'],
              'full':matched[k]['coverage']['by_supplement']['S'],
              'n':matched[k]['n']} for k in ('rejected','correct')}
    missing = {k:{name:pool[k][name] for name in ('n','complete','screened_only','expanded','admissible_except_dedup')}
               for k in ('rejected','approved','main','extra')}
    consensus = metrics('unanimity')['history']
    return dict(proven=runs,basis={k:raw[k]['basis'] for k in runs},matched=totals,
                coverage=missing,joint=metrics('joint')['independent']['all']['all']['counts'],
                unanimous={k:consensus[k] for k in ('original','amended')},check_examples=controls())


def pieces():
    obj = metrics('piece')
    sets = {}
    for name in ('rejected_supported','approved_refuted','multi','combination','proper_subset'):
        category,sub = ('multi','combination') if name=='combination' else (name,'all')
        sets[name] = {m:obj['groups'][category][m][sub] for m in ('C','D')}
    for name in ('old_rejected','old_rejected_insufficient','old_approved','new_rejected','new_approved'):
        body = obj['panels'][name]
        sets[name] = {m:dict(n=x['n'],view={k:x[k] for k in ('raw','swap','empty')})
                      for m,x in body.items()}
    return sets


def references():
    block = metrics('reference')
    return {k:{v:item[v] for v in ('n','scored','observations','counts','rules')}
            for k,item in block.items() if k in ('regression','transformed')}


def revisions():
    block = metrics('revision')
    return dict(main=block['main'],gates=block['gates'],**block['panels'])


def added(preview=False):
    info = basic()
    info['ceilings'] = ceilings()
    info['rates'] = metrics('rates')
    default = metrics('default')
    info['default_read'] = {key:default[key] for key in ('history','main')}
    info['tasks'] = tasks()
    from evidence_study import caution
    info['safe_examples'] = [dict(**v,**caution.inspect(**v))
                             for v in read(PUBLIC/'caution_examples.json')]
    require(len(info['safe_examples'])==26,'Unexpected number of caution examples')
    if not preview or (PUBLIC/'caution_metrics.json').exists():
        data = metrics('caution')
        info['guard'] = dict(main=data['main'],**data['panels'])
    for key,select in (('piece',pieces),('reference',references),('revision',revisions)):
        if not preview or (PUBLIC/(key+'_metrics.json')).exists():
            info[key] = select()
    if not preview or (PUBLIC/'triage_metrics.json').exists():
        info['triage'] = metrics('triage')['groups']
    if not preview or (PUBLIC/'index_metrics.json').exists():
        block = metrics('index')['models']
        info['query_check'] = {
            m:{name:{'counts':part['counts'],'n':part['n'],'effects':part['differences']['OW']}
               for name,part in block[m]['groups'].items()
               if name in ('main','extra','rejected','approved','insufficient','no_drop')}
            for m in ('C','D')}
    return info

def ceilings():
    """Label-aware upper bound when all other cases must retain their decisions."""
    from direct_study.common import T,F,U
    rows = [r for r in read(PUBLIC/'news_cases.json') if r['panel']=='main']
    focus = {r['case']:r['point'] for r in read(PUBLIC/'reading_cases.json')}
    require(set(focus)=={r['case'] for r in rows} and len(focus)==len(rows)==400 and
            sum(r['truth']==T for r in rows)==200 and sum(r['truth']==F for r in rows)==200,
            'Need the intact balanced news frame')
    def within(point,method):
        group = [(r['truth'],r['results'][method]) for r in rows if focus[r['case']]==point]
        require(all(a in (T,F,U,None) for _,a in group),'Bad comparison label')
        return dict(n=len(group),lost=sum(y!=a for y,a in group),
                    strict=group.count((F,T)),missed=sum(y==F and a!=F for y,a in group),
                    fp=group.count((T,F)),true_abstain=group.count((T,U)),
                    false_abstain=group.count((F,U)))
    values = {m:{k:within(k,m) for k in 'NUYGQCELD'} for m in rows[0]['results']}
    totals = metrics('news')['sections']['main']['counts']
    for m,parts in values.items():
        baseline = totals[m]
        require(sum(p['n'] for p in parts.values())==400 and
                sum(p['lost'] for p in parts.values())==400-baseline['correct'] and
                all(sum(p[k] for p in parts.values())==baseline[k] for k in ('strict','missed','fp')),
                'Topic totals do not match original decisions')
    return values

def tasks():
    """Attach only general verification questions, never real passages or kit identifiers."""
    from direct_study.common import T,F,U
    lines = (PUBLIC/'NEXT_CHECKS.md').read_text(encoding='utf8').splitlines()
    read_rows = {r['case']:r for r in read(PUBLIC/'reading_cases.json')}
    all_rows = read(PUBLIC/'news_cases.json')
    extras = {r['case']:r for r in read(PUBLIC/'supplement_cases.json')}
    expected = {r['case'] for r in all_rows if r['panel']=='main' and r['truth']!=r['results']['C']
                and read_rows[r['case']]['point'] in ('N','U','Y')}
    seen = set()
    out = []
    letter = {T:'T',F:'F',U:'U'}
    for s in lines:
        if not (s.startswith('| ') and s[2:3] in '0123456789abcdef'):
            continue
        prefix,title,problem,action = [x.strip() for x in s.strip('|').split('|')]
        require(len(prefix)==6 and all([title,problem,action]),'Missing action note')
        matches = [r for r in all_rows if r['case'].startswith(prefix)]
        require(len(matches)==1,'Ambiguous task')
        x = matches[0]
        code = x['case']
        require(code in expected and code not in seen,'Invalid follow-up case')
        seen.add(code)
        c = read_rows[code]
        ext = extras[code]
        out.append(dict(id=prefix,title=title,problem=problem,action=action,focus=c['point'],before=c['before'],
                        after=c['after'],truth=letter[x['truth']],original=letter[x['results']['C']],
                        modified=letter[ext['outputs']['C']['full']],supplied=bool(ext['n'])))
    require(seen==expected and len(out)==36,'Incomplete follow-up questions')
    return out


if __name__=='__main__':
    import json
    print(json.dumps(ceilings(),indent=2))
