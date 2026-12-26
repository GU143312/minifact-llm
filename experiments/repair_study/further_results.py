"""Export only anonymous counts, answers and support flags from the post-hoc study."""
from argparse import ArgumentParser
from datetime import datetime
from record_study import reader,signals,census
from . import further as f, further_read as review, further_model as models
from . import material, sample, ledger, evidence, salience
from .shared import (GROUPS,OUT,code,locked,need,keyed,read,save,sha,stamp)

FILES=('further_results.py','further.py','further_model.py','further_read.py',
       'evidence.py','salience.py','ledger.py','record_study/census.py','record_study/signals.py')
PATH=OUT/'followup.json'
PROOF=f.HOME/'export.json'


def moment(path):
    slot=read(path)['utc']
    value=datetime.fromisoformat(slot)
    need(value.tzinfo is not None,'Missing timezone')
    return value


def calendar():
    paths={'main':ledger.HERE/'news.json','inputs':f.INPUT/'plan.json'}
    for step in review.STEPS:
        paths[step+'_open']=review.FOLDER/step/'plan.json'
        paths[step+'_closed']=review.FOLDER/step/'end.json'
    times={k:moment(v) for k,v in paths.items()}
    need(all(a<b for a,b in zip(list(times.values()),list(times.values())[1:])),'Review order')
    for size in models.SCALES:
        times[size+'_open']=moment(models.folder(size)/'setup.json')
        times[size+'_closed']=moment(models.folder(size)/'proof.json')
        need(times['inputs']<times[size+'_open']<times[size+'_closed'],'Premature or missing measurement')
    return {k:v.isoformat() for k,v in times.items()}


def assess(scale,docs,links,rows):
    proof=models.complete(scale,False)
    measured,sig=models.measured(scale)
    info,_=locked(models.folder(scale)/'proof.json')
    need(info['observed']==sig and info['checked']==24,'Bridge not passed')
    answers={}
    arm='joint' if scale=='four' else 'nine'
    for k,item in measured.items():
        answers[k]=salience.joint(docs[k],item,signals.DIM if scale=='four' else 4096,reader.MODES)[2]
    for g in GROUPS:
        base=keyed(rows[g])
        for j,i in review.number(links,g).items():
            ref=links[i]
            if ref['control']:
                need(answers[ref['J']]=={k:base[j]['pred'][arm][k] for k in reader.MODES},
                     'Bridge and original released choices differ')
    return answers,dict(checked=info['checked'],proof=proof,measure=sig,n=len(answers))


def gather(g,docs,links,rows,readings,native):
    index=keyed(rows)
    before,origin=material.rows(g)
    reference,proof=sample.get(g,True)
    actual=keyed(reference)
    numbers=review.number(links,g)
    need(actual.keys()==before.keys()==set(numbers.values()),'Unpaired materials')
    all_rows={}
    for j,i in numbers.items():
        loc=links[i]
        source=before[i]
        extra=loc['added']
        seen={r['doc'] for r in source['A']+source['C']}
        addition={r['doc'] for r in extra}
        need(not seen&addition and len(addition)==len(extra)<=2,'Reused additional page')
        all_rows[i]=dict(A=source['A']+source['C'],C=extra)
    spans=evidence.check_coordinates(all_rows,actual)
    exported=[]
    for j,i in numbers.items():
        row=index[j]
        a,b=all_rows[i]['A'],all_rows[i]['C']
        earlier=review.content(i,links,docs)
        need(earlier['W']['passages']==earlier['J']['passages']+[v['text'] for v in b],
             'Not an append-only comparison')
        target=actual[i]
        need((row['truth'],row['part'])==(target['truth'],target['part']),'Unmatched ledger item')
        hits=evidence.hits(dict(A=a,C=b,J=a+b),target)
        need(hits['A']==row['hits']['J'],'Different original retrieval result')
        records={size:answers[links[i]['W']] for size,answers in native.items()}
        exported.append(dict(id=j,n=len(b),length=sum(len(t['text']) for t in b),
              hits=hits['J'],reader=readings.get((g,j)),choices=records))
    return exported,dict(origin=origin,reference=proof,coordinates=spans)


def run(make):
    docs,links,inputs=f.lookup()
    rows,initial=ledger.tables()
    observed,signatures=review.observations()
    timeline=calendar()
    native,records={},{}
    for size in models.SCALES:
        native[size],records[size]=assess(size,docs,links,rows)
    result,details={},{}
    for g in GROUPS:
        result[g],details[g]=gather(g,docs,links,rows[g],observed,native)
    totals={s:locked(review.FOLDER/s/'end.json')[0]['citations'] for s in review.STEPS}
    need(sum(totals.values())==sum(x[k]['cites'] for x in observed.values() for k in 'JW'),
         'Incomplete citations')
    data=dict(phase='posthoc',plan=sha(f.RULES),prior=initial,inputs=inputs,readings=signatures,
              timeline=timeline,measurements=records,citations=totals,details=details,groups=result)
    sig=save(PATH,data,make)
    return stamp(PROOF,dict(code=code(*FILES),output=sig,plan=data['plan'],
                            inputs=inputs,readings=signatures,measurements=records),make)


if __name__=='__main__':
    parser=ArgumentParser()
    parser.add_argument('op',choices=('create','verify'))
    print(run(parser.parse_args().op=='create'))
