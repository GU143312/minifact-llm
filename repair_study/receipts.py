"""Audit the local order, panel boundaries, dependency chain and measured compute."""
from argparse import ArgumentParser
from collections import Counter
from datetime import datetime
import math
from record_study import reader
from . import train,predict,large,ledger,features,preflight,merge,views
from .shared import OUT,ROOT,PRIOR_CODE,GROUPS,TRAIN,RUN,sha,code,save,stamp,read,need,locked

PROGRAMS=('receipts.py','train.py','predict.py','features.py','large.py','paged.py',
          'preflight.py','ledger.py','record_study/models.json','direct_study/models.json','record_study/reader.py','merge.py','views.py')
DESIGNS=(*train.BIND,'NUMERIC_PLAN.md','BLIND_PLAN.md','WITHDRAW.md','CENSUS_PLAN.md',
         'FOCUS_PLAN.md','RESERVE_PLAN.md','SWAP_PLAN.md','REVIEW.md','GAP_PLAN.md','REFERENCE_PLAN.md','BOUNDARY_PLAN.md')
SAMPLE=RUN/'sample'/'plan.json'


def date(path):
    value=read(path)['utc']
    need(datetime.fromisoformat(value).utcoffset().total_seconds()==0,'Non-UTC experiment time')
    return value


def record(path):
    data,digest=locked(path)
    return dict(time=date(path),digest=digest),data


def before(*marks):
    times=[datetime.fromisoformat(v['time']) for v in marks]
    need(times==sorted(times),'Invalid study chronology')


def timeline():
    checkpoints={
        'sample':'sample/plan','base':'plan','search':'retrieval/search.lock',
        'windows':'retrieval/spans.lock','fit_reranker':'rank/plan','reranked':'rank/end',
        'scales':'weights','check_four':'checks/q35_4','check_nine':'checks/q35_9','bounded':'checks/paged',
        'source_tables':'statistics/plan','table_inputs':'numeric/plan','table_program':'statistics/binding/plan',
        'human_forms':'human/ready','cut_draw':'withheld/sample','cut_open':'withheld/plan',
        'cut_read':'withheld/end','simulated':'switches/plan',
        'boundary_plan':'boundary_plan','boundary':'outcomes/boundary',
        'extras':'supplementary','specified_plan':'specified/plan','specified_end':'specified/end',
        'specified':'outcomes/reference','development':'learn/plan','choice':'learn/selection','trained':'learn/trained',
        'all_predicted':'predictions/sealed','news_join':'outcomes/ledger','statistics':'outcomes/news',
        'readings':'outcomes/readings','census':'outcomes/census','reserve':'outcomes/reserve','limits':'outcomes/gaps',
        'four_cell':'outcomes/focus','cut_predicted':'withheld/sealed','cut_report':'withheld/summary',
        'numeric':'outcomes/numbers','switch_predicted':'switches/sealed','switch_report':'switches/outcome',
        'exports':'outcomes/exports','offline':'outcomes/pages'}
    for name in predict.STAGES:
        checkpoints['predicted_'+name]='predictions/'+name+'/plan'
    for name in GROUPS:
        for src in ('expanded_','both_'):
            checkpoints[src+name]='inputs/'+src+name+'/plan'
    sequence=[]
    readings={}
    for source,names in [('blind',['ask','one','two','all']),('census',['first','second']),
                         ('reserve',['left','right'])]:
        for n in names:
            for f in ('plan','end'):
                label=n+'_'+f
                checkpoints[label]=source+'/'+n+'/'+f
                sequence.append(label)
            item=read(RUN/source/n/'end.json')['data']
            readings[n]={k:item[k] for k in ('n','citations')}
            need(item['plan']==sha(RUN/source/n/'plan.json'),'Wrong reading plan')
    need([r['n'] for r in readings.values()]==[400,400,400,440,480,528,624,624] and
         readings['ask']['citations']==1372,'Unplanned readings')
    time={k:record(RUN/(s+'.json'))[0] for k,s in checkpoints.items()}
    def chronological(*keys):
        before(*(time[k] for k in keys))
    chronological('sample','base','search','windows','fit_reranker','reranked','one_plan')
    chronological('sample','source_tables','table_inputs','table_program','development')
    chronological('scales','check_four','check_nine','bounded','development')
    chronological('sample',*sequence,'simulated','extras','boundary_plan','development','choice','trained')
    chronological('all_end','cut_draw','cut_open','cut_read','first_plan')
    chronological('ask_end','human_forms','development')
    for name in GROUPS:
        chronological('reranked','expanded_'+name,'both_'+name,'one_plan')
    for panel in predict.STAGES:
        chronological('trained','predicted_'+panel,'all_predicted')
    for k in ['numeric','news_join','cut_predicted','switch_predicted']:
        chronological('all_predicted',k)
    chronological('all_predicted','specified_plan','specified_end','news_join','specified','offline')
    chronological('cut_predicted','cut_report','offline')
    chronological('switch_predicted','switch_report','offline')
    chronological('news_join','census','reserve','limits','offline')
    chronological('exports','boundary','offline')
    chronological('specified','boundary')
    for k in ['statistics','readings','four_cell','exports']:
        chronological('news_join',k)
    for panel in large.PANELS:
        last=record(large.AREA/panel/'end.json')[0]
        before(time['bounded'],last,time['development'])
        for form in ('q4','q9'):
            mark=record(features.AREA/panel/form/'plan.json')[0]
            before(mark,time['development'])
            if form=='q9':
                before(last,mark)
    return dict(sorted(time.items(),key=lambda p:p[1]['time'])),readings


def jobs():
    types=['bge','xnli','newer','vectors']
    declared={name:types+['baseline'] for name in GROUPS}
    declared.update({'wide_'+n:['bge'] for n in ('fit','cal',*GROUPS)})
    for n in (*TRAIN,*GROUPS):
        optional=['baseline'] if n in GROUPS else []
        declared['expanded_'+n]=types+optional
        declared['both_'+n]=['newer']+optional
    for n in ('numeric','swap','withdraw'):
        declared[n]=types+(['baseline'] if n!='withdraw' else [])
    for tag in (*large.PANELS,*large.DIAGNOSTICS):
        if tag.startswith('probe_'):
            declared[tag]=['newer']
    todo={(g,name):RUN/'runs'/g/name for g,names in declared.items() for name in names}
    targets={f.parent for f in (RUN/'runs').glob('*/*/end.json')}
    for k in ('continuation','large'):
        targets.update(f.parent for f in (RUN/k).glob('*/end.json'))
        for tag in (*large.PANELS,*large.DIAGNOSTICS):
            todo[tag,k]=RUN/k/tag
    return todo,targets


def job(panel,operation,folder):
    end,r=record(folder/'end.json')
    observed=dict(panel=panel,stage=operation,n=r['n'],end=end['time'],sha256=end['digest'])
    need(r['n']>0,'Empty job')
    if operation=='vectors':
        return observed
    begin,p=record(folder/'plan.json')
    before(begin,end)
    need(r['plan']==begin['digest'] and r['seconds']>0,'Untracked job')
    observed.update(start=begin['time'],seconds=round(r['seconds'],6))
    if operation in ('bge','xnli'):
        observed['overlength_batches']=r['overlength_batches']
    else:
        observed['checks']=r['checks']
        need(r['checks']>0,'No deterministic replay')
    if 'checking' in r:
        observed['control_seconds']=round(r['checking'],6)
    if operation=='large':
        observed['peak']=r['peak']
        observed['modes']=p['modes']
    if 'session' in r:
        session,session_record=record(folder/'session.json')
        before(begin,session,end)
        need(session['digest']==r['session'] and session_record['plan']==begin['digest'],'Session changed')
    return observed


def inventory():
    todo,actual=jobs()
    need(set(todo.values())==actual,'Missing or unexpected measurement')
    items=[job(g,k,p) for (g,k),p in sorted(todo.items())]
    stages={}
    for k in sorted({r['stage'] for r in items}):
        rows=[r for r in items if r['stage']==k]
        data=dict(panels=len(rows),n=sum(x['n'] for x in rows))
        for name in ('seconds','checks','control_seconds','overlength_batches'):
            if name in rows[0]:
                data[name]=round(sum(r[name] for r in rows),6)
        stages[k]=data
    return items,stages


def configuration():
    sources=read(PRIOR_CODE/'models.json')
    direct=read(ROOT/'direct_study/models.json')
    d=locked(RUN/'runs/late/baseline/plan.json')[0]
    config={name:dict(model=v['name'],revision=v['revision']) for name,v in sources.items()}
    config['D']=dict(model=d['config']['model_id'],revision=d['config']['model_revision'])
    trials={}
    for f in ('q35_4','q35_9'):
        cfg=direct[f]
        config[f]=dict(model=cfg['repo_id'],revision=cfg['revision'])
        p,sig=preflight.certificate(f)
        trials[f]={k:p[k] for k in ('n','checked','tokens','grouped','reverse','serial_seconds',
                                       'readings','keep','projection','versions','gpu')}
        trials[f]['proof']=sig
    paged,ref=locked(RUN/'checks/paged.json')
    need(paged['baseline']==trials['q35_9']['proof'] and
         paged['readings']==trials['q35_9']['readings'],'Incomplete memory check')
    trials['bounded']={k:paged[k] for k in ('n','peak_rss','grouped','reverse','cache','limit','single_seconds')}
    trials['bounded']['proof']=ref
    return dict(specs=config,baseline=d['config'],versions=d['versions'],
                rank=locked(RUN/'rank/plan.json')[0]['environment'],measurements=trials)


def population():
    panels,proof=ledger.tables()
    totals={}
    for name,rows in panels.items():
        counts=Counter(r['part'] for r in rows)
        need(counts=={'balanced':400,'risk':200,'unknown':120},'Wrong panel size')
        totals[name]=dict(n=len(rows),counts=counts,years=Counter(str(r['year']) for r in rows),
                          domain=Counter(r['domain'] for r in rows),
                          pairs=len({r['pair'] for r in rows if r['pair']}))
    return totals,proof


def top_state(obs,ids,selected):
    values=obs['lp']
    need(tuple(values)==tuple(ids)==reader.TOKENS,'Token alphabet changed')
    best=max(values,key=values.get)
    need(selected=='SRU'[reader.TOKENS.index(best)],'Incorrect restricted readout')
    high=max(values.values())
    full=obs['top_id']
    if full in ids.values():
        actual=next(k for k,v in ids.items() if v==full)
        need(abs(values[actual]-high)<1.e-5 and abs(obs['top_lp']-high)<1.e-5,'Inconsistent top')
        status='identical' if best==actual else 'tied'
    else:
        need(obs['top_lp']>=high-1.e-5,'Unconstrained maximum below label')
        status='outside'
    return status,list(values.values()).count(high)>1,math.fsum(math.exp(v) for v in values.values())


def format_audit():
    # A first token outside the three candidates need not produce an invalid full answer.
    result={}
    for n in GROUPS:
        name='both_'+n
        documents,_=views.select(n,'J')
        raw,measured=merge.measure(name)
        larger,peer=large.collect(name)
        modes=large.order()[0]
        large.match(raw,larger,modes)
        four=locked(RUN/'runs'/name/'newer/session.json')[0]['meta']['label_ids']
        nine=locked(RUN/'checks/q35_9.json')[0]['metadata']['label_ids']
        need(four==nine,'Different labels')
        pred,sig=predict.locked_answers(n)
        need(pred.keys()==documents.keys(),'Missing assessment')
        summaries={}
        for tag,logs in (('joint',raw),('nine',larger)):
            for mode in modes:
                all_values=[]
                for uid,item in documents.items():
                    obs=logs[item['id']][mode]
                    y=pred[uid]['pred'][tag][mode]
                    all_values.append(top_state(obs,four,y))
                counts,ties,masses=zip(*all_values,strict=True)
                summaries[tag+'.'+mode]=dict(n=len(ties),choices=Counter(counts),label_ties=sum(ties),
                        mean_label_mass=round(math.fsum(masses)/len(ties),8))
        result[n]=dict(four=measured,nine=peer,predictions=sig,checks=summaries)
    return result


def run(make):
    sig=predict.barrier()
    rule,big,_,choice=train.chosen()
    timeline_data,panels=timeline()
    need(big and timeline_data['all_predicted']['digest']==sig and timeline_data['choice']['digest']==choice,
         'Inconsistent selection or data count')
    reports,proof=population()
    need(timeline_data['news_join']['digest']==proof,'Study and ledger differ')
    jobs_list,stages=inventory()
    data=dict(phase='repair_20261223',sample=reports,selection=rule,models=configuration(),
              protocols={k:sha(OUT/k) for k in DESIGNS},screening=sha(OUT/'screening.json'),
              timeline=timeline_data,readings=panels,measurements=jobs_list,totals=stages,format_audit=format_audit())
    out=save(OUT/'receipts.json',data,make)
    return stamp(ledger.HERE/'operations.json',dict(code=code(*PROGRAMS),source=proof,public=out),make)


if __name__=='__main__':
    p=ArgumentParser()
    p.add_argument('mode',choices=('create','verify'))
    print(run(p.parse_args().mode=='create'))
