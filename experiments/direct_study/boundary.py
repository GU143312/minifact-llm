"""Model-facing boundary. Neither the answers nor the reserve are inference inputs."""
from direct_study.common import BASE, DATA, ROOT, inputs, put, read, require, sha
from next_eval.common import now, write_new

OPEN = ('fit', 'dev')
FINAL = ('bridge', 'independent')
COHORT = '06a8c84e4b6b16a62ee2ba8d0ee679832253851a7cca44ef78a81a7b68356900'


def check_cohort():
    require(sha(DATA/'manifest.json') == COHORT, 'Different sample registry')
    meta = read(DATA/'manifest.json')
    require(all(sha(ROOT/'direct_study'/name) == digest for name, digest in meta['files'].items()),
            'Selection changed')
    return meta


def access(stage, signal):
    require(stage in OPEN + FINAL, 'Reserve or unknown stage cannot be run')
    check_cohort()
    if stage in OPEN:
        return {}, inputs(stage)
    choice = BASE / 'choice.json'
    require(choice.exists(), 'Select exactly one challenger before any holdout inference')
    frozen = read(choice)
    require(frozen['cohort'] == COHORT and frozen['winner'] and signal in frozen['required']
            and 'D' in frozen['required'] and frozen['mode'] == 'one_shot'
            and all(sha(ROOT/k) == h for k, h in frozen['sources'].items())
            and all(sha(BASE/k) == h for k, h in frozen['dependencies'].items()), 'Bad holdout lock')
    return dict(choice_sha256=sha(choice)), inputs(stage)


def stamp(path, spec, create=False):
    if not path.exists() and create:
        write_new(path, {**spec, 'utc': now()})
    logged = read(path)
    require({k:v for k,v in logged.items() if k != 'utc'} == spec and logged['utc'],
            'A sealed registration differs: ' + path.name)
    return sha(path)


def bind(names):
    return {p:sha(ROOT/p) for p in names}


def seal_run(folder, run):
    put(folder/'records.json', run)
    stamp(folder/'sealed.json', dict(records=sha(folder/'records.json'),
                                    session=sha(folder/'session.json')), True)


def recorded(stage, signal):
    folder = BASE / stage / signal
    spec = dict(records=sha(folder/'records.json'), session=sha(folder/'session.json'))
    stamp(folder/'sealed.json', spec)
    require(read(folder/'audit.json') == {'replayed': True, 'sealed': sha(folder/'sealed.json')},
            'Missing replay check')
    return read(folder/'records.json')
