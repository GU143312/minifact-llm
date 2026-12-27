"""Shared input and prediction locks for annual evidence experiments."""
from collections import Counter

from direct_study.boundary import bind,stamp
from direct_study.common import F, T, U, ROOT, object_sha, put, read, require, sha
from evidence_study import measure
from evidence_study.annual import bare,expand

PAPER = 'docs/EVIDENCE_ANNUAL_DESIGN.md'
PLAN = 'e1fb75b9cff14e810718848308e812f0c5150a6b6b85de5eaea2be7c2be15960'
COMMON = [PAPER,*measure.FILES]+['evidence_study/'+x+'.py' for x in
                               ('quantities','arithmetic','annual','annual_trial')]
REPORTS = ['direct_study/metrics.py','accuracy_study/statistics.py']
RESULTS = ('D','C','D_math','C_math','calc','direct_calc','refute_only','face')


def same(path,value,create=False):
    if create:
        put(path,value)
    require(read(path)==value,'Study artifact changed: '+path.name)
    return sha(path)


def register(stage,sources,parameters,create=False):
    require(sha(ROOT/PAPER)==PLAN,'Prior plan mismatch')
    return stamp(measure.location(stage)/'protocol.json',
                 dict(name=stage,sources=bind([*COMMON,*REPORTS,*sources]),parameters=parameters),create)


def combined(rows,calculate):
    out,answers = [],{}
    for r in rows:
        sid = r['id']
        require(sid not in answers,'Repeated input')
        result = calculate(r)
        revised = expand(r,result,'E-'+object_sha(['enhance',sid])[:18])
        out.append(r)
        if revised:
            require(revised['text']==r['text'] and revised['context']==r['context'] and
                    revised['evidence'][:-1]==r['evidence'],'Adjustment changed the original evidence')
            out.append(revised)
        answers[sid] = dict(adjusted=revised['id'] if revised else None,raw=object_sha(r),result=result,
                            face=bare(r))
    return sorted(out,key=lambda r:object_sha(['shuffle',r['id']])),answers


def prepare(stage,signature,docs,solver,create=False):
    """The measurement and the parser receive plain evidence packets, never reference fields."""
    folder = measure.location(stage)
    raw = same(folder/'original.json',docs,create)
    rows,interpretations = combined(docs,solver)
    table = same(folder/'interpretations.json',interpretations,create)
    return measure.register(stage,rows,dict(protocol=signature,original=raw,solver=table),create)


def merge(base,proposals):
    by = {r['id']:r for r in base}
    require(len(by)==len(base) and set(by)==(set(proposals)|{p['adjusted'] for p in proposals.values()
                                                            if p['adjusted']}),'Broken augmentation join')
    decisions = []
    for sid,p in proposals.items():
        raw = by[sid]
        revised = by[p['adjusted'] or sid]
        calc = p['result']
        v = calc['verdict']
        d = raw['baseline']
        require((v in (T,F,U))==bool(calc['routed'])==bool(p['adjusted']),'Unbound computation')
        results = dict(D=d,C=raw['experimental'],D_math=revised['baseline'],C_math=revised['experimental'],
                       calc=v,direct_calc=v if v in (T,F) else d,
                       refute_only=F if v==F else d,face=p['face'])
        require(tuple(results)==RESULTS,'Invalid arm')
        decisions.append(dict(id=sid,packet=p['raw'],results=results,reason=calc['reason'],
                              route=calc.get('source'),operation=calc.get('query',{}).get('mode'),
                              deferred_nli_pairs=[raw['deferred_nli_pairs'],revised['deferred_nli_pairs']]))
    return decisions


def predict(stage,access,create=False):
    folder = measure.location(stage)
    _,__,baselines,dc = measure.reconstruct(stage)
    parsed = read(folder/'interpretations.json')
    records = merge(baselines,parsed)
    saved = same(folder/'predictions.json',records,create)
    return stamp(folder/'predictions.lock.json',dict(access=access,dc=dc,cases=saved,n=len(records)),create)


def verify_arm(x):
    require(set(x)==set(RESULTS) and set(x.values())<={T,F,U,None} and x['face'] in (T,F)
            and x['direct_calc']==(x['calc'] if x['calc'] in (T,F) else x['D'])
            and x['refute_only']==(F if x['calc']==F else x['D'])
            and (x['calc'] is not None or (x['D_math']==x['D'] and x['C_math']==x['C'])),
            'Broken numerical routing')


def counts(rows,arm):
    p = [r['results'][arm] for r in rows]
    y = [r['truth'] for r in rows]
    require(set(y)<={T,F,U} and set(p)<={T,F,U,None},'Unexpected relation')
    cells = Counter(zip(y,p))
    total,neg,pos = len(p),y.count(F),y.count(T)
    return dict(n=total,supported=pos,refuted=neg,insufficient=y.count(U),
                correct=sum(a==b for a,b in zip(p,y)),correct_binary=cells[T,T]+cells[F,F],
                true_correct=cells[T,T],fp=cells[T,F],true_abstain=cells[T,U],true_invalid=cells[T,None],
                strict=cells[F,T],missed=neg-cells[F,F],false_abstain=cells[F,U],
                true_nei=cells[U,U],nei_approved=cells[U,T],nei_rejected=cells[U,F],
                invalid=p.count(None),answered_binary=p.count(T)+p.count(F))


def shifts(rows,before,after):
    off = []
    for r in rows:
        x,y = r['results'],r['truth']
        if x[before]!=x[after]:
            off.append((x[before]==y,x[after]==y))
    return dict(changed=len(off),gained=off.count((False,True)),lost=off.count((True,False)),
                wrong_to_wrong=off.count((False,False)))
