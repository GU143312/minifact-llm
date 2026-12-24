"""Lock the coverage rule before new writing. Reuse the original 4B question and input format."""
import argparse
from contextlib import contextmanager
import math

from direct_study.boundary import bind, stamp
from . import slot_run, slot_reader, coverage
from .catalog import catalog
from .shared import RUN, PREP, OUT, inputs, read, check, object_sha, order, sha, require

AREA = RUN/'coverage'
FILES = [*slot_run.LOCKED,'alignment_study/coverage.py','alignment_study/coverage_run.py',
         'docs/ALIGNMENT_COVERAGE.md','tests/test_alignment_coverage.py']


def freeze(create=False):
    return stamp(AREA/'plan.json',dict(code=bind(FILES), previous=sha(OUT/'metrics/slots_test.json'),
                 readings=sha(slot_run.DIR/'predictions.lock.json')),create)


def stream():
    words = {d['text'] for d in inputs('coverage_test')}
    old = {d['text'] for n in ('slots_test','wording_test','records_test') for d in inputs(n)}
    require(len(words)==504 and not words & old and not words & set(slot_run.PROBES), 'Repeated text')
    # The existing 'old' mode measures the same six questions without the 13-option comparator.
    return ([(q,'control') for q in slot_run.PROBES] +
            [(q,'old') for q in sorted(words,key=lambda q:order('coverage',q))] +
            [(slot_run.PROBES[0],'control')])


@contextmanager
def journal():
    original = slot_run.DIR
    slot_run.DIR = AREA
    try:
        yield
    finally:
        slot_run.DIR = original


def forecast(create=False):
    queue = stream()
    token = stamp(AREA/'inputs.json',dict(protocol=freeze(), items=object_sha(queue),
                              sample=sha(PREP/'coverage.lock.json')),create)
    if create:
        with journal():
            slot_run.compute(queue,token)
    reference = read(slot_run.DIR/'predictions.lock.json')
    saved = {}
    controls = []
    costs = []
    hashes = []
    folder = AREA/'journal'
    require(len(queue)==len(list(folder.glob('*.json'))),'Incomplete reading')
    for i,(text,kind) in enumerate(queue):
        path = folder/f'{i:04d}.json'
        entry = read(path)
        hashes.append(sha(path))
        values = entry['scores']
        prompts = slot_run.readings(text,kind)
        require(entry['token']==token and entry['target']==object_sha(queue[i]) and
                0<entry['seconds']<1800 and len(values)==len(prompts) and
                all(len(v)==len(letters) and all(math.isfinite(x) and x<=1e-5 for x in v)
                    and 0<math.fsum(math.exp(x) for x in v)<=1.00005
                    for v,(_,letters) in zip(values,prompts,strict=True)),'Wrong scores')
        names = slot_run.DIRECTORY if kind=='control' else catalog().names
        model = slot_reader.convert(text,values[:6],names,values[6] if kind=='control' else None)
        ans = coverage.resolve(text,model,names)
        if kind=='control':
            controls.append((values,{m:z['choice'] for m,z in model.items()},{m:z['choice'] for m,z in ans.items()}))
        else:
            saved[object_sha(text)] = ans
            costs.append(entry['seconds'])
    require(len(saved)==504 and controls[0]==controls[-1] and [c[1] for c in controls]==reference['controls'],
            'Original controls or duplicate differ')
    return stamp(AREA/'answers.lock.json',dict(protocol=token, observations=object_sha(hashes),
                answers=check(AREA/'answers.json',saved,create),calls=6*len(saved), seconds=math.fsum(costs),
                control=[q for _,_,q in controls]),create)


if __name__=='__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('action',choices=['freeze','forecast'])
    cli.add_argument('--create',action='store_true')
    opt = cli.parse_args()
    print((freeze if opt.action=='freeze' else forecast)(opt.create))
