"""Ablate wording coverage and year binding. Keep the new material separate from replays."""
from argparse import ArgumentParser
from collections import Counter, defaultdict

from . import stats
from .shared import T, F, U, OUT, read, require, check

DEST = OUT/'decisions/coverage.json'
RESULT = OUT/'metrics/coverage.json'
READERS = ('split','unchecked','scope','direction','both','rules')
METHODS = ('D','C',*READERS)
VALID = set('ABCDEFGHIJKLX')


def assemble(name, answers, prior=None):
    from . import ledger, outcomes, coverage
    from .catalog import catalog
    from .shared import inputs, key, object_sha
    book = catalog()
    docs = {d['id']:d for d in inputs(name)}
    votes = outcomes.base(name)
    previous = {r['id']:r for r in prior} if prior else {}
    rows = []
    for row in key(name)['rows']:
        item = docs[row['cases']['equal']]
        text = item['text']
        entry = answers[object_sha(text)]
        if prior:
            entry = coverage.resolve(text,entry,book.names)
        expected = row['expected']
        family = row.get('family', 'narrow' if row['label']==U else 'plain')
        pair = previous[row['id']]['pair'] if prior else row['group']
        record = dict(id=row['id'], group=row['group'], pair=pair, family=family,
                      style=row.get('style'), truth=row['label'], wanted=expected['action'],
                      choice={m:entry[m]['choice'] for m in READERS},
                      exact={m:entry[m]['decoded'][1]==expected for m in READERS})
        for mode,ident in row['cases'].items():
            require(docs[ident]['text']==text,'Input changed across evidence conditions')
            refs = [ref['answer'] for ref in docs[ident]['evidence']]
            output = dict(votes[ident])
            for m in READERS:
                statement = entry[m]['decoded'][0]
                output[m] = U if statement is None else ledger.verify(statement,refs,book.names)['verdict']
            record['main' if mode=='equal' else 'gap'] = output
        rows.append(record)
    return rows


def cases(data, method):
    groups = defaultdict(list)
    for z in data:
        groups[z['pair']].append(z)
    def correct(z):
        return z['main'][method]==z['truth']
    def precise(z):
        return z['choice'][method]=='X' if z['truth']==U else z['exact'][method]
    def summarise(part):
        values = stats.summarize(part,method)
        if method in READERS:
            values.update(exact=sum(map(precise,part)),
                          accidental=sum(correct(z) and not precise(z) for z in part),
                          passed_wrong=sum(not correct(z) and z['main'][method]==T for z in part))
        return values
    report = {k:summarise([z for z in data if z['family']==k]) for k in sorted({z['family'] for z in data})}
    regular = [z for z in data if z['family']=='plain']
    report['gap'] = stats.table([U]*len(regular),[z['gap'][method] for z in regular])
    counters = Counter()
    for rows in groups.values():
        plain = [z for z in rows if z['family']=='plain']
        basic = [z for z in rows if z['family'] in ('plain','narrow')]
        counters['two'] += all(map(correct,plain))
        five = all(map(correct,basic)) and all(z['gap'][method]==U for z in plain)
        complete = five and all(map(correct,rows))
        counters['five'] += five
        if method in READERS:
            counters['five_exact'] += five and all(map(precise,basic))
        if len(rows)==6:
            counters['eight'] += complete
            if method in READERS:
                counters['eight_exact'] += complete and all(map(precise,rows))
    return dict(**report,groups=len(groups), **counters)


def validate(data, origin):
    fresh = origin=='fresh'
    n = {'fresh':84,'slots':144,'wording':288}[origin]
    expected = Counter([('plain',T),('plain',F),('narrow',U)])
    if fresh:
        expected.update([('whole',T),('rewrite',T),('rewrite',F)])
    groups = defaultdict(list)
    require(len(data)==len({x['id'] for x in data})==n*sum(expected.values()), 'Missing statement')
    for row in data:
        groups[row['pair']].append(row)
        require((row['truth']==U)==(row['wanted']=='X') and row['wanted'] in VALID
                and ('gap' in row)==(row['family']=='plain') and
                (not fresh or type(row['style']) is int and 0<=row['style']<=6), 'Wrong condition')
        for k in ('main','gap') if 'gap' in row else ('main',):
            require(set(row[k])==set(METHODS) and set(row[k].values())<={T,F,U,None}, 'Unknown judgment')
            for m in READERS:
                op = row['choice'][m]
                require(op in VALID and (op!='X' or row[k][m]==U) and
                        (not row['exact'][m] or row['wanted']==op!='X'), 'Inconsistent operation')
        choices = row['choice']
        require(set(choices)==set(row['exact'])==set(READERS) and
                all(type(x) is bool for x in row['exact'].values()), 'Bad field audit')
        code,raw = choices['rules'],choices['unchecked']
        same = code==raw or any(code in options and raw in options for options in ('IJ','KL'))
        require(choices['both']==(code if same else 'X') and choices['scope']==(raw if same else 'X'),
                'Unregistered substitution')
        for a in READERS:
            for b in READERS:
                if a!=b and choices[a]==choices[b]:
                    require(row['exact'][a]==row['exact'][b] and row['main'][a]==row['main'][b] and
                            ('gap' not in row or row['gap'][a]==row['gap'][b]), 'Equal operations disagree')
    require(len(groups)==n and len({r['group'] for r in data})==(84 if fresh else 144), 'Bad grouping')
    for group in groups.values():
        require(Counter((r['family'],r['truth']) for r in group)==expected
                and len({(r['style'],r['group']) for r in group})==1,'Missing paired condition')
        if fresh:
            for truth in (T,F):
                require(len({r['wanted'] for r in group if r['truth']==truth})==1,'Changed meaning')
    if fresh:
        for j in range(7):
            require(Counter(r['wanted'] for r in data if r['style']==j and r['family']=='plain'
                            and r['truth']==T)==Counter('ABCDEFGHIJKL'), 'Incorrect style or action sizes')
    return n


def report(data, origin):
    n = validate(data,origin)
    by = {m:cases(data,m) for m in METHODS}
    test = by['both']
    trials = {}
    checks = dict(gap=10*test['gap']['retained']>=9*2*n, narrow=10*test['narrow']['retained']>=9*n,
                  five=10*test['five']>=9*n)
    for family in ('plain','rewrite') if origin=='fresh' else ('plain',):
        part = [z for z in data if z['family']==family]
        metric = stats.cohort(part,METHODS,'both')
        checks[family] = metric['vs_D']['both']['all_numerical']
        shifts = stats.effects(part,'both',ref='split')
        trials[family] = dict(metrics=metric,vs_split=shifts)
    result = dict(groups=n,details=by,trials=trials)
    if origin=='fresh':
        checks.update(whole=10*test['whole']['true_hit']>=9*n,eight=10*test['eight']>=9*n)
        result['by_style'] = {str(j):{m:cases([z for z in data if z['style']==j],m)
                                      for m in ('split','both','rules')} for j in range(7)}
    return dict(**result,checks=checks,passes=all(checks.values()))


def verify(create=False):
    data = read(DEST)
    old = read(OUT/'decisions/slots_test.json')
    require(data.keys()=={'wording','slots','fresh'}, 'Missing comparison')
    for name, field in [('wording','replay'),('slots','new')]:
        original = {r['id']:r for r in old[field]}
        require({x['id'] for x in data[name]}==original.keys(), 'Old IDs changed')
        for row in data[name]:
            prev = original[row['id']]
            require(all(row[k]==prev[k] for k in ('group','truth','pair','wanted')) and
                    all(all(row[k][m]==prev[k][m] for k in ('main','choice','exact')+
                         (('gap',) if 'gap' in row else ())) for m in ('split','unchecked'))
                    and all(row[k][m]==prev[k][m] for k in ('main','gap') if k in row for m in ('D','C')),
                    'Could not reproduce previous results')
    return check(RESULT,{name:report(rows,name) for name,rows in data.items()},create)


def publish(create=False):
    from . import coverage_run,slot_run
    slot_run.forecast()
    coverage_run.forecast()
    old = read(OUT/'decisions/slots_test.json')
    answers = read(slot_run.DIR/'predictions.json')
    data = {'slots':assemble('slots_test',answers,old['new']),
            'wording':assemble('wording_test',answers,old['replay']),
            'fresh':assemble('coverage_test',read(coverage_run.AREA/'answers.json'))}
    digest = check(DEST,data,create)
    return digest,verify(create)


if __name__=='__main__':
    cli = ArgumentParser()
    cli.add_argument('--create',action='store_true')
    print(publish(cli.parse_args().create))
