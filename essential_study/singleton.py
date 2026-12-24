"""Post-hoc one-at-a-time sensitivity check. Reuses the original text and model code."""
import argparse
import math
from importlib.metadata import version
from .core import RUN,OUT,digest_code,read,sha,require,stamp,object_sha,unique,opaque,persist
from . import choice,inference
from next_eval.common import checkpoint,now

FOLDER=RUN/'one_at_a_time'
EPS=1e-6
SOURCES={'bridge60':'legacy60','reviewed60':'reference_checklist','news':'news'}


def design(create=False):
    previous={}
    for g in SOURCES:
        previous[g]=dict(choice=sha(RUN/'choices'/g/'rotation/sealed.json'))
        if g!='news':
            previous[g]['generated']=sha(RUN/'generated'/g/'guided/sealed.json')
    return stamp(RUN/'one_at_a_time.lock.json',dict(inputs=previous,
               plan=sha(OUT/'SINGLETON.md'),code=digest_code('singleton.py','choice.py'),
               choice=choice.registration(),epsilon=EPS,groups=SOURCES,batch=1),create)


def rescore(scores):
    solved=choice.reduce_choice(scores)
    high,other,_=sorted(solved['averages'].values(),reverse=True)
    return dict(vote=solved['vote'],separated=solved['vote'] if high-other>EPS else 'X',
                orders=''.join(solved['by_order']))


def prepare(group):
    source=SOURCES[group]
    docs,hints,menu,probe=choice.tasks(group,'rotation',source)
    old=read(RUN/'choices'/group/'rotation/session.json')
    require(object_sha(menu)==old['prompts'] and object_sha(probe)==old['controls'],
            'Original rotations changed')
    rows=dict(menu)
    require(len(rows)==6*len(docs),'Duplicate rotations')
    check=[('option',key,s) for key,s in probe]
    if group!='news':
        _,_,pairs,controls,_=inference.prompts(group,'guided',source)
        stage=read(RUN/'generated'/group/'guided/session.json')
        require(object_sha(pairs)==stage['prompts'] and object_sha(controls)==stage['control'],
                'Original checklist prompt changed')
        check+=[('guided',key,s) for key,s in controls]
        guide=dict(pairs)
    work=[]
    for doc in docs:
        k=doc['id']
        for cond in choice.SIGNALS:
            for r in choice.ROLES:
                tag=k+'_'+cond+'_'+r
                work.append(('option',tag,rows[tag]))
        if group!='news':
            work.append(('guided',k,guide[k]))
    require(len(work)==(3600 if group=='news' else 420),'Incorrect singleton cohort')
    return docs,hints,check,work


def summarize(docs,hints,raw,include_k):
    output={}
    for d in docs:
        key=d['id']
        result={}
        for method,mode in [('V','plain'),('W','hints')]:
            batch=[]
            for r in choice.ROLES:
                vec=raw[key+'_'+mode+'_'+r]['logp']
                require(len(vec)==3 and all(math.isfinite(a) and a<=0 for a in vec),'Invalid option')
                batch.append(dict(assignment=r,logp=vec))
            result[method]=rescore(batch)
        if include_k:
            n=max(1,len(hints[opaque(d['text'])]['facts']))
            z=raw[key]
            k=choice.decode(z['raw'],n,len(d['evidence']),z['finished'])['vote']
            result['K']=dict(vote=k,separated=k)
        output[key]=result
    return output


def evaluate(group,live=None):
    lock=design()
    docs,hints,check,real=prepare(group)
    planned=check+real+check
    run=FOLDER/group
    cfg=dict(registration=lock,inputs=object_sha(planned),group=group,n=len(real),controls=len(check))
    if live:
        engine,execution,torch=live
        engine.tokenizer.padding_side='left'
        versions={k:version(k) for k in ('torch','transformers','tokenizers','accelerate')}
        require(versions['transformers']=='5.27.1' and
                inference.state(engine,torch)==inference.EXPECTED_STATE,'Unexpected model runtime')
        original=read(RUN/'choices'/group/'rotation/session.json')
        require(execution==original['execution'],'Runtime differs from original rotation')
        encoded=inference.encode(engine.tokenizer,[(k,s) for a,k,s in planned])
        digests=[object_sha([row]) for row in encoded]
        stamp(run/'session.json',dict(**cfg,batches=digests,execution=execution,packages=versions),True)
    session=read(run/'session.json')
    require(all(session[k]==v for k,v in cfg.items()) and len(session['batches'])==len(planned),
            'Different singleton schedule')
    require(session['execution']==read(RUN/'choices'/group/'rotation/session.json')['execution'],
            'Original runtime is not the recorded runtime')
    init=sha(run/'session.json')
    log=run/'journal'
    if live:
        log.mkdir(exist_ok=True,parents=True)
    info=[]
    guard=[]
    seen=[]
    seconds=[]
    for i,(method,key,_) in enumerate(planned):
        p=log/f'{i:05d}.json'
        fixed=dict(index=i,session=init,mode=method,stamp=session['batches'][i])
        if not p.exists():
            require(live and not (run/'sealed.json').exists(),'Missing singleton prediction')
            t=[encoded[i]]
            result=(choice.engine_forward(live,t) if method=='option'
                    else inference.generate(live,'guided',t))
            checkpoint(p,dict(**fixed,**result))
            if i%100==0 or i==len(planned)-1:
                print(now(),group,i+1,len(planned),flush=True)
        result=read(p)
        require(all(result[k]==v for k,v in fixed.items()) and 0<result['seconds']<1000 and
             [x['id'] for x in result['outputs']]==[key],'Wrong singleton input')
        sample=result['outputs'][0]
        info.append(sha(p))
        if i<len(check):
            guard.append(sample)
        elif i>=len(planned)-len(check):
            require(sample==guard[i+len(check)-len(planned)],'Single-item control drift')
        else:
            seen.append(sample)
            seconds.append(result['seconds'])
    require(len(list(log.glob('*.json')))==len(planned),'Unregistered record')
    answers=summarize(docs,hints,unique(seen),group!='news')
    digest=persist(run/'output.json',answers,bool(live))
    outcome=stamp(run/'sealed.json',dict(n=len(real),calls=len(planned),statements=len(docs),
         output=digest,session=init,control=object_sha(guard),
         seconds=math.fsum(seconds),journal=object_sha(info)),bool(live))
    print(group,outcome,len(real),flush=True)
    return answers


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=['prepare','gpu','verify'])
    args=parser.parse_args()
    if args.stage=='prepare':
        print(design(True))
        for name in SOURCES:
            print(name,len(prepare(name)[3]))
    elif args.stage=='gpu':
        with choice.running(),choice.launch(inference.MODEL) as model:
            for name in SOURCES:
                evaluate(name,model)
    else:
        for name in SOURCES:
            evaluate(name)
