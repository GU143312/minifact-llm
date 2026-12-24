"""Local, immutable study artifacts. Do not publish article text, checkpoints or study keys."""
from pathlib import Path
from direct_study.common import HOME, ROOT, T, F, U, object_sha, put, read, require, sha

RUN = HOME / 'experiments/alignment_20261216'
RAW = HOME / 'datasets/alignment_20261216'
OUT = ROOT / 'reports/alignment_20261216'
PREP = RUN / 'prepared'
LOG = RUN / 'measure'
LABELS = (T, F, U)
SEED = 21612


def check(path, value, create=False):
    if create:
        put(path, value)
    require(read(path) == value, f'Artifact drift: {Path(path).name}')
    return sha(path)


def order(*parts):
    return object_sha(['alignment.1', SEED, *parts])


def packet(text, passages):
    from direct_study.common import QUESTION, check_packet
    item = dict(text=text, context={}, evidence=[dict(question=QUESTION, answer=x) for x in passages])
    doc = dict(id='P-' + order(item)[:24], **item)
    check_packet(doc)
    return doc


def seal_inputs(name, rows, meta, create=False):
    from direct_study.predict import normalize
    require(rows == normalize(rows), 'Input normalization or unsafe markup')
    a = check(PREP / (name + '.inputs.json'), rows, create)
    b = check(PREP / (name + '.key.json'), meta, create)
    return dict(inputs=a, key=b, packets=len(rows))


def inputs(name):
    path = PREP / (name + '.inputs.json')
    item = sealed(name)
    require(sha(path) == item['inputs'], 'Different inputs')
    return read(path)


def key(name):
    path = PREP / (name + '.key.json')
    require(sha(path) == sealed(name)['key'], 'Different key')
    return read(path)


def sealed(name):
    family = name.split('_')[0]
    config = read(PREP / (family + '.lock.json'))
    require(all(sha(ROOT / k) == d for k, d in config['sources'].items()), 'Changed sample definition')
    return config['stages'][name]
