"""Separate namespace and immutable journals for external transfer."""
from direct_study.boundary import bind, check_cohort, stamp
from direct_study.common import BASE as PREVIOUS, HOME, ROOT, object_sha, read, require, sha

HERE = HOME/'experiments/transfer_20261214'
RAW = HOME/'datasets/liar2_20261214'
REPORT = ROOT/'reports/transfer_20261214'
FROZEN = '7b454dd0024811c0387fa3cb8903703bfeb4ba721a0c1bd19dd5de596c87040f'
CURRENT = ('P','X')
ORIGINAL = ('Q4','R4')
OPEN = ('fit','dev')


def old_lock():
    ref = PREVIOUS/'choice.json'
    require(sha(ref)==FROZEN and check_cohort(), 'Original selection or dataset changed')
    prior = read(ref)
    require(all(sha(ROOT/k)==v for k,v in prior['sources'].items()) and
            all(sha(PREVIOUS/k)==v for k,v in prior['dependencies'].items()), 'Old record changed')
    return prior


def start(create=False):
    old_lock()
    files = ['docs/TRANSFER_DESIGN.md','transfer_study/__init__.py','transfer_study/base.py',
             'transfer_study/readers.py']
    for s in ['baseline', 'Q4','R4','NLI']:
        files += ['direct_study/'+n for n in {
            'baseline':['baseline.py'], 'Q4':['reader.py','readings.py'], 'R4':['common.py'],
            'NLI':['entailment.py']}[s]]
    plan = dict(code=bind(files), old=FROZEN, open=list(OPEN), readers=list(CURRENT),
                model=sha(PREVIOUS/'Q4.json'), inputs=sha(PREVIOUS/'data/manifest.json'))
    return stamp(HERE/'readers.lock.json',plan,create)


def before(stage):
    require(stage in OPEN, 'Only open training and development permitted')
    from direct_study.common import inputs
    return start(),inputs(stage)
