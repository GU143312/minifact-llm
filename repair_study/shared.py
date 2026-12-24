"""Re-use published algorithms without writing to the prior working directory."""
from pathlib import Path
from record_study.core import (ROOT, MODULE as PRIOR_CODE, RUN as PRIOR, OUT as PREVIOUS,
    read, save, stamp, key, ident, sha, keyed, need, locked, now, write, code as prior_code)

HERE=Path(__file__).resolve().parent
OUT=ROOT/'reports/repair_20261223'
RUN=PRIOR.parent/'repair_20261223'
GROUPS=('late','early')
TRAIN=('fit','cal','earlier','recent')
MANIFEST='7b82bf33cda15aa3be7d55e5fdd0863e913548ee670a988768619e2cf9e67c01'
OLD_SPLIT='4a54bc86be89d892d9c6280590e298bb95ea91fad2b568b8fd405b67a0a3830f'


def code(*files):
    names=['shared.py',*files]
    return prior_code(*[f'repair_study/{f}' if '/' not in f else f for f in names])


def original():
    p=PREVIOUS/'manifest.json'
    need(sha(p)==MANIFEST and sha(PRIOR/'cohorts/plan.json')==OLD_SPLIT,'Previous study changed')
    for name,f in read(p)['files'].items():
        need(sha(ROOT/name)==f['sha256'],'Prior artifact changed '+name)
    return MANIFEST


def sealed(p,kind='data'):
    info,sig=locked(p.parent/'plan.json')
    need(sha(p)==info[kind], 'Changed '+p.name)
    return read(p),sig


def sizes(n,part):
    need(n in GROUPS,'Not a test cohort')
    return dict(balanced=400,risk=200,unknown=120)[part]
