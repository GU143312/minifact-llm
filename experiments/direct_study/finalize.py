"""Commit predictions for *both* final panels before accessing either answer key."""
import argparse
from collections import Counter
import csv
import os
for key in ('OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS'):
    os.environ[key] = '1'

from accuracy_study.statistics import clusters
from direct_study.boundary import COHORT, FINAL, access, check_cohort, stamp
from direct_study.common import BASE, DATA, F, ROOT, T, U, inputs, object_sha, put, read, require, sha
from direct_study.contest import calls, infer, pick
from direct_study.features import Bank
from direct_study.learner import predict
from direct_study.metrics import compare, subgroup_summary
from direct_study.readings import prompt

RESULT = BASE/'final'
KEY_ORDER = ('av', 'liar', 'av_risk', 'quantemp')


def choice():
    lock = read(BASE/'choice.json')
    for stage in FINAL:
        access(stage, 'D')
    comparison = read(BASE/'development'/lock['family']/'comparison.json')
    require(pick(comparison['table']) == comparison['winner'] == lock['winner'] and lock['winner'],
            'Winner was not selected on development')
    fitted = read(BASE/'development'/lock['family']/'fit.json')
    plan = fitted['registry'][lock['winner']]
    require(plan == lock['plan'] and fitted['models'].get(plan.get('estimator')) == lock['model']
            and lock['required'] == list(dict.fromkeys(['D', *calls(plan)]))
            and lock['cohort'] == COHORT, 'Selection substitution')
    return lock


def form(stage, lock):
    plan = lock['plan']
    hidden = plan.get('recipe',{}).get('hidden',[])
    bank = Bank(stage,lock['required'],hidden)
    if 'direct' in plan:
        value = [None]*len(bank.ids)
    else:
        value = predict(bank.blocks(plan['recipe']),lock['model']).tolist()
    trial = infer(bank,plan,lock['model'],value)
    rows = [dict(id=sid, D=d, candidate=v, score=z) for sid,d,v,z in
            zip(bank.ids,bank.verdicts('D'),trial,value)]
    require(len(rows) == len(bank.ids) and all(r['candidate'] in (T,F,U,None) for r in rows),
            'Invalid final verdict')
    return dict(choice_sha256=sha(BASE/'choice.json'),stage=stage, audits=bank.hashes,
                winner=lock['winner'], rows=rows), bank


def commit(create=False):
    lock = choice()
    hashes, banks = {}, {}
    for stage in FINAL:
        result, banks[stage] = form(stage,lock)
        path = RESULT/(stage+'.predictions.json')
        if create:
            put(path,result)
        require(read(path) == result, 'Post-commit prediction drift')
        hashes[stage] = sha(path)
    stamp(RESULT/'predictions.lock.json',dict(predictions=hashes,choice=sha(BASE/'choice.json')),create)
    return banks


def key_for(stage, rows, directory=DATA, folder=RESULT):
    require(stage in FINAL,'Not a holdout stage')
    seal = read(folder/'predictions.lock.json')
    require(set(seal['predictions']) == set(FINAL) and seal['choice'] == sha(BASE/'choice.json')
            and all(sha(folder/(s+'.predictions.json')) == seal['predictions'][s] for s in FINAL),
            'All predictions must be finalized before opening either key')
    meta = read(directory/'manifest.json')['stages'][stage]
    file = directory/(stage+'.answers.json')
    require(sha(file) == meta['answers'], 'Answer bytes changed')
    key = read(file)
    by = {r['id']:r for r in key}
    require(len(rows) == len(key) == len(by) == meta['n'] and
            object_sha([r['id'] for r in rows]) == meta['order'] and
            all(by[r['id']]['input_sha256'] == object_sha(r) for r in rows), 'Answer input mismatch')
    require(set(x['panel'] for x in key) == set(meta['strata'])
            and all(Counter(x['verdict'] for x in key if x['panel']==p) == c
                    for p,c in meta['strata'].items()), 'Changed study strata')
    return [by[r['id']] for r in rows]


def event_groups(keys):
    from direct_study.cohorts import upstream
    from scripts.build_improvement_data import evidence_projection
    sources = upstream()
    rows = []
    for k in keys:
        _,s,i = k['source_code'].split('/')
        record = sources[s][int(i)]
        require(object_sha(record) == k['raw_sha256'], 'AVeriTeC source join')
        rows.append(dict(evidence=evidence_projection(record)))
    return clusters(rows)


def bridge_check(packets, keys, d):
    path = ROOT/'reports/accuracy_20261214/calls.csv'
    with path.open(encoding='utf-8-sig') as f:
        old = {r['id']:r for r in csv.DictReader(f) if r['stage']=='history' and r['reading']=='D'}
    require(len(old) == len(keys) == len(d) == 200, 'Prior D count drift')
    same, same_d = 0, 0
    for row,k,v in zip(packets,keys,d):
        r = old[k['old_id']]
        same += int(r['messages_sha256'] == object_sha(prompt(row,'Q4')))
        same_d += int(r['verdict'] == v)
    require(same == len(old), 'Historical projected prompts changed')
    return dict(matches=same, identical_verdict=same_d, prior_sha256=sha(path))


def evaluate():
    banks = commit(False)
    lock = choice()
    plan = lock['plan']
    protected = plan.get('decision',{}).get('policy') == 'only_false'
    data = {}
    for stage in FINAL:
        packets = inputs(stage)
        key = key_for(stage, packets)
        entries = read(RESULT/(stage+'.predictions.json'))['rows']
        require([x['id'] for x in key] == [x['id'] for x in entries], 'Wrong prediction order')
        for panel in KEY_ORDER:
            ix = [i for i,k in enumerate(key) if k['panel']==panel]
            if not ix:
                continue
            keys = [key[i] for i in ix]
            d, c = [[entries[i][name] for i in ix] for name in ('D','candidate')]
            truth = [k['verdict'] for k in keys]
            groups = event_groups(keys) if panel in ('av','av_risk') else list(range(len(ix)))
            value = compare(truth,d,c,groups,only_false=protected)
            value['costs'] = dict(D=banks[stage].cost(['D'],ix), candidate=banks[stage].cost(calls(plan),ix))
            if panel == 'av':
                value['bridge'] = bridge_check([packets[i] for i in ix],keys,d)
            if panel in ('liar','quantemp'):
                value['strata'] = subgroup_summary(keys,d,c,'split' if panel=='liar' else 'taxonomy')
            require(panel not in data, 'Repeated panel')
            data[panel] = value
    require(set(data) == set(KEY_ORDER), 'Missing held-out panel')
    result = dict(predictions_lock=sha(RESULT/'predictions.lock.json'), winner=lock['winner'], panels=data,
                  semantic_review='pending', promotion=False)
    stamp(RESULT/'comparison.json',result,True)
    for name,v in data.items():
        print(name, {k:[v[k].get(j) for j in ('n','correct','strict','missed','fp','abstain','invalid')]
                     for k in ('D','candidate')}, 'failed', [k for k,ok in v['checks'].items() if not ok])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=('commit','score','replay'))
    args = parser.parse_args()
    if args.mode == 'commit':
        commit(True)
        print('Paired predictions committed.')
    else:
        if args.mode == 'replay':
            require((RESULT/'comparison.json').is_file(), 'Score once before replaying')
        evaluate()
