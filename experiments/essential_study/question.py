"""Post hoc question-target diagnostic. No retraining, relabeling or threshold search."""
import argparse
import math
from importlib.metadata import version
from . import choice
from .core import (RUN, OUT, read, sha, inputs, labels, digest_code, stamp, unique, opaque, persist,
                   require, object_sha, rank)

ROOT=RUN/'question'
FOCUS={
    'quote':('For this question, assess only whether the named source made or circulated the '
             'statement as reported, regardless of whether the reported content is factually true.'),
    'content':('For this question, assess only whether the reported content is factually true, '
               'regardless of whether the named source made or circulated the statement as reported.')
}
CODES={'plain':'V','hints':'W'}


def code():
    return digest_code('question.py','choice.py','inference.py','prompts.py')


def register(create=False):
    initial=unique(inputs('news'))
    extra=unique(inputs('enriched'))
    packets={}
    for b in labels('enriched'):
        if b['content']=='-':
            continue
        d=initial[b['original']]
        require(b['id']==opaque(d['text']),'Mismatched reported claim')
        packets[d['id']]=d
        if b['cases']:
            x=extra[b['cases']['main']]
            require(d['text']==x['text'] and x['evidence'][:len(d['evidence'])]==d['evidence'],
                    'Changed evidence prefix')
            packets[x['id']]=x
    require(len({r['text'] for r in packets.values()})==38, 'Lost quote or content target')
    ordered=sorted(packets.values(),key=lambda r:rank('question',r['id']))
    digest=persist(ROOT/'inputs.json',ordered,create)
    return stamp(ROOT/'registration.json',
      dict(code=code(),inputs=digest,n=len(packets),protocol=sha(OUT/'TRANSFER.md'),
           prior=sha(RUN/'data/enriched.lock.json'),focus=FOCUS,choice=choice.registration(),
           initial=sha(RUN/'compare/news/DC.lock.json')),create)


def prompt(d,f,task,mode,rot):
    return FOCUS[task]+'\n'+choice.verbalize(d,f,mode,rot)


def expanded(d,f):
    titles={}
    for task in FOCUS:
        for mode in choice.SIGNALS:
            for rot in choice.ROLES:
                titles[(task,mode,rot)]=(opaque([d['id'],task,mode,rot]),prompt(d,f,task,mode,rot))
    return titles


def decisions(cache,titles):
    out={}
    for task in FOCUS:
        votes={}
        for mode,m in CODES.items():
            data=[]
            for rot in choice.ROLES:
                key=titles[(task,mode,rot)][0]
                row=cache[key]
                require(len(row['logp'])==3 and all(math.isfinite(v) and v<=0 for v in row['logp']),
                        'Bad option probability')
                data.append(dict(**row,assignment=rot))
            votes[m]=choice.reduce_choice(data)
        out[task]=votes
    return out


def process(live=None):
    prior=read(ROOT/'registration.json')
    require(prior['code']==code() and prior['inputs']==sha(ROOT/'inputs.json') and
            prior['choice']==choice.registration() and prior['protocol']==sha(OUT/'TRANSFER.md'),
            'Question registration has changed')
    docs=read(ROOT/'inputs.json')
    facts=unique(choice.load_results('news','extract'))
    tasks={d['id']:expanded(d,facts[opaque(d['text'])]) for d in docs}
    work=[(k,s) for t in tasks.values() for k,s in t.values()]
    controls=[p for d,f in zip(choice.CONTROL,choice.C_FACTS,strict=True) for p in expanded(d,f).values()]
    checks=[controls[0],controls[-1]]
    require(len(tasks)==len(docs)==prior['n'] and len(set(k for k,_ in work))==len(work)==12*len(docs)
            and len(set(s for _,s in work))==len(work),'Question prompts must be unique')
    base=dict(plan=sha(ROOT/'registration.json'),parent=sha(RUN/'generated/news/extract/sealed.json'),
              prompts=object_sha(work),control=object_sha(checks))
    p=ROOT/'session.json'
    journal=ROOT/'journal'
    if live:
        engine,execution,torch=live
        require(choice.state(engine,torch)==choice.EXPECTED_STATE and version('transformers')=='5.27.1',
                'Numerical settings changed')
        tok=engine.tokenizer
        tok.padding_side='left'
        start=choice.encode(tok,checks)
        groups=[start,*choice.group_jobs(choice.encode(tok,work)),start]
        batches=[dict(inputs=object_sha(b),ids=[k for k,_ in b]) for b in groups]
        stamp(p,dict(**base,execution=execution,batches=batches),True)
        journal.mkdir(exist_ok=True,parents=True)
    conf=read(p)
    require(all(conf[k]==v for k,v in base.items()),'Wrong question prompts')
    first=sha(p)
    fingerprints=[]
    times=[]
    records=[]
    n=len(conf['batches'])
    for j,b in enumerate(conf['batches']):
        path=journal/f'{j:05d}.json'
        fixed=dict(session=first,batch=j,inputs=b['inputs'])
        if not path.exists():
            require(live and not (ROOT/'sealed.json').exists(),'Missing question records')
            observation=choice.engine_forward(live,groups[j])
            choice.checkpoint(path,dict(**fixed,**observation))
            if not j or (j+1)%40==0 or j+1==n:
                print(choice.now(),j+1,n,flush=True)
        r=read(path)
        require(all(r[k]==v for k,v in fixed.items()) and [t['id'] for t in r['outputs']]==b['ids']
                and 0<r['seconds']<86400,'Question records changed')
        if not j:
            check=r['outputs']
        elif j+1==n:
            require(check==r['outputs'],'Question control changed')
        else:
            times.append(r['seconds'])
            records.extend(r['outputs'])
        fingerprints.append(sha(path))
    cache=unique(records)
    require(len(list(journal.glob('*.json')))==n and cache.keys()=={k for k,_ in work},'Incomplete run')
    answers={k:decisions(cache,t) for k,t in tasks.items()}
    saved=persist(ROOT/'output.json',answers,bool(live))
    return stamp(ROOT/'sealed.json',dict(session=first,journal=object_sha(fingerprints),
                 output=saved,seconds=math.fsum(times),n=len(work)),bool(live))


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('action',choices=['prepare','gpu','verify'])
    a=cli.parse_args().action
    if a=='prepare':
        print(register(True),read(ROOT/'registration.json')['n'])
    elif a=='gpu':
        with choice.running(),choice.launch(choice.MODEL) as model:
            print(process(model))
    else:
        register()
        print(process())
