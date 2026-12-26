"""Register, infer without partner access, then replay and compare separately by task."""
from direct_study.boundary import bind,stamp
from direct_study.common import ROOT,sha,read,object_sha,require
from evidence_study import audit,extensions,measure,revision_data as data
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,TRANSFER
from evidence_study.countercheck import inspect
from evidence_study.numeric_data import rank as news_rank, get_rows
from evidence_study.revision_score import summary

NAME = data.STAGE
DIR = data.DIR
PAPER = 'docs/EVIDENCE_REVISIONS.md'
DIGEST = 'acd88f96b4dfc51d34d7b17bf4593203fbe8fa395c9d81088fa97d8ff67e696f'
FILES = [PAPER,*measure.FILES,'transfer_study/contrast.py','transfer_study/materials.py',
         'transfer_study/sources.json','direct_study/overlap.py','direct_study/external.py',
         *['evidence_study/'+name+'.py' for name in ('countercheck','revision_data','revision_run',
            'revision_score','quantities','numeric_data','extensions','annual_trial','audit','bound_run')],
         'tests/test_evidence_countercheck.py']
PRIOR = PUBLIC/'diagnostic_cases.json'
NEWS = PUBLIC/'news_cases.json'
DESIGN = PUBLIC/'revision_design.json'
CASES = PUBLIC/'revision_cases.json'
METRICS = PUBLIC/'revision_metrics.json'


def record(r):
    evidence = [e['answer'] for e in r['evidence']]
    result = inspect(r['text'],evidence)
    for item in result['checks']:
        for value,key in ((r['text'],'claim'),(evidence[item['segment']-1],'evidence')):
            left,right = item[key]
            require(0<=left<right<=len(value) and value[left:right].strip(),'Empty check reference')
    return result


def signals(records):
    require(len({r['id'] for r in records})==len(records),'Ambiguous inputs')
    return {r['id']:record(r) for r in records}


def ready(create=False):
    require(sha(ROOT/PAPER)==DIGEST,'Different revision plan')
    code = stamp(DIR/'protocol.json',dict(files=bind(FILES),previous=[sha(p) for p in (PRIOR,NEWS)],
            history=sha(TRANSFER/'new/predictions.lock.json')),create)
    docs,key,spec = data.prepare()
    registered = same(DESIGN,spec,create)
    require(same(data.KEY,key,create)==spec['key'],'Inconsistent scoring key')
    checks = same(DIR/'checks.json',signals(docs),create)
    return measure.register(NAME,docs,dict(protocol=code,ledger=registered,checks=checks),create)


def fields(x):
    return {k:x[k] for k in ('kind','veto','literal_miss')}


def predict(create=False):
    start = read(DIR/'input.lock.json')['spec']
    require(sha(DIR/'protocol.json')==start['protocol'] and read(DIR/'protocol.json')['files']==bind(FILES)
            and sha(DIR/'checks.json')==start['checks'],'Study changed before prediction')
    docs,_,values,seal = measure.reconstruct(NAME)
    proposed = signals(docs)
    require(proposed==read(DIR/'checks.json'),'Numeric decisions changed')
    predictions = [dict(id=v['id'],D=v['baseline'],C=v['experimental'],**fields(proposed[v['id']]))
                   for v in values]
    return stamp(DIR/'predictions.lock.json',dict(signature=seal,input=start,
                predictions=same(DIR/'predictions.json',predictions,create)),create)


def historical():
    docs,known = audit.population()
    for item in known:
        yield docs[item['id']],dict(panel='history',case=item['case'],event=None,
                                    D=item['D'],C=item['C'],truth=item['truth'])
    group = {v['case']:v for v in read(NEWS)}
    for doc in get_rows('new'):
        cid = news_rank('anon',doc['id'])[:18]
        row = group[cid]
        yield doc,dict(panel='news' if row['panel']=='main' else 'extra',event=None,case=cid,
                       D=row['results']['D'],C=row['results']['C'],truth=row['truth'])
    before = TRANSFER/'data'
    guesses = TRANSFER/'new'
    require(sha(before/'packets.json')==read(data.ARCHIVE/'cohort.json')['packets'] and
            sha(guesses/'predictions.json')==read(guesses/'predictions.lock.json')['predictions'],
            'Changed development inputs')
    lookup = {v['id']:v for v in read(before/'packets.json')}
    output = {v['id']:v for v in read(guesses/'predictions.json')}
    for v in read(before/'key.json'):
        if v.get('kind')=='numeric':
            doc = lookup[v['id']]
            pred = output[v['id']]
            require(v['packet']==object_sha(doc),'Wrong development packet')
            yield doc,dict(panel='development',case=data.rank('old-case',doc['id'])[:18],
                           event=data.rank('old-pair',v['event'])[:18],D=pred['D'],C=pred['C'],truth=v['verdict'])


def release(create=False):
    lock = predict()
    require(ready()==sha(DIR/'input.lock.json'),'Changed selection')
    target = {r['id']:r for r in read(data.KEY)}
    packets = {r['id']:r for r in read(DIR/'inputs.json')}
    rows,prior = [],{}
    for v in read(DIR/'predictions.json'):
        sid = v['id']
        k = target[sid]
        require(object_sha(packets[sid])==k['input'],'Wrong claim/revision key')
        rows.append(dict(case=data.rank('public',sid)[:18],event=k['event'],truth=k['truth'],panel=k['kind'],
                         C=v['C'],D=v['D'],**fields(v)))
    for doc,v in historical():
        proposal = record(doc)
        rows.append(dict(**v,**fields(proposal)))
        prior[v['case']] = proposal
    totals = summary(rows,read(PRIOR),read(NEWS))
    return stamp(DIR/'score.lock.json',dict(predicted=lock,
                 prior=same(DIR/'old_checks.json',prior,create),cases=same(CASES,rows,create),
                 metrics=same(METRICS,totals,create)),create)


def replay_public():
    require(read(DESIGN)['n']==2*sum(data.PAIRS.values()) and
            {k:v['tally']['kept'] for k,v in read(DESIGN)['pools'].items()}==data.PAIRS,'Roster changed')
    return same(METRICS,summary(read(CASES),read(PRIOR),read(NEWS)))


if __name__=='__main__':
    extensions.cli(NAME,ready,predict,release,replay_public)
