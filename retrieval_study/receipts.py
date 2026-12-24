"""Small, project-relative execution receipts. Raw source files and journals stay private."""
import argparse
from datetime import datetime
import math

from direct_study.common import ROOT, object_sha, read, require, sha
from .core import OUT, RUN, MODELS
from .coverage import save

COUNTS = dict(quantity=3364, climate=4406, trace=16, remainder=60, mix=1388, binding=342)
NAMES = ('baseline', 'NLI', 'newer')


def records():
    yield 'prepared/lock.json'
    for name in ('quantity', 'climate'):
        for folder in ('search', 'scored', 'plan', 'repeat'):
            yield folder+'/'+name+'/lock.json'
        yield 'repeat/'+name+'/cards/lock.json'
    yield from ['blind/cards/lock.json', 'blind/lock.json', 'metrics.lock.json', 'counter/design.lock.json']
    yield from ['pairs/input/lock.json', 'pairs/lock.json', 'limits/design.lock.json']
    for name in ('trace', 'remainder', 'mix', 'binding'):
        yield name+'/design.lock.json'
        yield name+'/lock.json'
    for name in COUNTS:
        if name != 'binding':
            yield 'forward/'+name+'.json'
        yield 'measure/'+name+'/input.lock.json'
        for s in NAMES:
            yield 'measure/'+name+'/'+s+'/lock.json'
        yield 'measure/'+name+'/DC.lock.json'


def collect():
    from direct_study.boundary import stamp
    from direct_study.predict import BUNDLE, current_head
    from grounded_validation.nli import manifest
    from . import forward
    head = current_head()
    versions = head['versions']
    nli = manifest('large')
    q4 = read(ROOT/'direct_study/models.json')['q35_4']
    reg = {}
    for filename in records():
        p = RUN / filename
        reg[filename] = dict(utc=read(p)['utc'], digest=sha(p))
    for name in forward.NAMES:
        expected = dict(module=sha(ROOT/'retrieval_study/forward.py'), input=forward.verify(name),
                        model=sha(BUNDLE), versions=versions['Q4'])
        stamp(RUN/'forward'/(name+'.json'), expected, create=False)
    config = head['config']
    return dict(chronology=reg, model=sha(BUNDLE), policy=head['plan']['decision'],
                baseline=config, versions=versions,
                newer=[q4['repo_id'], q4['revision']], nli=[nli['repo_id'], nli['revision']],
                retrieval={k: list(v) for k, v in MODELS.items()})


def verify(data):
    main = read(OUT/'execution.json')
    extra = read(OUT/'extension_execution.json')
    binding = read(OUT/'binding_cases.json')
    stages = dict(**main['stages'], **extra['stages'], binding=binding['stage'])
    chrono = data['chronology']
    require(set(chrono) == set(records()) and stages.keys() == COUNTS.keys(), 'Execution set changed')
    require(all(data['policy'][k] == v for k, v in main['config'].items()), 'Decision drift')
    require(main['registration'] == chrono['metrics.lock.json']['digest'] and
            read(OUT/'cohort.json')['inputs'] == chrono['prepared/lock.json']['digest'] and
            binding['design'] == chrono['binding/design.lock.json']['digest'] and
            read(OUT/'pair_read.json')['seal'] == chrono['pairs/lock.json']['digest'] and
            read(OUT/'signal_terms.json')['design'] == chrono['counter/design.lock.json']['digest'] and
            all(v == chrono[k+'/design.lock.json']['digest'] for k, v in extra['plans'].items()),
            'Design receipt missing')
    same = lambda names: len({object_sha(stages[n]['controls']) for n in names}) == 1
    require(same(main['stages']) == main['controls_equal'] and
            same(set(stages)-{'binding'}) == extra['controls_equal'], 'Control mismatch misreported')
    order = lambda k: datetime.fromisoformat(chrono[k]['utc'])
    require(order('pairs/input/lock.json') < order('pairs/lock.json') <
            order('measure/quantity/newer/lock.json'), 'Reading after model scores')
    require(all(order('measure/'+k+'/DC.lock.json') < order('limits/design.lock.json')
                for k in main['stages']), 'Threshold limit must be labeled retrospective')
    for name, count in COUNTS.items():
        z = stages[name]
        stem = 'measure/'+name+'/'
        inp, seal = (chrono[stem+k+'.lock.json'] for k in ('input', 'DC'))
        require(z['model'] == data['model'] and z['start'] == inp['utc']
                and z['sealed'] == seal['utc'] and z['ledger'] == seal['digest']
                and z['packets'] == count, 'Invalid receipt')
        require(set(z['controls']) == set(z['seconds']) == set(z['packet_views']) == set(NAMES),
                'Signal missing')
        for name2 in NAMES:
            require(z['packet_views'][name2] == count*(2 if name2 == 'newer' else 1)
                    and math.isfinite(z['seconds'][name2]) and z['seconds'][name2] > 0 and
                    order(stem+'input.lock.json') < order(stem+name2+'/lock.json') < order(stem+'DC.lock.json'),
                    'Stage cost or timing drift')
    return dict(distinct_within_stages=sum(COUNTS.values()), control_scores_equal=same(COUNTS),
                measured_seconds={k: math.fsum(v['seconds'][k] for v in stages.values()) for k in NAMES},
                total_views=sum(sum(v['packet_views'].values()) for v in stages.values()))


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--private', action='store_true')
    cli.add_argument('--create', action='store_true')
    args = cli.parse_args()
    require(not args.create or args.private, 'Collect from the sealed runs')
    info = collect() if args.private else read(OUT/'receipts.json')
    result = verify(info)
    if args.private:
        save('receipts.json', info, args.create)
    print(result)
