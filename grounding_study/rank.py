"""Select two distinct passages from each unlabeled pool. No cross-item inference or fitting."""
import argparse
import math
from importlib.metadata import version
from itertools import combinations
import time

from direct_study.overlap import terms
from essential_study.retrieval import pick
from grounded_validation.nli import NliBackend,manifest,decode_scores
from retrieval_study.judge import running
from next_eval.common import now
from .core import OUT,RUN,bind,require,save,sha,read,object_sha,put,order,stamp
from .pools import get,plan

GROUPS=('fit','cal','search','article')
CODES=('entailment','contradiction','neutral')
CHECKS=(('The East Tower opened in 2001.','The East Tower opened in 2001.'),
        ('The only gate at Bell Hill is green.','The only gate at Bell Hill is red.'),
        ('A ship is at the quay.','The hull is painted blue.'))
WEIGHT='b3546ea6b0346eb6f8d5d68b13c7dc6d0376b3d7'
INTERFACE=['grounding_study/'+k+'.py' for k in ('core','pools','rank')]+[
    'grounded_validation/nli.py','scripts/prepare_nli_models.py',
    'essential_study/retrieval.py','direct_study/overlap.py','retrieval_study/judge.py']


def choices(text,passages,prs):
    """Compare pairs symmetrically. An isolated neutral result cannot win on confidence alone."""
    m=len(passages)
    require(m>=2 and len(prs)==m and len(set(passages))==m,'Misaligned passage readings')
    for p in prs:
        require(len(p)==3 and all(0<=u<=1 and math.isfinite(u) for u in p) and
                abs(math.fsum(p)-1)<1e-6,'Invalid inference scores')
    ranked=pick(text,passages,k=m)
    pos={v:i for i,v in enumerate(ranked)}
    q=terms(text)
    sets=[terms(x) for x in passages]
    def score(pair):
        a,b=pair
        coverage=len((sets[a]|sets[b])&q)/max(1,len(q))
        diversity=1-len(sets[a]&sets[b])/max(1,len(sets[a]|sets[b]))
        lexical=(1/(1+pos[a])+1/(1+pos[b]))/1.5
        directional=(max(prs[a][0],prs[b][0])+max(prs[a][1],prs[b][1]))/2
        decided=1-(prs[a][2]+prs[b][2])/2
        return (.30*coverage+.20*lexical+.25*directional+.20*decided+.05*diversity,
                -pos[a],-pos[b])
    pair=max(combinations(ranked,2),key=score)
    require(list(ranked[:2])==pick(text,passages,k=2),'Lexical prefix drift')
    return dict(lex=ranked[:2],focus=list(pair),lex_score=score(ranked[:2])[0],focus_score=score(pair)[0])


def run_one(engine,claim,reference):
    r=engine.predict(reference,claim)
    status=r['status']
    require(status in ('classified','deferred_input_too_long','deferred_exact_score_tie'),
            'Unknown relation status')
    return dict(status=status,logits=r['logits'],tokens=r['input_token_count'])


def probability(v):
    require(type(v['tokens']) is int and v['tokens']>0,'Invalid token count')
    if v['status']=='deferred_input_too_long':
        require(v['logits'] is None and v['tokens']>512,'Unexpected deferral')
        return [0.,0.,1.]
    r=decode_scores(v['logits'],('entailment','neutral','contradiction'))
    require(v['tokens']<=512 and r['status']==v['status'],'Inconsistent prediction')
    if v['status']!='classified':
        return [0.,0.,1.]
    d=dict(zip(r['label_names'],r['uncalibrated_class_probabilities']))
    return [d[k] for k in CODES]


def target(group):
    return RUN/'rank'/group


def single(group,engine=None):
    require(group in GROUPS,'Unknown collection')
    create=engine is not None
    root=target(group)
    m=manifest('large')
    require(m['revision']==WEIGHT,'NLI revision changed')
    docs=get(group)
    tasks=[dict(text=t,passages=[e],id='sentinel-'+str(j)) for j,(e,t) in enumerate(CHECKS)]
    tasks+=[*docs,tasks[0]]
    start=stamp(root/'input.lock.json',dict(source=plan(group)[1],source_blind=sha(RUN/'raw-pools'/group/'blind.json'),
          plan=sha(OUT/'RETRIEVAL.md'),n=len(docs),all_inputs=object_sha(tasks),code=bind(INTERFACE),
          precision='float32',versions={k:version(k) for k in ('torch','transformers','numpy','tokenizers')},
          model=m['repo_id'],revision=WEIGHT,manifest=object_sha(m)),create)
    files=[root/'journal'/f'{j:05d}.json' for j in range(len(tasks))]
    missing=[i for i,f in enumerate(files) if not f.exists()]
    if missing:
        require(create and not (root/'sealed.json').exists(),'Missing sealed passage reading')
        for j in [i for i in range(3) if i not in missing]+missing:
            row=tasks[j]
            t=time.perf_counter()
            out=[run_one(engine,row['text'],p) for p in row['passages']]
            elapsed=time.perf_counter()-t
            for v in out:
                probability(v)
            if j<3:
                require(out[0]['status']=='classified','Sentinel not scored')
            if j not in missing:
                require(read(files[j])['out']==out,'Scorer control drift')
                continue
            put(files[j],dict(source=start,task=object_sha(row),out=out,utc=now(),seconds=elapsed))
            if j==2 or (j+1)%100==0 or j==len(tasks)-1:
                print(now(),group,j+1,'/',len(tasks),flush=True)
    require(set(files)==set((root/'journal').glob('*.json')),'Extra ranking rows')
    choices_all=[]
    elapsed=[]
    checks=[]
    deferred=0
    for j,(f,row) in enumerate(zip(files,tasks,strict=True)):
        rec=read(f)
        require(rec['task']==object_sha(row) and rec['source']==start and 0<rec['seconds']<86400 and
                len(rec['out'])==len(row['passages']),'Corrupt ranking row')
        probs=[probability(q) for q in rec['out']]
        if j<3 or j==len(tasks)-1:
            checks.append(rec['out'])
            continue
        elapsed.append(rec['seconds'])
        deferred+=sum(v['status']!='classified' for v in rec['out'])
        chosen=choices(row['text'],row['passages'],probs)
        choices_all.append(dict(id=row['id'],**chosen))
    require(len(choices_all)==len(docs) and checks[0]==checks[-1],'Control or count changed')
    digest=save(root/'choices.json',choices_all,create)
    seal=stamp(root/'sealed.json',dict(source=start,outputs=digest,seconds=math.fsum(elapsed),
        records=object_sha([sha(f) for f in files]),sentinels=object_sha(checks),deferred=deferred,
        n=len(docs),passages=sum(len(v['passages']) for v in docs),
        changed=sum(r['focus']!=r['lex'] for r in choices_all)),create)
    print(group,seal,flush=True)
    return choices_all,seal


if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('task',choices=['score','verify'])
    cli.add_argument('groups',nargs='+',choices=GROUPS)
    args=cli.parse_args()
    with running():
        engine=NliBackend('large') if args.task=='score' else None
        for group in args.groups:
            single(group,engine)
