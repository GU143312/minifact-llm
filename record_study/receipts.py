"""Publish aggregate operations and proof of order, without observations or machine paths."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
from importlib.metadata import version
from .core import RUN,OUT,MODULE,code,locked,need,read,save,sha,stamp,VERSION,DATA_HASH,LIB_HASH
from .decision import HERE,HELD,barrier,chosen
from .transfer import audit,FOLDER
from .inputs import OUTPUT,PACK
from .pairs import versions
from .fact_list import bind,reading
from direct_study.predict import current_head

RECEIPTS=OUT/'receipts.json'
PACKED=('fit','cal',*HELD)
PROBES=('ons','contrast_recent','contrast_earlier','ablation','atoms')


def date(p):
    s=read(p)['utc']
    need(datetime.fromisoformat(s).utcoffset().total_seconds()==0,'Non-UTC clock')
    return s


def scope():
    jobs={}
    for g in PACKED:
        jobs['empty_'+g]=['newer','vectors']
        jobs[g]=['bge','xnli','newer','vectors']
        if g!='fit':
            jobs[g].extend(['baseline','joint'])
    for g in HELD:
        jobs['wide_'+g]=['bge']
    for g in PROBES:
        jobs[g]=['bge','xnli','joint','baseline','newer','vectors']
    return jobs


def job(group,component):
    path=OUTPUT/group/component
    last=path/'end.json'
    v,sig=locked(last)
    end=date(last)
    z=dict(panel=group,stage=component,n=v['n'],end=end,digest=sig)
    if component!='vectors':
        plan=path/'plan.json'
        need(locked(plan)[1]==v['plan'],'Input provenance changed')
        z['start']=date(plan)
        need(z['start']<=end,'Bad completion')
        if component in ('baseline','newer'):
            z.update(checks=v['checks'],seconds=round(v['seconds'],3),
                     control_seconds=round(v['checking'],3))
        if component=='joint':
            z.update(seconds=round(sum(v['seconds'].values()),3),clipped_items=v['truncated'])
        if component in ('bge','xnli'):
            z.update(seconds=round(v['seconds'],3),clipped_batches=v['overlength_batches'])
    return z


def timeline():
    times={'fit_samples':date(RUN/'cohorts/plan.json'),'weights':date(FOLDER/'end.json'),
           'calibration':date(HERE/'selected.json'),'both':date(HERE/'both.json'),
           'reading_draw':date(RUN/'review/plan.json'),'fact_list':date(RUN/'review/claim_lock.json'),
           'rules':date(RUN/'review/reading_rules.json'),'questions':date(RUN/'review/pages/plan.json'),
           'reading':date(RUN/'review/pages/lock.json'),'edits':date(RUN/'review/cuts/plan.json'),
           'second':date(RUN/'review/cuts/lock.json'),'atom_review':date(RUN/'atom_eval/lock.json'),
           'whole_plan':date(RUN/'whole/plan.json'),'whole_review':date(RUN/'whole/lock.json'),
           'whole_export':date(RUN/'exports/scope.json'),
           'supplement_plan':date(RUN/'recheck/plan.json'),'supplement_review':date(RUN/'recheck/lock.json'),
           'supplement_export':date(RUN/'exports/lift.json')}
    need(list(times.values())==sorted(times.values()),'Wrong disclosure order')
    for g in HELD:
        z='prediction_'+g
        times[z]=date(HERE/g/'lock.json')
        need(times['calibration']<times[z]<=times['both']<date(PACK/('contrast_'+g)/'plan.json'),
             'Predictions not sealed before evidence intervention')
        for stage in ['baseline','newer','joint']:
            need(times['calibration']<date(OUTPUT/g/stage/'plan.json') and
                 date(OUTPUT/g/stage/'end.json')<times[z],'Improper decision sequence')
    return dict(sorted(times.items(),key=lambda k:k[1]))


def samples():
    from .cohort import get
    spec,sig=locked(RUN/'cohorts'/'plan.json')
    ensure=Counter(spec['counts'])
    need(sum(ensure.values())==7643 and ensure['accepted']>=spec['n'],'Recruitment accounting')
    stages={}
    for n in PACKED:
        items,r=get(n,True)
        need(r==sig,'Split drift')
        primary=[x for x in items if x['part']=='balanced']
        stages[n]=dict(size=len(items),pairs=len(primary)//2,
            risk=sum(x['part']=='risk' for x in items),unknown=sum(x['truth']=='U' for x in items),
            year=dict(Counter(str(x['year']) for x in items)),domain=dict(Counter(x['domain'] for x in items)),
            paired_domain=dict(Counter(x['domain'] for x in primary if x['truth']=='S')),
            packets=locked(PACK/n/'plan.json')[0]['n'])
    need(sum(z['size'] for z in stages.values())==spec['n'],'Unexpected cohort totals')
    return dict(screened=dict(ensure),sets=stages,kept=spec['n'],lock=sig)


def run(create):
    receipt=barrier()
    plan=scope()
    jobs=[job(g,k) for g,methods in plan.items() for k in methods]
    actual={(f.parent.parent.name,f.parent.name) for f in OUTPUT.glob('*/*/end.json')}
    need(actual=={(j['panel'],j['stage']) for j in jobs},'Unexpected job set')
    counts=Counter(j['stage'] for j in jobs)
    total={component:sum(j['n'] for j in jobs if j['stage']==component) for component in counts}
    seconds={k:round(sum(j.get('seconds',0) for j in jobs if j['stage']==k),3) for k in counts if k!='vectors'}
    parameters=read(MODULE/'models.json')
    head=current_head()
    model={'Q4':read(MODULE.parent/'direct_study/models.json')['q35_4']['revision'],
           'D':head['config']['model_revision']}
    model.update({k:v['revision'] for k,v in parameters.items()})
    fitted,fingerprint=audit()
    training={k:fitted[k] for k in ('n','subset','total','truncated','seconds','parameters')}
    extraction,extraction_sig=locked(RUN/'extract/end.json')
    whole,rid=locked(RUN/'whole/lock.json')
    detail,wid=locked(RUN/'exports/scope.json')
    need(whole['n']==1440 and detail['inputs']['final']==rid,'Whole reading identity')
    reviewed=dict(questions=whole['n'],citations=whole['quotes'],plan=whole['plan'],results=rid,export=wid)
    extra,addon=locked(RUN/'recheck/lock.json')
    matched,public=locked(RUN/'exports/lift.json')
    need(matched['inputs']['original']==wid and matched['inputs']['results']==addon and
         matched['inputs']['plan']==extra['plan'],'Supplement reading identity')
    supplement=dict(questions=extra['n'],citations=extra['anchors'],plan=extra['plan'],
                    results=addon,export=public)
    report=dict(whole=reviewed,supplement=supplement,sample=samples(),fact_list=bind(),guide=reading(),extraction=extraction,models=model,installed=versions(),readers={k:head['versions'][k] for k in ('Q4','baseline')},
                corpus=dict(source=VERSION,claims=DATA_HASH,library=LIB_HASH),
                choice=chosen()[0],training=training,digest=receipt,timeline=timeline(),jobs=jobs,
                totals=total,seconds=seconds,stages=dict(counts))
    result=save(RECEIPTS,report,create)
    return stamp(RUN/'exports'/'operations.json',dict(code=code('receipts.py','fact_list.py','decision.py','inputs.py','extract.py','local_baseline.py'),
                     trained=fingerprint,data=result),create)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('action',choices=('create','verify'))
    print(run(cli.parse_args().action=='create'))
