"""Local integrity records and timeline for the fitted rule and all test inputs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from importlib.metadata import version
import math
import platform
from .core import RUN,OUT,BASE,read,require,bind,sha,metadata,object_sha
from .export import write_value
from .apply import EXAMS,frozen,predictions
from .measure import read_dc

RAW=('fit','cal','article','search')
PAIRED=('matched','position','cross_dev','cross_test','numeric','speech','legacy',
        'repair','units','guided','answer_removal','atomic','ledger','formats')
PANELS=(*RAW,*PAIRED,*(name+'_controls' for name in PAIRED))
SIGNALS=('baseline','NLI','newer')
CRITICAL=('article','search','cross_test','numeric','speech')
TIMEFILES=(
    'reading/atoms/input.lock','reading/atoms/ratings.lock','comparisons/atomic.outputs.lock',
    'comparisons/atomic.lock','comparisons/ledger.outputs.lock','comparisons/ledger.lock',
    'comparisons/formats.outputs.lock','comparisons/formats.lock',
    'raw/eligible.lock','method/plan','method/fit','method/selected',
    'method/ordering.lock','method/ordering.results.lock',
    'reading/M/selection','reading/M/input.lock','reading/M/ratings.lock',
    'reading/J/selection','reading/J/input.lock','reading/J/ratings.lock',
    'witness/plan','witness/budget.lock','witness/input.lock','witness/answers.lock',
    'witness/backing.lock','review20/packet.lock',
    'witness/predictions.lock','witness/comparison.lock','witness/budget-results.lock',
    'audit/shuffle.lock','audit/answers.lock','audit/join.lock',
    'lineage/old.lock','lineage/old.analysis.lock','lineage/search.analysis.lock',
    'traces/analysis.lock','traces/units.lock','ceilings/plan',
    'feedback/inputs.lock','feedback/results.lock','feedback/removal.lock','feedback/deletion.lock',
    *(f'raw-pools/{v}/plan' for v in RAW),
    *(f'predictions/{v}.lock' for v in CRITICAL),
    *(f'comparisons/{v}.lock' for v in (*CRITICAL,'matched','position','masked','legacy','cross_dev')),
    *(f'ceilings/{v}.lock' for v in ('article','search')),
    *(f'reading/{v}/comparison.lock' for v in ('M','J')))


def utc(x):
    v=datetime.fromisoformat(x)
    require(v.tzinfo is not None,'Missing timestamp offset')
    return v


def record(path):
    f=read(path)
    utc(f['utc'])
    return dict(sha256=sha(path),utc=f['utc'])


def series_digest(paths):
    """Read independent files concurrently. ThreadPoolExecutor.map retains the input order."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        return object_sha(list(pool.map(sha,paths)))


def snap(name):
    root=RUN/'dc'/name
    info,fp=metadata(name)
    num=info['packets']
    anchor=read(root/'input.lock.json')
    check=read(root/'DC.lock.json')
    require(anchor['spec']['plan']==fp and anchor['n']==num==len(read_dc(name)) and
            check['stage']==sha(root/'input.lock.json') and anchor['sources']==bind(anchor['sources']),
            'Invalid input lock '+name)
    receipt=record(root/'DC.lock.json')
    signals={}
    last=utc(anchor['utc'])
    for k in SIGNALS:
        spec=read(root/k/'lock.json')
        header=record(root/k/'lock.json')
        require(check['seals'][k]==header['sha256'] and spec['stage']==check['stage']
                and spec['n']==num and spec['seconds']>0,'Changed receipt '+name)
        entries=sorted((root/k/'journal').glob('*.json'))
        require(len(entries)==num+3 and [v.name for v in entries]==[f'{n:06d}.json' for n in range(num+3)]
            and series_digest(entries)==spec['records'],'Incomplete journal '+name)
        first=read(entries[0])
        final=read(entries[-1])
        require(last<=utc(first['utc'])<=utc(final['utc'])<=utc(header['utc'])
             and all(x['stage']==check['stage'] for x in (first,final))
             and all(v==final['value'][key] for key,v in first['value'].items() if key!='id'),
             'Timing or repeated sentinel mismatch '+name+' '+k)
        last=utc(header['utc'])
        signals[k]=dict(first=first['utc'],last=final['utc'],seconds=spec['seconds'],
                        records=spec['records'],**header)
    require(last<=utc(receipt['utc']),'Premature measurement lock')
    return dict(n=num,rows=info['n'],signals=signals,plan=fp,
                registered=info['utc'],input=check['stage'],measured=receipt)


def ranking(name):
    root=RUN/'rank'/name
    receipt=record(root/'sealed.json')
    info=read(root/'sealed.json')
    start=read(root/'input.lock.json')
    files=sorted((root/'journal').glob('*.json'))
    require(info['source']==sha(root/'input.lock.json') and info['outputs']==sha(root/'choices.json')
        and len(files)==info['n']+4 and series_digest(files)==info['records']
        and start['code']==bind(start['code']),'Segment scoring drift')
    return dict(**receipt,started=start['utc'],n=info['n'],passages=info['passages'],
                changed=info['changed'],seconds=info['seconds'],deferred=info['deferred'])


def ordered(files,panels,rank):
    def check(*keys):
        times=[utc(files[k]['utc']) for k in keys]
        require(times==sorted(times),'Unexpected order '+','.join(keys))
    check('method/plan','method/fit','method/selected')
    for panel in ('cross_test','numeric','speech'):
        check('method/ordering.lock','predictions/'+panel+'.lock','comparisons/'+panel+'.lock',
              'method/ordering.results.lock')
    check('audit/shuffle.lock','audit/answers.lock','audit/join.lock','lineage/old.lock')
    check('lineage/old.lock','traces/analysis.lock','traces/units.lock')
    check('reading/M/selection','reading/M/input.lock','reading/M/ratings.lock',
          'comparisons/masked.lock','reading/M/comparison.lock')
    check('reading/J/selection','witness/plan','witness/budget.lock','reading/J/input.lock',
          'reading/J/ratings.lock','witness/input.lock','witness/answers.lock',
          'reading/J/comparison.lock','witness/comparison.lock','witness/budget-results.lock')
    check('witness/answers.lock','witness/predictions.lock','witness/comparison.lock')
    require(set(EXAMS)==set(CRITICAL),'Panel list drift')
    origin=utc(files['method/plan']['utc'])
    freeze=utc(files['method/selected']['utc'])
    for name in RAW:
        recorded=utc(rank[name]['started'])
        require(utc(files['raw-pools/'+name+'/plan']['utc'])<=origin<=recorded and
            utc(rank[name]['utc'])<=utc(panels[name]['registered']),'Unregistered passage scoring')
    for name in ('fit','cal','cross_dev','cross_dev_controls'):
        require(origin<=utc(panels[name]['signals']['baseline']['first']) and
                utc(panels[name]['measured']['utc'])<=freeze,'Incorrect development sequence')
    for name in CRITICAL:
        predictions(name)
        lock='predictions/'+name+'.lock'
        check('method/selected',lock,'comparisons/'+name+'.lock')
        if name in ('article','search'):
            require(freeze<=utc(rank[name]['started']),'Test material scoring before decision freeze')
            check('witness/answers.lock','review20/packet.lock','witness/backing.lock',lock,
                  'reading/J/comparison.lock')
            check('ceilings/plan',lock,'comparisons/'+name+'.lock','ceilings/'+name+'.lock')
        for k in ([name] if name in RAW else [name,name+'_controls']):
            require(freeze<=utc(panels[k]['signals']['baseline']['first']) and
                    utc(panels[k]['measured']['utc'])<=utc(files[lock]['utc']),
                    'Test result timing '+name)
    check('method/selected','reading/atoms/input.lock','reading/atoms/ratings.lock',
          'comparisons/atomic.outputs.lock','comparisons/atomic.lock')
    check('reading/atoms/ratings.lock','comparisons/atomic.outputs.lock',
          'comparisons/ledger.outputs.lock','comparisons/ledger.lock')
    check('comparisons/numeric.lock','comparisons/formats.outputs.lock','comparisons/formats.lock')
    for name in ('formats','formats_controls'):
        require(max(utc(files['comparisons/'+k+'.lock']['utc'])
                    for k in ('article','search','numeric'))<=utc(panels[name]['registered'])
            <=utc(panels[name]['signals']['baseline']['first'])
            <=utc(panels[name]['measured']['utc'])<=utc(files['comparisons/formats.outputs.lock']['utc']),
            'Unexpected order for exploratory representation checks')
    require(read(RUN/'comparisons/formats.lock.json')['summary']==sha(OUT/'formats.json'),
            'Wrong unit representation summary')
    for name in ('ledger','ledger_controls'):
        require(utc(files['reading/atoms/ratings.lock']['utc'])<=utc(panels[name]['registered'])
                and utc(panels[name]['measured']['utc'])<=utc(files['comparisons/ledger.outputs.lock']['utc']),
                'Incorrect fiscal control order')
    for name in ('atomic','atomic_controls'):
        require(utc(files['reading/atoms/ratings.lock']['utc'])<=utc(panels[name]['signals']['baseline']['first'])
                and utc(panels[name]['measured']['utc'])<=utc(files['comparisons/atomic.outputs.lock']['utc']),
                'Incorrect atomic replay order')
    for name in ('guided','guided_controls'):
        require(utc(files['witness/answers.lock']['utc'])<=utc(panels[name]['registered']) and
                utc(panels[name]['measured']['utc'])<=utc(files['witness/predictions.lock']['utc']),
                'New reading timing')
    check('comparisons/search.lock','lineage/search.analysis.lock')
    check('feedback/inputs.lock','comparisons/legacy.lock','feedback/results.lock')
    check('feedback/inputs.lock','feedback/removal.lock','feedback/deletion.lock')


def models():
    base=BASE/'direct_20261214'
    info={}
    for signal in ('baseline','Q4','R4','NLI'):
        p=base/(signal+'.json')
        r=read(p)
        settings=r.get('model',r.get('checkpoint'))
        if signal=='baseline':
            item=dict(id=settings['model_id'],revision=settings['model_revision'],
                dtype=settings['dtype'],attention=settings['sdpa_backend'],sample=settings['do_sample'])
        else:
            item=dict(id=settings['repo_id'],revision=settings['revision'],dtype=r['dtype'])
            if signal in ('Q4','R4'):
                item.update(position=r['position'],thinking=r['thinking'],generation=r['generation'])
        info[signal]=dict(**item,packages=r['packages'],sha256=sha(p))
    return info

def layer_chronology(panels):
    """Check the extra on-device equality tests against the individual journals."""
    from . import layerwise as lw
    reg=lw.register(False)
    file=lw.HERE/'pilot.json'
    used=[]
    for k in panels:
        p=RUN/'dc'/k/'newer'/'journal'/'000000.json'
        if read(p).get('execution')=='layerwise-single':
            used.append(k)
    meta=dict(plan=record(lw.HERE/'plan.json'),used=used,groups={})
    if not file.exists():
        require(not used,'Grouped measurement without an equivalence check')
        return meta
    cert=read(file)
    require(reg==cert['start'] and lw.admitted()[0]==sha(file),'Invalid pilot')
    meta['pilot']=dict(**record(file),n=cert['n'],reference_rows=len(cert['groups']),
                 seconds=sum(r['duration'] for r in cert['groups']),
                 serial_seconds=sum(r['reference_time'] for r in cert['groups']),
                 max_allocated=max(r['peak'] for r in cert['groups']))
    require(utc(meta['plan']['utc'])<=utc(cert['utc']),'Unregistered reader scheduling')
    for name in used:
        require(name in lw.TARGETS,'Reference group modified')
        root=lw.HERE/name
        folder=RUN/'dc'/name
        groups=read(root/'reviewed.json')
        proof=read(root/'sealed.json')
        request=read(root/'request.json')
        m=panels[name]
        signal=m['signals']['newer']
        require(request['pilot']==sha(file) and request['stage']==m['input'] and
                groups['request']==sha(root/'request.json') and
                proof['reviewed']==sha(root/'reviewed.json') and proof['measured']==signal['sha256']
                and groups['rows']==m['n']+3 and groups['checked']==len(request['spots'])
                and groups['checked']>=4,'Reader receipts missing '+name)
        series=sorted((root/'chunks').glob('*.json'))
        require(len(series)==groups['groups'] and series_digest(series)==groups['digest'],
                'Unexpected grouped records')
        require(utc(cert['utc'])<=utc(request['utc'])<=utc(signal['first'])<=utc(signal['last'])
                <=utc(groups['utc'])<=utc(signal['utc'])<=utc(proof['utc'])<=utc(m['measured']['utc']),
                'Incorrect order for group checks '+name)
        meta['groups'][name]=dict(**record(root/'sealed.json'),inputs=groups['rows'],
              checked=groups['checked'],chunks=groups['groups'],seconds=groups['seconds'],
              reference_seconds=groups['reference_seconds'],chunks_sha=groups['digest'],
              request=groups['request'],reviewed=proof['reviewed'])
    return meta


def transport_chronology(panels):
    """Include each paired speed trial, even if the flags are not adopted."""
    from . import transport as tx
    fp=tx.plan(False)
    reg=tx.HERE/'plan.json'
    meta=dict(plan=record(reg),trials={},used={})
    for key in (tx.D,tx.Q):
        trial=tx.HERE/(key+'.json')
        if trial.exists():
            d,digest=tx.admitted(key)
            gs=d['groups']
            require(d['plan']==fp and utc(d['utc'])>=utc(meta['plan']['utc']),
                    'Late placement policy')
            meta['trials'][key]=dict(sha256=digest,utc=d['utc'],n=d['groups'][-1]['i']+
                (1 if key==tx.D else tx.lw.N),accepted=d['accepted'],moves=sum(g['moves'] for g in gs),
                pairs=len(gs),original=sum(g['original'] for g in gs),fast=sum(g['fast'] for g in gs),
                after_warmup={k:sum(g[k] for g in gs[1:]) for k in ('original','fast')})
        meta['used'][key]={}
        for name,info in panels.items():
            root=tx.HERE/key/name
            seal=root/'sealed.json'
            signal=info['signals'][key]
            first=RUN/'dc'/name/key/'journal/000000.json'
            if key==tx.D:
                queued=read(first).get('execution')=='queued-single'
            else:
                group=tx.lw.HERE/name/'chunks/000000.json'
                queued=group.exists() and 'transfer_request' in read(group)
            require(queued==seal.exists(),'Unregistered placement treatment')
            if not queued:
                continue
            require(key in meta['trials'] and meta['trials'][key]['accepted'] and
                    name in tx.ELIGIBLE[key],'Unapproved placement optimization')
            request=root/'request.json'
            review=root/'reviewed.json'
            r,z,g=read(request),read(review),read(seal)
            require(r['pilot']==meta['trials'][key]['sha256'] and r['name']==name
                and r['signal']==key and r['stage']==info['input'] and z['request']==sha(request)
                and g['reviewed']==sha(review) and g['measured']==signal['sha256']
                and z['moves']>0 and z['rows']==r['rows']==info['n']+3
                and z['checked']==len(r['spots']) and z['reference_seconds']>0,
                'Missing transfer confirmations')
            if key==tx.D:
                traces=sorted((root/'steps').glob('*.json'))
                require(len(traces)==z['rows'] and series_digest(traces)==z['checks'],
                        'Inconsistent direct checks')
            else:
                require(g['layered']==sha(tx.lw.HERE/name/'sealed.json')
                    and z['checks']==read(tx.lw.HERE/name/'reviewed.json')['digest'],
                    'Reader speed checks separated from inference')
            require(utc(meta['trials'][key]['utc'])<=utc(r['utc'])<=utc(signal['first'])
                <=utc(signal['last'])<=utc(z['utc'])<=utc(signal['utc'])<=utc(g['utc'])
                <=utc(info['measured']['utc']),'Incorrect order in transfer timeline')
            meta['used'][key][name]=dict(**record(seal),inputs=z['rows'],checked=z['checked'],
                moves=z['moves'],reference_seconds=z['reference_seconds'],request=z['request'],
                reviewed=g['reviewed'],checks=z['checks'])
    return meta


def inventory(create):
    _,cfg,reg=frozen()
    files={k:record(RUN/(k+'.json')) for k in TIMEFILES}
    require(reg==files['method/selected']['sha256'],'Chosen system mismatch')
    panels={}
    for k in PANELS:
        panels[k]=snap(k)
        print(k,panels[k]['n'],flush=True)
    rank={k:ranking(k) for k in RAW}
    ordered(files,panels,rank)
    schedule=layer_chronology(panels)
    task_times={v:math.fsum(d['signals'][v]['seconds'] for d in panels.values()) for v in SIGNALS}
    task_times['rank']=math.fsum(v['seconds'] for v in rank.values())
    main_cases=sum(v['n'] for v in panels.values())
    total=dict(model_inputs=main_cases,panels=len(panels),stages=len(panels)*len(SIGNALS),
        records=len(files),passages=sum(c['passages'] for c in rank.values()),
        seconds=task_times,hours=math.fsum(task_times.values())/3600)
    print('Bound receipts',total)
    doc=dict(schema='grounding.v1',events=files,measurements=panels,ranking=rank,total=total,
        layer_schedule=schedule,parameter_transfers=transport_chronology(panels),
        model=models(),selected=cfg,numpy=version('numpy'),python=platform.python_version())
    write_value(OUT/'receipts.json',doc,create)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('verb',choices=('save','verify'))
    inventory(parser.parse_args().verb=='save')
