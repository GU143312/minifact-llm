"""Complete a retrospective material audit for old abstentions. No change to any verdict."""
from argparse import ArgumentParser
from collections import Counter

from direct_study.boundary import bind,stamp
from direct_study.common import T,F,U,ROOT,read,require,sha,object_sha
from evidence_study import targets as t
from evidence_study.annual_trial import same
from evidence_study.base import PUBLIC,HERE,RUN

DIR=HERE/'opportunity'
PAPER='docs/EVIDENCE_OPPORTUNITY.md'
PIN='1fecf2126b26e4578b8018a18fcd25652ca191793cdc817ff41b35d438e9a5f3'
INPUTS=[t.PRIOR,t.OUT,t.ROWS]
CASES=PUBLIC/'opportunity_cases.json'
TOTALS=PUBLIC/'opportunity_metrics.json'
SOURCE='evidence_study/opportunity.py'
CATEGORIES=dict(rejected=(T,F),approved=(F,T),true_abstained=(T,U),false_abstained=(F,U))


def allocation(news,previous):
    done={r['case'] for r in previous}
    candidates=[x['case'] for x in news if x['panel']=='main' and x['results']['C']==U and x['case'] not in done]
    require(len(set(candidates))==len(candidates)==32,'Unexpected overlap')
    return {f'M{i:02}':k for i,k in enumerate(sorted(candidates,key=lambda k:t.order('remaining',k)),1)}


def ready(create=False):
    require(sha(ROOT/PAPER)==PIN and sha(RUN/'news/inputs.json')==read(RUN/'news/input.lock.json')['inputs'],
            'Prior input or plan changed')
    key=allocation(read(t.PRIOR),read(t.OUT))
    subjects={t.rank('anon',r['id'])[:18]:r['text'] for r in read(RUN/'news/inputs.json')}
    path=t.QUAN/'val_claims_quantemp.json'
    require(sha(path)==read(t.DIR/'plan.json')['source'],'Article version mismatch')
    docs=read(path)
    freqs=Counter(t.clean(x['claim']) for x in docs)
    contents={t.clean(r['claim']):r['doc'] for r in docs if freqs[t.clean(r['claim'])]==1}
    rows=[dict(id=s,text=subjects[k],passages=t.extract(subjects[k],contents[subjects[k]])) for s,k in key.items()]
    return stamp(DIR/'plan.json',dict(plan=PIN,files=bind([SOURCE,*t.FILES]),prior=[sha(p) for p in INPUTS],
          old=sha(t.DIR/'score.lock.json'),n=len(rows),view=same(DIR/'excerpt.private.json',rows,create),
          mapping=same(DIR/'mapping.private.json',key,create)),create)


def packets():
    part=DIR/'excerpt.private.json'
    require(read(DIR/'plan.json')['view']==sha(part),'View mismatch')
    return read(part)


def decode(items,lines):
    require(len(items)==len(lines) and items,'Missing judgments')
    review={}
    for row,line in zip(items,lines,strict=True):
        tag,decision,refs,why=line.split('\t')
        if decision=='---':
            require(row['id']==tag and not refs and len(why)>5,'Unexplained skip')
            review[tag]=dict(target=None,relation=None,focus=None,refs=[],why=why)
        else:
            review.update(t.parse([row],[line]))
    return review


def store(first,body):
    require(not (DIR/'notes.lock.json').exists(),'Already signed')
    from transfer_study.release import write_once
    notes=DIR/'notes'
    pieces=sorted(notes.glob('M*.tsv'))
    n=sum(len(p.read_text(encoding='utf8').splitlines()) for p in pieces)
    lines=[f'M{first+i:02}\t'+x.replace('|','\t') for i,x in enumerate(body.strip().splitlines())]
    require(0<=n==first-1 and n+len(lines)<=32,'Input order')
    decode(packets()[n:n+len(lines)],lines)
    notes.mkdir(exist_ok=True)
    write_once(notes/f'M{first:02}.tsv',('\n'.join(lines)+'\n').encode('utf8'))
    print('Stored',len(lines))


def seal(create=False):
    plan=ready()
    files=sorted((DIR/'notes').glob('M*.tsv'))
    items=packets()
    marks=decode(items,[x for p in files for x in p.read_text(encoding='utf8').splitlines()])
    return stamp(DIR/'notes.lock.json',dict(plan=plan,entries=len(marks),human=0,
        ledger=object_sha([sha(p) for p in files]),judgments=same(DIR/'notes.private.json',marks,create)),create)


def anonymized():
    key=read(DIR/'mapping.private.json')
    marks=read(DIR/'notes.private.json')
    return [dict(case=key[r['id']],passage_count=len(r['passages']),clipped=any(v['clipped'] for v in r['passages']),
                 **{k:marks[r['id']][k] for k in ('target','relation','focus')}) for r in packets()]


def summary(new,news,previous,original):
    look=allocation(news,previous)
    require(len(new)==32 and [x['case'] for x in new]==list(look.values()),'New judgments changed')
    for r in new:
        require(set(r)=={'case','passage_count','clipped','relation','target','focus'} and
                type(r['clipped']) is bool and 1<=r['passage_count']<=5 and
                (all(r[k] is None for k in ('target','relation','focus')) or (r['target'] in set(t.ROLES)
                 and r['relation'] in set(t.LABELS) and r['focus'] in set(t.TAGS))),'Invalid rating')
    by={r['case']:r for r in previous+new}
    points={r['case']:r['point'] for r in original}
    frame=[x for x in news if x['panel']=='main']
    require(len(by)==234 and len(points)==len(original)==len(frame)==400 and
            set(points)=={r['case'] for r in frame},'Bad panel')
    losses=[]
    for r in frame:
        key,y,p=r['case'],r['truth'],r['results']['C']
        if y==p:
            continue
        group=next(name for name,pair in CATEGORIES.items() if pair==(y,p))
        notes=by[key]
        same_target=notes['target']=='O'
        direction={T:'S',F:'R'}[y]
        ok=same_target and notes['relation']==direction
        losses.append(dict(group=group,focus=points[key],candidate=ok,same=same_target,clipped=notes['clipped'],
                      missing=notes['target'] is None,opposite=notes['relation']==('S' if y==F else 'R'),
                      quantitative=points[key] in 'NUY'))
    require(Counter(r['group'] for r in losses)==dict(rejected=79,approved=30,true_abstained=18,
            false_abstained=15),'Unexpected original errors')
    def tally(xs):
        return dict(n=len(xs),**{k:sum(int(x[k]) for x in xs) for k in
                    ('candidate','same','clipped','missing','opposite','quantitative')},
                    overlap=sum(x['candidate'] and x['quantitative'] for x in xs))
    def groups(xs):
        return {k:tally([r for r in xs if r['group']==k]) for k in CATEGORIES}
    def ceiling(keys):
        remaining=Counter(r['group'] for r in losses if not any(r[k] for k in keys))
        return dict(correct=len(frame)-sum(remaining.values()),strict=remaining['approved'],
                    missed=remaining['approved']+remaining['false_abstained'],fp=remaining['rejected'],
                    true_abstained=remaining['true_abstained'])
    return dict(new_samples=0,human=0,known_labels=True,total=tally(losses),directions=groups(losses),
        strata={k:groups([r for r in losses if r['focus']==k]) for k in 'NUYGQCELD'},
        assumptions=dict(raw=ceiling([]),quantity=ceiling(['quantitative']),same_target=ceiling(['candidate']),
                         union=ceiling(['quantitative','candidate'])))


def run(mode):
    if mode!='public':
        lock=seal()
        same(CASES,anonymized(),mode=='release')
    values=summary(read(CASES),*[read(p) for p in INPUTS])
    result=same(TOTALS,values,mode=='release')
    if mode!='public':
        return stamp(DIR/'score.lock.json',dict(notes=lock,results=result,public=sha(CASES)),mode=='release')
    return result


if __name__=='__main__':
    cli=ArgumentParser()
    cli.add_argument('mode',choices=('ready','seal','release','verify','public'))
    mode=cli.parse_args().mode
    print({'ready':ready,'seal':seal}[mode](True) if mode in ('ready','seal') else run(mode))
