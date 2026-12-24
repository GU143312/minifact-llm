"""Regression only. Use the same English packets, historical labels and earlier task cues."""
from argparse import ArgumentParser
from collections import Counter
from essential_study import core as earlier
from essential_study.question import FOCUS
from .core import (OLD,RUN,OUT,Panel,packet,uid,sha,keyed,read,require,EMPTY,
                   labels,bind,metadata,save,stamp,VERDICT)
from .views import ABSENT
from .apply import frozen,observe
from .candidate import variants,READERS,TRIALS
from .assessment import totals

HISTORY=('dev','news','enriched')
CODE=['grounding_study/legacy.py','essential_study/core.py','essential_study/question.py']
PRIOR=dict(dev='b639ff6b57b5ebb2338f0d2b4bfe18aba13713a23957539130b06828cb0ac67b',
           news='07396d31903ddef3c2c9fac9e35f2851087855ef30fef7401d5cb787e56dd7c9',
           enriched='34884df838769aabe7c5a7474a035eb66ab59f9993534751b933b056277b10a8')


def register(panel,data):
    row={k:data[k] for k in ('text','context','evidence')}
    doc=dict(id=uid('packet',row),**row)
    require(panel.packets.setdefault(doc['id'],doc)==doc,'Key collision')
    return doc['id']


def assemble(write):
    prepared={k:keyed(earlier.inputs(k)) for k in HISTORY}
    archive={k:sha(OLD/'data'/(k+'.lock.json')) for k in HISTORY}
    require({k:sha(OLD/'compare'/k/'DC.json') for k in HISTORY}==PRIOR,'Reference readings changed')
    panel=Panel('legacy')
    ctrl=Panel('legacy_controls')
    for v in earlier.labels('dev'):
        src=v['cases']['main']
        require(bool(v['level'])==(len(set(v['human']))==1),'Consensus changed')
        panel.index.append(dict(id=uid('dev',v['id']),tier=v['level'],section='dev',
            ref=v['human'][0] if v['level'] else None,before=src,cases=dict(main=register(panel,prepared['dev'][src]))))
    answers=keyed(earlier.labels('news'))
    by_input={r['cases']['main']:r for r in answers.values()}
    require(len(by_input)==len(answers),'Repeated article packet')
    for v in earlier.labels('enriched'):
        src=v['original']
        former=prepared['news'][src]
        extra=v['cases'].get('main')
        later=prepared['enriched'][extra] if extra else former
        require((later['text'],later['context'])==(former['text'],former['context']),
                'Attribution target changed')
        doc={'main':register(panel,former),'more':register(panel,later)}
        if v['content']!='-':
            for k,t in FOCUS.items():
                doc[k]=register(panel,dict(later,text=t+'\n'+later['text']))
        panel.index.append(dict(id=uid('audit',v['id']),section='audit',number=v['number'],
            before=src,after=extra,initial=v['before'],ref=v['after'],content=v['content'],
            label=by_input[src]['truth'],cases=doc))
    require(Counter(x['section'] for x in panel.index)=={'dev':120,'audit':80} and
            sum('quote' in x['cases'] for x in panel.index)==38,'Unexpected population')
    for key,v in panel.packets.items():
        bare=register(ctrl,packet(v['text'],[EMPTY],v['context']))
        masked=register(ctrl,dict(v,text=ABSENT))
        ctrl.index.append(dict(id=key,cases=dict(masked=masked,bare=bare)))
    info=dict(keys=len(panel.index),full=len(panel.packets),controls=len(ctrl.packets))
    deps=dict(experiment=sha(RUN/'method/plan.json'),protocol=sha(OUT/'LEGACY.md'),
              earlier=archive,readings=PRIOR,code=bind(CODE))
    p=panel.commit(['legacy','views'],deps,info,write)
    q=ctrl.commit(['legacy','views'],dict(parent=p),info,write)
    print(info,p,q,flush=True)


def compare_old(index,observed):
    require({k:sha(OLD/'compare'/k/'DC.json') for k in HISTORY}==PRIOR,'Historical predictions changed')
    records={k:keyed(read(OLD/'compare'/k/'DC.json')) for k in PRIOR}
    checks=Counter()
    for r in index:
        todo=[('dev' if r['section']=='dev' else 'news','main',r['before'])]
        if r.get('after'):
            todo.append(('enriched','more',r['after']))
        for k,view,old in todo:
            prev=records[k][old]
            v=observed[r['cases'][view]]
            require(v['D']==VERDICT[prev['baseline']] and v['C']==VERDICT[prev['experimental']],
                    'Reference reproduction failed')
            checks[k]+=1
    require(checks=={'dev':120,'news':80,'enriched':73},'Missing historical packets')
    return dict(checks)


def score(index,observed,method):
    def val(row,name):
        return observed[row['cases'][name]][method]
    def calc(rows,ref,target):
        ys=[v for v in rows if v[ref] in ('S','R','U')]
        return totals([v[ref] for v in ys],[val(v,target) for v in ys])
    dev=[r for r in index if r['section']=='dev']
    result={}
    for tier,n in [(1,91),(2,59),(3,37)]:
        samples=[r for r in dev if r['tier']>=tier]
        require(len(samples)==n,'Wrong consensus tier')
        result['tier'+str(tier)]=calc(samples,'ref','main')
    result['disagreement']=dict(Counter(val(v,'main') for v in dev if not v['tier']))
    audit=[v for v in index if v['section']=='audit']
    result['source']={k:calc(audit,'label',k) for k in ('main','more')}
    result['reading']={k:calc(audit,ref,k) for k,ref in [('main','initial'),('more','ref')]}
    dual=[v for v in audit if 'quote' in v['cases']]
    clear=[v for v in dual if v['ref']!='A' and v['content']!='A']
    hard=[v for v in clear if (v['ref'],v['content'])==('S','R')]
    require((len(dual),len(clear),len(hard))==(38,35,10),'Changed scope reference')
    def paired(rows):
        table=Counter(val(v,'quote')+val(v,'content') for v in rows)
        return dict(n=len(rows),both=sum(val(v,'quote')==v['ref'] and
                    val(v,'content')==v['content'] for v in rows),
                    changed=sum(val(v,'quote')!=val(v,'content') for v in rows),
                    table=dict(sorted(table.items())))
    result['scope']=dict(quote=calc(dual,'ref','quote'),content=calc(dual,'content','content'),
                 original_quote=calc(dual,'ref','more'),original_content=calc(dual,'content','more'),
                 all=paired(clear),hard=paired(hard))
    return result


def evaluate(write):
    models,cfg,declared=frozen()
    rows,files=observe('legacy',models)
    observed={r['id']:variants(r,cfg) for r in rows}
    index=labels('legacy')
    check=compare_old(index,observed)
    data={k:score(index,observed,k) for k in READERS+TRIALS}
    out=RUN/'comparisons'
    digest=save(out/'legacy.json',dict(decisions=observed,summary=data,checked=check),write)
    print(check,{k:r['tier1']['correct'] for k,r in data.items()})
    return stamp(out/'legacy.lock.json',dict(files=files,model=declared,code=bind(CODE),
                study=metadata('legacy')[1],payload=digest),write)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('verb',choices=('freeze','check','seal','verify'))
    key=cli.parse_args().verb
    if key in ('freeze','check'):
        assemble(key=='freeze')
    else:
        print(evaluate(key=='seal'),flush=True)
