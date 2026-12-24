"""Register the controlled language adapter before writing the additional expression families."""
from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,object_sha,sha,require
from evidence_study.base import RUN
from evidence_study.contrast_run import equal_request
from evidence_study.contrasts import data
from evidence_study.guard import guarded

DESIGN = 'docs/EVIDENCE_SCOPE.md'
SOURCES = [DESIGN,*['evidence_study/'+x+'.py' for x in
                    ('annual','arithmetic','quantities','contrasts','contrast_run','guard','scope_design')]]


def spec():
    require(sha(ROOT/DESIGN)=='362b0d9c6dbd5a4393b4c6b754e83339b5a48406b38f51060aebbf3d05d3d537' and
            sha(ROOT/'evidence_study/guard.py')=='cc61718c482e936668c3a013b0f4689641503466af983a0305b3521b3e35d962',
            'Design changed')
    docs,keys = data('contrast_dev')
    by = {k['id']:k for k in keys}
    results = [guarded(x) for x in docs]
    require(len(docs)==72 and all(r['verdict']==by[q['id']]['truth'] and
            equal_request(r['query'],by[q['id']]['query']) for q,r in zip(docs,results,strict=True)),
            'Development regression')
    return dict(code=bind(SOURCES),known_development_cases=72,dev=object_sha(results))


def freeze(create=False):
    return stamp(RUN/'scope'/'adapter.lock.json',spec(),create)


if __name__=='__main__':
    print(freeze(True))
