"""Export anonymous local research results. This module never uploads or opens a network socket."""
import math

from accuracy_study.statistics import change_flags
from direct_study.boundary import COHORT, FINAL, check_cohort
from direct_study.common import (BASE, REPORT, digest, inputs, object_sha, put, read,
                                 require, sha)
from direct_study.contest import calls, pick, target
from direct_study.features import Bank
from direct_study.finalize import RESULT, choice, evaluate, event_groups, key_for
from mechanism_study.history import table


def signed_change(y, d, p):
    a,b = change_flags(y,d),change_flags(y,p)
    return dict(zip(('correct_delta','strict_delta','missed_delta','fp_delta'),
                    [j-i for i,j in zip(a,b)]))


def export_ledger(lock, report):
    ledger = []
    for stage in FINAL:
        bank = Bank(stage, lock['required'])
        rows = inputs(stage)
        key = key_for(stage,rows)
        out = read(RESULT/(stage+'.predictions.json'))['rows']
        for panel in sorted({k['panel'] for k in key}):
            index = [i for i,k in enumerate(key) if k['panel']==panel]
            keys = [key[i] for i in index]
            groups = event_groups(keys) if panel.startswith('av') else list(range(len(index)))
            for i,k,group in zip(index,keys,groups):
                r = out[i]
                y,d,p = k['verdict'],r['D'],r['candidate']
                require(r['id'] == k['id'] == rows[i]['id'], 'Output IDs differ')
                field = k['split'] if panel=='liar' else k['taxonomy'] if panel=='quantemp' else ''
                dd = bank.values['D'][i]
                cost = bank.cost(calls(lock['plan']),[i])
                ledger.append(dict(panel=panel, stratum=field,
                                   case=digest('ledger/' + r['id'])[:16], cluster=group,
                                   truth=y, D=d or 'INVALID', candidate=p or 'INVALID',
                                   **signed_change(y,d,p), D_label_lp=dd['label_lp'], linear_score=r['score'],
                                   D_seconds=dd['seconds'], candidate_seconds=cost['seconds'],
                                   candidate_calls=cost['calls']))
    require(len(ledger)==960 and len({r['case'] for r in ledger})==960,'Duplicate or missing case')
    table(report/'pairs.csv',ledger)
    return ledger


def study_details(lock, report):
    history = []
    all_models = {}
    for family in (('base','larger') if lock['family']=='larger' else ('base',)):
        folder = BASE/'development'/family
        result = read(folder/'comparison.json')
        require(pick(result['table']) == result['winner'], 'Development reconstruction failed')
        history.append(dict(family=family, winner=result['winner'], qualified=result['qualified'],
                            point_targets=result['point_targets'], count=len(result['table']),
                            protocol_sha256=sha(folder/'protocol.json'), comparison_sha256=sha(folder/'comparison.json'),
                            registered=read(folder/'protocol.json')['utc'], completed=result['utc']))
        for name,info in result['table'].items():
            require(name not in all_models or all_models[name]==info, 'A prior development score changed')
            all_models[name] = info
    put(report/'development.json',dict(history=history,metrics=all_models))
    latest = BASE/'development'/lock['family']
    plans = read(latest/'fit.json')['registry']
    results = []
    for name,info in all_models.items():
        conditions = plans[name].get('decision',{})
        for panel,item in info.items():
            results.append(dict(method=name,panel=panel,selected=int(name==lock['winner']),
                                eligible=int(name in history[-1]['qualified']),
                                point_target=int(target(item,all_models['D'][panel])),
                                **item,accuracy=item['correct']/item['n'], readings='+'.join(calls(plans[name])),
                                policy=conditions.get('policy'), lower=conditions.get('lower'),
                                upper=conditions.get('upper')))
    table(report/'development.csv',results)


def run_summary(lock,report):
    selected = dict(method=lock['winner'],family=lock['family'],plan=lock['plan'],
                    reads=calls(lock['plan']),required_with_baseline=lock['required'],
                    coefficient_sha256=object_sha(lock['model']), parameters=len((lock['model'] or {}).get('beta',[])),
                    choice_sha256=sha(BASE/'choice.json'),utc=lock['utc'])
    put(report/'selection.json',selected)
    stages = {}
    for st in ('fit','dev',*FINAL):
        stages[st] = {}
        for f in sorted((BASE/st).glob('*/audit.json')):
            signal = f.parent.name
            record = read(f.parent/'records.json')
            items = list(record['cases'].values())
            info = read(f.parent/'session.json')
            reg = read(BASE/('baseline.json' if signal=='D' else signal+'.json'))
            require(sha(f.parent/'sealed.json') == read(f)['sealed'] and read(f)['replayed'],
                    'Unreplayed reader signal')
            h = dict(n=len(items),book_sha256=sha(f.parent/'records.json'),audit_sha256=sha(f),
                     registration_sha256=info['registration'],revision=info['execution']['actual_revision'],
                     precision=info['execution']['actual_dtype'],packages={k:reg['packages'][k] for k in
                     ('torch','transformers')}, controls=len(record['controls']), registered=reg['utc'],
                     sealed=read(f.parent/'sealed.json')['utc'])
            if signal == 'D':
                raw = [x['readings']['D'] for x in items]
                h.update(invalid=sum(x['verdict'] is None for x in raw),calls=len(raw))
            else:
                raw = items
                h.update(calls=sum(x.get('calls',1) for x in raw),deferred=sum(x.get('deferred',0)for x in raw))
            h.update(seconds=math.fsum(x['seconds'] for x in raw),peak_bytes=max(x['peak_bytes'] for x in raw))
            stages[st][signal] = h
    put(report/'runs.json',dict(cohort=COHORT, stages=stages,
        predictions_sha256=sha(RESULT/'predictions.lock.json'), predictions_saved=read(RESULT/'predictions.lock.json')['utc'],
        scored=read(RESULT/'comparison.json')['utc'], comparison_sha256=sha(RESULT/'comparison.json')))


def export(report=REPORT):
    report.mkdir(parents=True, exist_ok=True)
    put(report/'cohort.json',check_cohort())
    lock = choice()
    result = evaluate()
    data = read(RESULT/'comparison.json')
    require(data['winner']==lock['winner'] and data['panels']==result['panels'], 'Result drift')
    put(report/'results.json',data)
    study_details(lock,report)
    run_summary(lock,report)
    export_ledger(lock,report)
    put(report/'diagnostics.json',read(BASE/'development/diagnostics.json'))
    print('Research export ready. No upstream text, user identity or answer files copied.')


if __name__=='__main__':
    export()
