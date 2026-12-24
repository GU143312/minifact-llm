"""Archived, agent-written record summaries. Never used for training or selection."""
from argparse import ArgumentParser
from collections import Counter
from .core import (RUN,OUT,require,read,sha,save,bind,stamp,labels,metadata,packet,Panel,
                   documents,uid,object_sha,keyed,VERDICT)
from .audit80 import FOLDER
from .views import ABSENT
from .core import EMPTY
from .candidate import READERS,TRIALS,variants
from .apply import observe,frozen
from .assessment import totals
from .relation_eval import pair_stats

METHODS=READERS+TRIALS
DIR=RUN/'traces'
LAYERS=('initial','background','partial','full','key_first','with_old')
PROBES=('statement','content','related')
INPUTS=['grounding_study/'+s+'.py' for s in
        ('core','audit80','repair','views','complements','apply','assessment','relation_eval')]
CONTRACT='8bb66adbd54c9d51d0f76f78309d52cf68812f5493b352d0bd90f1c2bb662041'


def expansion(x):
    (code,strength,kind,whole,inner,note,urls,context,other,key,scope,first,last,direction)=x
    require(strength in ('official','report','indirect','none') and
            kind in ('plain','speech','adjacent','negated','headline') and
            whole in ('S','R','U','A') and inner in ('S','R','U','A','-') and
            len(note)>8 and all(u.startswith('https://') for u in urls),'Bad coding '+code)
    if strength=='none':
        require(not urls and not any((context,other,key)) and whole=='U','Missing material changed')
    else:
        require(urls and len({context,other,key})==3 and
                all(v.endswith('.') and len(v)>20 for v in (context,other,key)),'Malformed note '+code)
    item=dict(code=code,strength=strength,kind=kind,whole=whole,content=inner,note=note,
              urls=urls,context=context,other=other,key=key,scope=scope)
    if scope in PROBES:
        require(first!=last and direction in ('S','R') and strength!='none' and
                first.endswith('.') and last.endswith('.'),'Wrong pair '+code)
        item.update(probe=first,answer=direction,opposite=last)
    else:
        require(scope=='-' and not (first or last or direction),'Unexpected field')
    return item


def batch(data):
    for x in data:
        row=expansion(x)
        require(len(row['code'])==3 and row['code'].startswith('B') and row['code'][1:].isdigit(),
                'Malformed case')
        save(DIR/'notes'/(row['code']+'.json'),row,True)
    print(len(data),'saved')


def versions(doc,r):
    context,rest,key=[r[k] for k in ('context','other','key')]
    given=doc['evidence']
    if r['strength']=='none':
        return {k:given for k in LAYERS}
    partial=context+' '+rest
    full=partial+' '+key
    require(len(full.split())<=147,'Unexpectedly long record')
    return dict(initial=given,background=[context],partial=[partial],full=[full],
                key_first=[key+' '+partial],with_old=[*given,full])


def source():
    require(read(RUN/'lineage/old.lock.json')['records']==sha(RUN/'lineage/old.json')
            and read(FOLDER/'shuffle.lock.json')['blind']==sha(FOLDER/'shuffle.json')
            and sha(RUN/'raw/ekard_2013.pdf')==CONTRACT,'Evidence file drift')
    wanted={r['code'] for r in read(RUN/'lineage/old.json') if r['gap']}
    refs=keyed(read(FOLDER/'shuffle.json'),'code')
    notes=keyed([read(p) for p in sorted((DIR/'notes').glob('B*.json'))],'code')
    require(set(notes)==wanted and len(notes)==32,'Missing or extra gap')
    return refs,notes


def build(write):
    docs,notes=source()
    panel=Panel('repair')
    ctrl=Panel('repair_controls')
    for code,r in notes.items():
        doc=docs[code]
        data=versions(doc,r)
        panel.add(doc['text'],data,id=uid('case',code),code=code,role='raw',label=r['whole'])
        if r['scope'] in PROBES:
            for role,y in [('probe',r['answer']),('opposite',{'S':'R','R':'S'}[r['answer']])]:
                panel.add(r[role],data,id=uid('case',code,role),code=code,role=role,label=y)
    for row in panel.packets.values():
        ctrl.add(row['text'],dict(bare=[EMPTY]),id=row['id'])
        other=packet(ABSENT,[p['answer'] for p in row['evidence']])
        require(ctrl.packets.setdefault(other['id'],other)==other,'Masked collision')
        ctrl.index[-1]['cases']['masked']=other['id']
    stats=dict(gaps=len(notes),availability=dict(Counter(v['strength'] for v in notes.values())),
        targets=dict(Counter(v['scope'] for v in notes.values())),
        full=len(panel.packets),controls=len(ctrl.packets),n=len(panel.index))
    parent=panel.commit(['repair','views','complements'],dict(coding=object_sha(notes),
        design=sha(OUT/'REPAIR.md'),registration=sha(RUN/'method/plan.json'),archive=CONTRACT,
        old=sha(RUN/'lineage/old.lock.json'),audit=sha(FOLDER/'join.lock.json'),
        files=bind(INPUTS)),stats,write)
    q=ctrl.commit(['repair','views','complements'],dict(parent=parent),stats,write)
    print(stats,parent,q,flush=True)


def control(groups,m):
    answers={}
    y=[v[k]['label'] for v in groups for k in ('probe','opposite')]
    for name in LAYERS:
        pred=[v[k]['votes'][name][m] for v in groups for k in ('probe','opposite')]
        pairs=[((y[i],pred[i]),(y[i+1],pred[i+1])) for i in range(0,len(y),2)]
        answers[name]=dict(pairs=pair_stats(pairs),n=len(y),
            votes=dict(Counter(pred)),aligned=totals(y,pred))
        if name in ('background','partial'):
            answers[name]['insufficient']=totals(['U']*len(y),pred)
    for layer in ('key_first','with_old'):
        a=[(v[k]['label'],v[k]['votes']['full'][m]) for v in groups for k in ('probe','opposite')]
        b=[(v[k]['label'],v[k]['votes'][layer][m]) for v in groups for k in ('probe','opposite')]
        answers['full_to_'+layer]=pair_stats(zip(a,b,strict=True),False)
    return answers


def evaluate(write):
    docs,notes=source()
    require(object_sha(notes)==metadata('repair')[0]['inputs']['coding'],'Unsealed notes')
    models,cfg,declared=frozen()
    values,fp=observe('repair',models)
    predictions={v['id']:variants(v,cfg) for v in values}
    cases={code:{} for code in notes}
    for r in labels('repair'):
        cases[r['code']][r['role']]=dict(label=r['label'],
            votes={k:predictions[pid] for k,pid in r['cases'].items()})
    from essential_study.core import RUN as prior
    old_file=prior/'compare/news/DC.json'
    require(sha(old_file)=='07396d31903ddef3c2c9fac9e35f2851087855ef30fef7401d5cb787e56dd7c9',
            'Baseline drift')
    previous=keyed(read(old_file))
    for item in read(FOLDER/'key.json'):
        if item['gap']:
            original=previous[item['original']]
            new=cases[item['code']]['raw']['votes']['initial']
            require(new['D']==VERDICT[original['baseline']] and
                    new['C']==VERDICT[original['experimental']],'Replay changed')
    results={}
    for m in METHODS:
        report={}
        raw=[t['raw'] for t in cases.values()]
        clear=[t for t in raw if t['label']!='A']
        report['source']={k:totals(['R']*32,[r['votes'][k][m] for r in raw]) for k in LAYERS}
        report['whole']=totals([r['label'] for r in clear],[r['votes']['full'][m] for r in clear])
        for name,scope in [('all',PROBES),('linked',('statement','content')),*[(s,(s,)) for s in PROBES]]:
            subset=[cases[k] for k,r in notes.items() if r['scope'] in scope]
            if subset:
                report[name]=control(subset,m)
        results[m]=report
        if m in (*READERS,'X'):
            print(m,'32 initial/full R',
                  [report['source'][k]['confusion']['RR'] for k in ('initial','full')],
                  'pairs',report['all']['full']['pairs']['both'],flush=True)
    payload=save(DIR/'analysis.json',dict(cases=cases,results=results),write)
    return stamp(DIR/'analysis.lock.json',dict(files=fp,code=bind(INPUTS),
        selected=declared,source=metadata('repair')[1],payload=payload),write)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('verb',choices=('freeze','check','seal','verify'))
    key=cli.parse_args().verb
    if key in ('freeze','check'):
        build(key=='freeze')
    else:
        print(evaluate(key=='seal'),flush=True)
