"""Keep every original gap. Do not score only successful searches as end-to-end behavior."""
import argparse
from collections import Counter

from .shared import T, F, U, OUT, read, require, key, check, sha
from . import rescue, stats

METHODS=('D','C','score','verify')
RESULT=OUT/'decisions/rescue_test.json'
SUMMARY=OUT/'metrics/rescue_test.json'


def score(rows, m, view, audited):
    decision = [x[view][m] for x in rows]
    y = [r['truth'] for r in rows]
    report = stats.table(y,decision)
    grounds = [r['relation'] if audited else U for r in rows]
    report['basis_match'] = sum(g==v for g,v in zip(grounds,decision))
    report['right_on_basis'] = sum(g==v==t for g,v,t in zip(grounds,decision,y))
    report['right_without_basis'] = report['correct']-report['right_on_basis']
    report['wrong_despite_basis'] = sum(g==t and v!=t for g,v,t in zip(grounds,decision,y))
    return report


def delta(rows, m, after):
    counts={}
    for name, event in [('correct',lambda y,z:y==z),
                        ('strict',lambda y,z:y==F and z==T),
                        ('missed',lambda y,z:y==F and z!=F),
                        ('fp',lambda y,z:y==T and z==F)]:
        diffs=Counter(int(event(r['truth'],r[after][m]))-int(event(r['truth'],r['original'][m])) for r in rows)
        counts[name]=dict(introduced=diffs[1], removed=diffs[-1], net=diffs[1]-diffs[-1])
    return counts


def compute(rows):
    require(0<len(rows)<=24 and len({r['id'] for r in rows})==len(rows),'Inconsistent search count')
    for x in rows:
        require(x['truth'] in (T,F) and x['relation'] in (T,F,U,'AMBIGUOUS')
                and x['status'] in rescue.STATUS and type(x['exposed']) is bool, 'Missing update')
        require((x['status']=='located')==(x['relation'] in (T,F))
                and (x['status'] in ('located','partial'))==bool(x['added'])
                and bool(x['added'])==('only' in x) and len(x['sources'])==x['added'], 'Bad source count')
        if not x['added']:
            require(x['original']==x['extended'] and x['relation']==U,'Silent original exclusion')
        for label in ['original','extended']+(['only'] if x['added'] else []):
            require(set(x[label])==set(METHODS) and set(x[label].values())<={T,F,U,None},'Bad paired data')
    linked=[x for x in rows if x['added']]
    def profile(samples, extra=False):
        methods={}
        for m in METHODS:
            a = dict(original=score(samples,m,'original',False), extended=score(samples,m,'extended',True),
                     delta=delta(samples,m,'extended'))
            if extra:
                # The audit describes the combined evidence, not a note in isolation.
                a.update(only=stats.summarize(samples,m,'only'), only_delta=delta(samples,m,'only'))
            methods[m]=a
        return dict(n=len(samples), t=sum(r['truth']==T for r in samples), f=sum(r['truth']==F for r in samples),
                    methods=methods, directions=dict(Counter(x['relation'] for x in samples)),
                    justified=sum(x['relation']==x['truth'] for x in samples),
                    exposed=sum(x['exposed'] for x in samples))
    return dict(all=profile(rows), located_or_partial=profile(linked,True),
                status=dict(Counter(r['status'] for r in rows)), sources=sum(x['added'] for x in rows),
                unexposed=profile([x for x in rows if not x['exposed']]))


def collect(create=False):
    from . import roles, verifier, outcomes
    rescue.make()
    current = read(OUT/'decisions/claims_test.json')
    original = {x['id']:x for x in current}
    bundle = roles.DIR/rescue.NAME
    predictions = bundle/'predictions.json'
    require(verifier.apply(supplement=True)==sha(bundle/'predictions.lock.json'), 'Different forecasts')
    supplied = {x['input']['doc']:{m:x['input' if m in ('D','C') else 'outcome'][m] for m in METHODS}
                for x in read(predictions)}
    data=[]
    for x in key(rescue.NAME)['rows']:
        p = rescue.DIR/'records'/f"{x['index']:02d}.json"
        v = read(p)
        ident = outcomes.clean_id(x['id'])
        ref = original[ident]
        require(not ref['extra'] and not ref['media'] and ref['review']['relation']==U,
                'Review subset mismatch')
        baseline = {m:ref['main'][m] for m in METHODS}
        row = dict(id=ident, truth=ref['truth'], original=baseline,
                   sources=[dict(kind=a,publisher=b,url=c,scope=d,access=v['utc'][:10]) for a,b,c,d,_ in v['sources']],
                   **{k:x[k] for k in ('relation','status','exposed','added')})
        if x['added']:
            row.update(extended=supplied[x['extended']], only=supplied[x['only']])
        else:
            row['extended']=baseline
        data.append(row)
    require(len(supplied)==sum(2*bool(x['added']) for x in data),'Missing paired update')
    return check(RESULT,data,create), check(SUMMARY,compute(data),create)


def verify():
    rows = read(RESULT)
    news = {x['id']:x for x in read(OUT/'decisions/claims_test.json')}
    require(len(rows)==min(24,sum(not x['media'] and x.get('review',{}).get('relation')==U
                                   for x in news.values())), 'Review attempts missing')
    for x in rows:
        y=news[x['id']]
        require(x['truth']==y['truth'] and not y['extra'] and not y['media'] and y['review']['relation']==U
                and x['original']=={m:y['main'][m] for m in METHODS}, 'Original answers differ')
    require(read(SUMMARY)==compute(rows),'Supplement statistics mismatch')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--create',action='store_true')
    print(collect(p.parse_args().create))
