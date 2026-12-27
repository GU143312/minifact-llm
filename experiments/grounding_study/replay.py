"""Replay every experimental table from the de-identified local release without model files."""
import argparse
import csv
import io
from collections import Counter
from .core import OUT,RUN,require,read,keyed,sha
from .export import (OUTPUTS,FULL,READERS,CHECKS,MODELS,DATASETS,SCHEME,FIRST,REST,
                     safe,write_value,write_blob)
from .assessment import totals
from . import relation_eval,news_eval,intervention,readthrough,repair,attribution,guided,budget,ceilings


def unpack(v,methods):
    require(len(v)==len(methods) and set(v)<=set('SRUX'),'Malformed verdict string')
    return dict(zip(methods,v,strict=True))


def source(name):
    require(name in OUTPUTS,'Unknown table')
    data=read(OUT/(name+'.json'))
    safe(data)
    require(data['name']==name and data['schema']==SCHEME and tuple(data['methods'])==FULL
        and tuple(data['base'])==READERS and tuple(data['review'])==MODELS,'Wrong layout')
    if 'rows' in data:
        keyed(data['rows'])
        if name!='readings':
            for r in data['rows']:
                r['votes']={k:unpack(v,READERS if name in DATASETS and k not in ('lex','focus','sham')
                    else FULL) for k,v in r['votes'].items()}
                if 'hidden' in r:
                    r['hidden']={k:unpack(v,READERS) for k,v in r['hidden'].items()}
    return data


def rebuild_news(data):
    rows=data['rows']
    report={}
    for panel in ('balanced','risk'):
        subset=[r for r in rows if r['panel']==panel]
        report[panel]=news_eval.summarize(subset,panel=='balanced')
    require(len(rows)==600 and data['policies']==list(ceilings.POLICIES),'Scope changed')
    points=[dict(score=r['rank'],keep=r['keep'],truth=r['truth'],panel=r['panel'],
                 d=[r['votes'][k]['D'] for k in ('lex','focus')]) for r in rows]
    limits=dict(chosen=data['chosen'],**ceilings.summarize(points))
    out=dict(report=report,passed_numerical=all(v['passed_numerical'] for v in report.values()),
             ceilings=limits)
    if data['name']=='search':
        from .lineage import subset,counts
        samples=[dict(r,category=r['family']) for r in rows]
        ballots={m+'_'+v:{r['id']:r['votes'][v][m] for r in rows}
                 for m in news_eval.PRIMARY for v in ('lex','focus')}
        output={k:subset([r for r in samples if r['panel']==k],ballots) for k in report}
        out.update(lineage=dict(scores=output,categories=counts(samples)))
    return out


def rebuild_matched(data):
    rows=data['rows']
    values=[r['votes'] for r in rows]
    summary={}
    for m in (*READERS,'X','raw','no_edit','equal','passage','statement'):
        first=intervention.assess(rows,m,values,False)
        later=intervention.assess(rows,m,values,True)
        first['effect'].update(later['effect'])
        first.update(lost=later['lost'],position=later['position'])
        summary[m]=first
    y=[r['truth'] for r in rows]
    hidden={m:{k:totals(y,[r['hidden'][k][m] for r in rows])
               for k in (*FIRST,*REST)} for m in READERS}
    return dict(summary=summary,masked=hidden)


def rebuild_controls(data):
    fn=dict(numeric=relation_eval.numeric,speech=relation_eval.speech,
            cross_test=relation_eval.crossed,cross_dev=relation_eval.crossed)
    rows=data['rows']
    return {m:fn[data['name']](rows,m) for m in FULL}


def rebuild_readings(data):
    rows=data['rows']
    for r in rows:
        for item in r['views'].values():
            item['votes']=unpack(item['votes'],MODELS)
    early={}
    later={}
    sensitivity={}
    for name,keys in [('matched',('more','plus','review')),('article',('lex','focus')),
                       ('search',('lex','focus'))]:
        sample=[r for r in rows if r['group']==name]
        require(len(sample)==(48 if name=='matched' else 100),'Reading count changed')
        states={k:readthrough.statistics(sample,k,MODELS) for k in keys}
        changes={a+'_'+b:readthrough.shift(sample,a,b,MODELS) for i,a in enumerate(keys) for b in keys[i+1:]}
        early[name]=dict(views=states,transitions=changes,split=dict(Counter(r['panel'] for r in sample)))
        if name!='matched':
            later[name]=guided.summarize(sample)
            sensitivity[name]={k:budget.analyse(sample,k,name) for k in ('balanced','risk')}
    return dict(blind=early,expanded=later,budget=sensitivity)


def rebuild_supplement(data):
    audit=data['audit']
    gaps=[v for v in audit if v['gap']]
    changes=dict(Counter(r['previous']+r['whole'] for r in audit))
    require(len(audit)==80 and len(gaps)==32 and all(v['truth']=='R' for v in gaps),
            'Wrong gaps')
    for v in gaps:
        for record in v['tests'].values():
            record['votes']={k:unpack(w,FULL) for k,w in record['votes'].items()}
    cases=[v['tests'] for v in gaps]
    refs=dict(blind=dict(Counter(r['whole'] for r in gaps)),
              traced=dict(Counter(r['review']['whole'] for r in gaps)),
              joint=dict(Counter(r['review']['whole']+r['review']['content'] for r in gaps)),
              strengths=dict(Counter(r['review']['strength'] for r in gaps)))
    results={}
    for m in FULL:
        raw=[t['raw'] for t in cases]
        q=[t for t in raw if t['label']!='A']
        source={k:totals(['R']*32,[r['votes'][k][m] for r in raw]) for k in repair.LAYERS}
        whole=totals([r['label'] for r in q],[r['votes']['full'][m] for r in q])
        out=dict(source=source,whole=whole)
        for k,s in [('all',repair.PROBES),('linked',('statement','content')),
                    *[(v,(v,)) for v in repair.PROBES]]:
            items=[v['tests'] for v in gaps if v['review']['scope'] in s]
            if items:
                out[k]=repair.control(items,m)
        results[m]=out
    units={}
    for r in data['units']:
        r['votes']={k:unpack(v,FULL) for k,v in r['votes'].items()}
    for k,u in [('all',repair.PROBES),('linked',('statement','content')),('adjacent',('related',))]:
        group=[r for r in data['units'] if r['scope'] in u]
        units[k]={m:attribution.tally(group,m) for m in FULL}
    return dict(agreement=changes,refs=refs,repair=results,units=units,
                checks=data['checks'],legacy=data['legacy'],old_labels=data['old_labels'],
                old_scores=data['old_scores'])


def rebuild(name):
    data=source(name)
    if name in DATASETS:
        return rebuild_news(data)
    if name in CHECKS:
        return rebuild_controls(data)
    return dict(matched=rebuild_matched,readings=rebuild_readings,
                supplement=rebuild_supplement)[name](data)


def compare_origin(name,obj):
    """Optional end-to-end equality against private, verified score sheets."""
    from .export import result,verified
    def same(x,y):
        require(x==y,'Private comparison differs '+name)
    if name in CHECKS:
        same(obj,result(name)['summary'])
    if name in DATASETS:
        orig=result(name)
        same(obj['passed_numerical'],orig['passed_numerical'])
        for k,r in obj['report'].items():
            a=orig['report'][k]
            same({i:v for i,v in r.items() if i!='slices'},
                 {i:v for i,v in a.items() if i!='slices'})
            def mapped(v):
                idx=source(name)['rows']
                orig_rows=orig['rows']
                mapping={}
                for key in ('cluster','domain'):
                    if key not in idx[0]:
                        continue
                    for old,new in zip(orig_rows,idx,strict=True):
                        oldkey=key+'='+str(old[key])
                        newkey=key+'='+str(new[key])
                        require(mapping.setdefault(oldkey,newkey)==newkey,'Broken anonymous grouping')
                return {mapping.get(key,key):w for key,w in v.items()}
            same(r['slices'],mapped(a['slices']))
        same(obj['ceilings'],verified(RUN/'ceilings'/(name+'.json')))
        if name=='search':
            old=verified(RUN/'lineage/search.analysis.json')
            same(obj['lineage'],{k:old[k] for k in obj['lineage']})
    if name=='matched':
        joined=result('masked')
        same(obj['masked'],joined['masked'])
        for key,r in joined['summary'].items():
            same(obj['summary'][key],r)
        for field in ('matched','position'):
            for key,r in result(field)['summary'].items():
                mix=obj['summary'][key]
                for k,s in r.items():
                    if k in ('effect','overall'):
                        same({t:mix[k][t] for t in s},s)
                    else:
                        same(mix[k],s)
    if name=='readings':
        for alias in ('J','M'):
            early=verified(RUN/'reading'/alias/'comparison.json','records')['results']
            same({k:obj['blind'][k] for k in early},early)
        same(obj['expanded'],verified(RUN/'witness/comparison.json','records')['results'])
        f=RUN/'witness/budget.json'
        same(sha(f),read(RUN/'witness/budget-results.lock.json')['payload'])
        same(obj['budget'],read(f)['results'])
    if name=='supplement':
        same(obj['legacy'],result('legacy')['summary'])
        same(obj['repair'],verified(RUN/'traces/analysis.json')['results'])
        same(obj['units'],verified(RUN/'traces/units.json')['summary'])


def table(data):
    rows=[]
    def add(name,section,view,m,ref,n):
        p=n['confusion']
        row=dict(study=name,panel=section,view=view,method=m,reference=ref,
             n=n['n'],supported=n['s'],refuted=n['r'],insufficient=n['u'],
             correct=n['correct'] if n['s'] else '',
             accuracy=round(n['correct']/n['n'],6) if n['s'] and ref=='source' else '',
             false_as_true=n['strict'] if n['r'] else '',
             all_missed=n['missed'] if n['r'] else '',true_as_false=n['fp'] if n['s'] else '',
             withheld=n['abstain'],invalid=n['invalid'],**p)
        rows.append(row)
    for name in DATASETS:
        for panel,v in data[name]['report'].items():
            for view,all_answers in v['summary'].items():
                for method,c in all_answers.items():
                    add(name,panel,view,method,'source',c)
    for method,v in data['matched']['summary'].items():
        for view,d in v['overall'].items():
            tag='source' if view not in ('bare','sham') else 'prior_only'
            add('matched','all',view,method,tag,d)
    for method,stats in data['matched']['masked'].items():
        for view,d in stats.items():
            add('matched','masked',view,method,'prior_only',d)
    for name in ('cross_dev','cross_test'):
        for method,table in data[name].items():
            for section,v in table.items():
                add(name,section,'quartet',method,'revision',v['summary'])
    for method,d in data['numeric'].items():
        for k,v in d.items():
            for view in ('single','first','last'):
                add('numeric',k,view,method,'constructed',v[view]['summary'])
            add('numeric',k,'other_scope',method,'constructed',v['wrong_scope'])
    for method,d in data['speech'].items():
        for k in ('quote','record'):
            for view in ('right','wrong'):
                add('speech',k,view,method,'constructed',d[k][view])
            for p in ('agreement','opposite'):
                for order in ('forward','reverse'):
                    add('speech',k,p+'_'+order,method,'constructed',d[k][p][order])
    sub=data['supplement']
    for method,d in sub['legacy'].items():
        for tier in ('tier1','tier2','tier3'):
            add('legacy',tier,'main',method,'agreement',d[tier])
        for k,n in d['source'].items():
            add('legacy','review80',k,method,'source',n)
        for k,n in d['reading'].items():
            add('legacy','review80',k,method,'first_agent',n)
    for method,d in sub['repair'].items():
        for view,v in d['source'].items():
            add('gaps','all',view,method,'source',v)
        add('gaps','unambiguous','full',method,'agent',d['whole'])
        for k in ('all','linked','statement','content','related'):
            add('probes',k,'full',method,'constructed',d[k]['full']['aligned'])
            for view in ('background','partial'):
                add('probes',k,view,method,'expected_insufficient',d[k][view]['insufficient'])
    h=data['readings']
    for name in ('matched',*DATASETS):
        group=h['blind' if name=='matched' else 'expanded'][name]
        for view,stats in group['views'].items():
            for method,v in stats['m'].items():
                for k in ('against_source','decision','retention','agent'):
                    if v[k]:
                        add('reading',name,view,method,k,v[k])
    for section,results in read(OUT/'feedback.json')['results'].items():
        for method,row in results.items():
            add('feedback',section,'main',method,'agreement',row)
    from .atom_eval import summarize as atomic_replay
    from .ledger import analyse as fiscal_replay
    a=read(OUT/'atomic.json')
    require(a['methods']==list(MODELS) and atomic_replay(a['rows'])==
            {k:a[k] for k in ('groups','units')},'Atomic figures changed')
    for panel,outputs in a['groups'].items():
        for method,q in outputs.items():
            for view,counts in q['source'].items():
                add('atomic',panel,view,method,'source',counts)
    for method,results in a['units'].items():
        for panel,result in results.items():
            if result['decision']:
                add('atomic_units',panel,'reviewed',method,'decision',result['decision'])
    sheet=read(OUT/'ledger.json')
    require(sheet['methods']==list(MODELS),'Financial control column drift')
    for i,method in enumerate(MODELS):
        require(fiscal_replay(sheet['rows'],i)==sheet['summary'][method],'Fiscal quantities changed')
        for view in ('plain','integer','scaled','outside'):
            cells=[(row['truth'][k],p[i]) for row in sheet['rows'] for k,p in row['votes'].items()
                   if k.startswith(view)]
            y,pred=zip(*cells,strict=True)
            add('ledger','fictional',view,method,'constructed',totals(y,pred))
    f=io.StringIO(newline='')
    writer=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue().encode('utf-8-sig')


def bundle(verb,names):
    partial=bool(names)
    raw={}
    for key in names or OUTPUTS:
        require(key in OUTPUTS,'Unknown table')
        block=rebuild(key)
        if verb in ('save','local'):
            compare_origin(key,block)
        print(key,'replayed',flush=True)
        raw[key]=block
    if partial:
        return raw
    write_value(OUT/'metrics.json',raw,verb=='save')
    write_blob(OUT/'scores.csv',table(raw),verb=='save')
    return raw


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('verb',choices=('save','verify','local'))
    parser.add_argument('names',nargs='*')
    opt=parser.parse_args()
    bundle(opt.verb,opt.names)
