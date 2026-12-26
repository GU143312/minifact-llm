"""Replay every case; export aggregate diagnostics, no synthetic replication of independent news."""
from argparse import ArgumentParser
from collections import Counter,defaultdict

from direct_study.boundary import bind,stamp
from direct_study.common import F,T,U,object_sha,require
from evidence_study.annual import exact_claim
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,RUN
from evidence_study.contrast_run import equal_request
from evidence_study.guard import guarded
from evidence_study.scope_design import freeze,spec
from evidence_study.wording import KINDS,cases

SUMMARY = PUBLIC/'scope_metrics.json'
FOLDER = RUN/'scope'
SOURCES = ['evidence_study/wording.py','evidence_study/scope_test.py']


def summarize(items):
    answerable = items[0]['family']!='scope'
    require(all((r['family']!='scope')==answerable for r in items),'Do not score unsupported tasks as NEI')
    totals = Counter(x['verdict'] for x in items)
    results = dict(n=len(items),automatic=totals[T]+totals[F],insufficient=totals[U],unparsed=totals[None],
                   reason=dict(Counter(x['reason'] for x in items)))
    if not answerable:
        return dict(**results,applied_support=totals[T],applied_refutation=totals[F])
    grouped = defaultdict(list)
    for r in items:
        grouped[r['group'],r['family']].append(r)
    require(all(len(rows)==3 and {x['target'] for x in rows}=={T,F,U} for rows in grouped.values()),
            'Broken grouping')
    return dict(**results,bound=sum(x['bound'] for x in items),
                correct=sum(x['verdict']==x['target'] for x in items),
                answered_wrong=sum(x['verdict'] not in (None,x['target']) for x in items),
                refuted_approved=sum(x['target']==F and x['verdict']==T for x in items),
                insufficient_approved=sum(x['target']==U and x['verdict']==T for x in items),
                groups=len(grouped),perfect_groups=sum(all(x['bound'] and x['verdict']==x['target']
                for x in group) for group in grouped.values()))


def counts(rows):
    blocks = {'original':('original',),'same_meaning':('alternate_1','alternate_2'),'changed_scope':('scope',)}
    report = {}
    for key,families in blocks.items():
        group = [x for x in rows if x['family'] in families]
        report[key] = dict(overall=summarize(group),by_type={
            k:summarize([x for x in group if x['kind']==k]) for k in KINDS})
    original,extra,scope = [x['overall'] for x in report.values()]
    require([original['n'],extra['n'],scope['n']]==[360,720,240],'Incomplete stress test')
    report['meets_spec'] = (original['perfect_groups']==120 and extra['perfect_groups']>=216 and
                            extra['refuted_approved']==extra['insufficient_approved']==scope['automatic']==0)
    return report


def inputs():
    items = list(cases())
    require(len({r['text'] for _,r,_ in items})==480 and len(items)==1320,'Unintended duplication')
    return items


def setup(create=False):
    return stamp(FOLDER/'expressions.lock.json',dict(guard=freeze(),code=bind(SOURCES),corpus=object_sha(inputs())),
                 create)


def evaluate(rows,solver):
    for style,d,k in rows:
        result = solver(d)
        yield dict(family=style,kind=k['group'],group=k['triplet'],reason=result['reason'],
                   target=k['truth'] if style!='scope' else None,verdict=result['verdict'],
                   bound=style!='scope' and result['routed'] and equal_request(result['query'],k['query']))


def results():
    corpus = inputs()
    report = {name:counts(list(evaluate(corpus,fn))) for name,fn in [('original',exact_claim),('guarded',guarded)]}
    return dict(locked=spec(),code=bind(SOURCES),corpus=object_sha(corpus),distinct_base_groups=120,
                scope='posthoc_language_stress_test',promoted=False,**report)


def replay_public():
    return same(SUMMARY,results())


if __name__=='__main__':
    p = ArgumentParser()
    p.add_argument('mode',choices=['ready','release','verify','public'])
    mode = p.parse_args().mode
    if mode=='ready':
        print(setup(True))
    elif mode=='public':
        print(replay_public())
    else:
        prior = setup()
        create = mode=='release'
        print(stamp(FOLDER/'results.lock.json',dict(prepared=prior,results=same(SUMMARY,results(),create)),create))
