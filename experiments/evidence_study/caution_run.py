"""A supplemental development split. Score only after sealing the original model decisions."""
from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,require,read,sha,object_sha
from evidence_study import (caution, caution_data as data, caution_score as scoring, extensions,
                            measure, revision_run as prior)
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,RUN

NAME='caution'
DIR=RUN/NAME
PLAN='docs/EVIDENCE_CAUTION.md'
FILES=[*prior.FILES,PLAN,'tests/test_evidence_caution.py',
       'reports/evidence_20261214/caution_examples.json','evidence_study/caution.py',
       'evidence_study/caution_run.py','evidence_study/caution_data.py','evidence_study/caution_score.py']
DESIGN=PUBLIC/'caution_design.json'
CASES=PUBLIC/'caution_cases.json'
METRICS=PUBLIC/'caution_metrics.json'
SEGMENTS=PUBLIC/'segment_counts.json'
INPUT_HASH='f08c86dbb3fde650d940cfacb36c9dc3943b25a581315913288d9cb13baab55c'
KEY_HASH='28c6ee3ff01b4da5df6f9e4f4a38b71a02a3fd567571dffea5bb5a1dfee71990'


def segments():
    path=prior.DIR/'old_checks.json'
    signature=read(prior.DIR/'score.lock.json')
    require(sha(path)==signature['prior'] and sha(prior.CASES)==signature['cases'] and
            sha(prior.METRICS)==signature['metrics'], 'Previous check changed')
    records=read(path)
    news={r['case'] for r in read(prior.CASES) if r['panel'] in ('news','history','extra')}
    out=[]
    for k in sorted(news):
        c=records[k]['checks']
        if c:
            out.append(dict(case=k,segments=len(c),conflicts=sum(x['conflict'] for x in c)))
    scoring.segments(out,read(prior.CASES))
    return out


def checks(docs):
    return {r['id']:caution.inspect(r['text'],[e['answer'] for e in r['evidence']]) for r in docs}


def code():
    require(sha(ROOT/PLAN)=='1b953078993413d8f5e3e048dbb6dd071e21d8f23b977d6a3ae1112f51891f2f',
            'Caution protocol changed')
    return dict(files=bind(FILES),previous=sha(prior.DIR/'score.lock.json'),source=data.FILE_HASH)


def ready(create=False):
    signature=stamp(DIR/'protocol.json',code(),create)
    docs,answer,meta=data.prepare()
    require(meta['inputs']==INPUT_HASH and meta['key']==KEY_HASH, 'Development inputs changed')
    spec=dict(protocol=signature,roster=same(DESIGN,meta,create),
              segments=same(SEGMENTS,segments(),create),key=same(DIR/'answers.json',answer,create),
              checks=same(DIR/'checks.json',checks(docs),create))
    return measure.register(NAME,docs,spec,create)


def predict(create=False):
    docs,_,raw,signature=measure.reconstruct(NAME)
    spec=read(DIR/'input.lock.json')['spec']
    require(stamp(DIR/'protocol.json',code())==spec['protocol'] and object_sha(docs)==INPUT_HASH,
            'Protocol changed')
    v=checks(docs)
    require(same(DIR/'checks.json',v)==spec['checks'], 'Rule output changed')
    rows=[dict(id=r['id'],D=r['baseline'],C=r['experimental'],
               **{k:v[r['id']][k] for k in ('kind','original','veto','reason')}) for r in raw]
    return stamp(DIR/'predictions.lock.json',dict(measurements=signature,checks=spec['checks'],
                 decisions=same(DIR/'predictions.json',rows,create)),create)


def score():
    results=scoring.summary(read(CASES))
    results['prior_segments']=scoring.segments(read(SEGMENTS),read(prior.CASES))
    return results


def release(create=False):
    signature=predict()
    require(ready()==sha(DIR/'input.lock.json'), 'Development packet list changed')
    truth={v['id']:v for v in read(DIR/'answers.json')}
    inputs={x['id']:object_sha(x) for x in read(DIR/'inputs.json')}
    predictions=read(DIR/'predictions.json')
    require(len(predictions)==len(inputs)==len(truth)==1342, 'Wrong input count')
    rows=[]
    for item in predictions:
        sid=item['id']
        y=truth[sid]
        require(y['digest']==inputs[sid], 'Incorrect link to answers')
        r=dict(case=data.rank('anonymous',sid)[:18],panel=y['panel'],event=y['event'],truth=y['truth'],
               **{k:x for k,x in item.items() if k!='id'})
        scoring.checked(r)
        rows.append(r)
    result=same(CASES,rows,create)
    outcome=same(METRICS,score(),create)
    return stamp(DIR/'score.lock.json',dict(predicted=signature,cases=result,metrics=outcome),create)


def replay_public():
    v=read(DESIGN)
    require(v['digest']==data.FILE_HASH and v['source']==data.VERSION and v['inputs']==INPUT_HASH
            and v['key']==KEY_HASH and v['n']==1342 and v['prior_pages']==856 and
            {k:a['tally']['accepted'] for k,a in v['panels'].items()}==data.PAIRS,
            'Unexpected counters')
    return same(METRICS,score())


if __name__=='__main__':
    extensions.cli(NAME,ready,predict,release,replay_public)
