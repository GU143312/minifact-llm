"""All three-part subdocuments for a small, predeclared contribution analysis."""
from argparse import ArgumentParser
from collections import Counter,defaultdict
from itertools import permutations
from .core import (OUT,RUN,Panel,packet,EMPTY,sha,require,read,stamp,save,object_sha,
                   bind,metadata,labels,documents,keyed,location,uid)
from .candidate import READERS,TRIALS,variants
from .apply import observe,frozen
from .views import ABSENT
from .rank import choices
from . import repair
from .assessment import totals
from .relation_eval import pair_stats

METHODS=READERS+TRIALS
PARTS={'A':1,'B':2,'C':4}
SAME={'1':'background','3':'partial','7':'full'}
FILES=['grounding_study/'+s+'.py' for s in
        ('core','apply','attribution','repair','assessment','relation_eval','rank','measure')]


def subsets(note):
    pieces=[note[v] for v in ('context','other','key')]
    return {str(i):[' '.join(t for j,t in enumerate(pieces) if i & (1<<j)) or EMPTY]
            for i in range(8)}


def build(write):
    _,notes=repair.source()
    previous=metadata('repair')
    require(previous[0]['inputs']['coding']==object_sha(notes),'Different notes')
    parent=keyed(labels('repair'))
    p=Panel('units')
    ctrl=Panel('units_controls')
    for k in sorted(notes):
        v=notes[k]
        if v['scope'] not in repair.PROBES:
            continue
        for role in ('probe','opposite'):
            old=parent[uid('case',k,role)]
            p.add(v[role],subsets(v),id=old['id'],code=k,scope=v['scope'],role=role,label=old['label'])
            require(all(p.index[-1]['cases'][i]==old['cases'][view] for i,view in SAME.items()),
                    'Text overlap mismatch')
    for r in p.packets.values():
        ctrl.add(r['text'],dict(bare=[EMPTY]),id=r['id'])
        item=packet(ABSENT,[r['evidence'][0]['answer']])
        require(ctrl.packets.setdefault(item['id'],item)==item,'Packet collision')
        ctrl.index[-1]['cases']['masked']=item['id']
    require(len(p.index)==52 and len(p.packets)==416,'Need all three-bit combinations')
    info=dict(cases=len(p.index),packets=len(p.packets),controls=len(ctrl.packets))
    digest=p.commit(['attribution','repair'],dict(parent=previous[1],code=bind(FILES),
        design=sha(OUT/'ATTRIBUTION.md')),info,write)
    check=ctrl.commit(['attribution','views'],dict(conditions=digest),info,write)
    print(info,digest,check,flush=True)


def decomposition(values):
    """Return six times each contribution, an exact integer for discrete decisions."""
    require(len(values)==8 and all(x in (-1,0,1) for x in values),'Need eight direction readings')
    total=Counter()
    for perm in permutations(PARTS):
        mask=0
        for key in perm:
            next_mask=mask|PARTS[key]
            total[key]+=values[next_mask]-values[mask]
            mask=next_mask
    require(sum(total.values())==6*(values[-1]-values[0]),'Lost contribution')
    return {k:total[k] for k in PARTS}


def utility(y,pred):
    require(y in ('R','S') and pred in ('R','S','U','X'),'Bad direction')
    return 0 if pred in ('U','X') else 1 if y==pred else -1


def analyse(r,m):
    y=r['label']
    answers=[r['votes'][str(i)][m] for i in range(8)]
    events=[utility(y,a) for a in answers]
    delta=decomposition(events)
    changes={k:answers[-1]+answers[7^v] for k,v in PARTS.items()}
    return dict(effects=delta,before=events[0],after=events[7],remove=changes,
                right=events[7]==1,goal=y,all=answers[7])


def tally(rows,m):
    readings=[analyse(r,m) for r in rows]
    pieces={}
    for part in PARTS:
        values=[r['effects'][part] for r in readings]
        on_correct=[r['remove'][part][1] for r in readings if r['right']]
        loss=sum(r['remove'][part][1] in ('S','R') and r['remove'][part][1]!=r['goal']
                 for r in readings if r['right'])
        pieces[part]=dict(sixfold=sum(values),positive=sum(v>0 for v in values),
             negative=sum(v<0 for v in values),zero=values.count(0),correct=len(on_correct),
             unknown=on_correct.count('U'),invalid=on_correct.count('X'),inverted=loss,
             retained=len(on_correct)-loss-on_correct.count('U')-on_correct.count('X'))
    final=sum(v['after'] for v in readings)
    start=sum(v['before'] for v in readings)
    require(sum(v['sixfold'] for v in pieces.values())==6*(final-start),'Additive check failed')
    by_event=defaultdict(list)
    for r in rows:
        by_event[r['code']].append(r)
    choices={}
    for view in ('lex1','lex','focus','full'):
        def vote(r):
            return (r['label'],r['votes'][str(r['choice'][view])][m])
        cells=[vote(r) for r in rows]
        pairs=[tuple(vote(r) for r in group) for group in by_event.values()]
        choices[view]=dict(kept=sum(bool(r['choice'][view]&4) for r in rows),
                          direction=totals([u for u,z in cells],[z for u,z in cells]),
                          pairs=pair_stats(pairs))
    return dict(start=start,final=final,n=len(rows),pieces=pieces,selection=choices)


def select(documents,probs,r):
    singles=[r['cases'][k] for k in ('1','2','4')]
    refs=[documents[x]['evidence'][0]['answer'] for x in singles]
    scores=[]
    for k in singles:
        p,q=probs[k]['scores'][:2]
        scores.append([p,q,max(0.,1.-p-q)])
    item=choices(documents[singles[0]]['text'],refs,scores)
    return dict(lex1=1<<item['lex'][0],lex=sum(1<<i for i in item['lex']),
                focus=sum(1<<i for i in item['focus']),full=7)


def assess(write):
    models,cfg,selected=frozen()
    prior=repair.DIR/'analysis.json'
    require(sha(prior)==read(prior.with_suffix('.lock.json'))['payload'],'Reference mismatch')
    old=read(prior)['cases']
    out,parts=observe('units',models)
    pred={v['id']:variants(v,cfg) for v in out}
    docs=keyed(documents('units'))
    with location('units') as runner:
        prob=keyed(runner.run('units','NLI',False)[0])
    rows=[]
    for r in labels('units'):
        votes={k:pred[pid] for k,pid in r['cases'].items()}
        expected=old[r['code']][r['role']]['votes']
        require(all(votes[i]==expected[name] for i,name in SAME.items()),'Repeated predictions differ')
        rows.append(dict(code=r['code'],scope=r['scope'],label=r['label'],role=r['role'],
            choice=select(docs,prob,r),votes=votes))
    report={}
    for key,scope in [('all',repair.PROBES),('linked',('statement','content')),('adjacent',('related',))]:
        section=[v for v in rows if v['scope'] in scope]
        report[key]={m:tally(section,m) for m in METHODS}
    digest=save(repair.DIR/'units.json',dict(rows=rows,summary=report),write)
    for m in (*READERS,'X'):
        print(m,{k:r['sixfold'] for k,r in report['all'][m]['pieces'].items()},flush=True)
    return stamp(repair.DIR/'units.lock.json',dict(model=selected,files=parts,
              earlier=sha(prior),code=bind(FILES),payload=digest),write)


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('verb',choices=('freeze','check','seal','verify'))
    action=cli.parse_args().verb
    if action in ('freeze','check'):
        build(action=='freeze')
    else:
        print(assess(action=='seal'),flush=True)
