"""Report directional changes for an index that contains no new assertions."""
from collections import Counter,defaultdict
import numpy as np

from direct_study.common import T,F,U,require
from evidence_study.supplement_score import verify as verify_supplement

KEYS = 'RHOWNUYA'
PAIRS = ('OW','HO','HW','WN','WU','WY','WA','RA')
LABELS = {T:'T',F:'F',U:'U',None:'invalid'}


def check(rows,prior,extra,marks):
    verify_supplement(extra,prior)
    news = {r['case']:r for r in prior}
    material = {r['case']:r for r in marks}
    ext = {r['case']:r for r in extra}
    require(len(rows)==len(news)==700 and set(news)=={r['case'] for r in rows} and
            len(material)==len(marks)==400 and set(material)=={k for k,r in news.items() if r['panel']=='main'},
            'Index panel changed')
    result = []
    for r in rows:
        code = r['case']
        ref = news[code]
        s = r['sizes']
        require(set(r)=={'case','sizes','D','C','deferred'} and set(s)==set('WNUY')
                and all(type(n) is int and n>=0 for n in s.values()) and 1<=s['W']<=6,
                'Invalid fields')
        for m in ('D','C','deferred'):
            v = r[m]
            require(set(v)==set(KEYS),'Incomplete index arms')
            if m=='deferred':
                require(all(type(n) is int and n>=0 for n in v.values()) and v['R']==ref['deferred_nli_pairs'],
                        'Bad inference metadata')
            else:
                require(v['R']==ref['results'][m] and set(v.values())<=set(LABELS),'Raw model output changed')
            active = [f for f in 'NUY' if s[f]]
            for k in 'NUY':
                require(k in active or v['W']==v[k],'Missing field altered the query')
            if len(active)<2:
                require(v['A']==v[active[0] if active else 'W'],'Identical index changed output')
        result.append(dict(**r,truth=ref['truth'],panel=ref['panel'],publisher=ref['publisher'],
             relation=material[code]['before'] if code in material else None,added=ext[code]['n'],
             supplement={m:ext[code]['outputs'][m]['full'] for m in ('C','D')}))
    return result


def counts(rows,m,k):
    v = Counter((r['truth'],r[m][k]) for r in rows)
    n = sum(r['truth']==T for r in rows)
    out = dict(n=len(rows),yes=v[T,T]+v[F,T],no=v[T,F]+v[F,F],abstain=v[T,U]+v[F,U],
               invalid=v[T,None]+v[F,None],strict=v[F,T],missed=len(rows)-n-v[F,F])
    if n:
        out.update(truths=n,fp=v[T,F],true_ok=v[T,T],correct=v[T,T]+v[F,F])
    return out


def changes(rows,m,pair,interval=False):
    left,right = pair
    table = Counter((r[m][left],r[m][right]) for r in rows)
    def enter(label):
        return sum(v for (x,y),v in table.items() if x!=label and y==label)
    def leave(label):
        return sum(v for (x,y),v in table.items() if x==label and y!=label)
    result = dict(n=len(rows),changed=sum(v for (x,y),v in table.items() if x!=y),
                  into_true=enter(T),out_of_true=leave(T),into_false=enter(F),out_of_false=leave(F),
                  new_fp=sum(r['truth']==T and r[m][left]!=F and r[m][right]==F for r in rows),
                  removed_fp=sum(r['truth']==T and r[m][left]==F and r[m][right]!=F for r in rows),
                  new_strict=sum(r['truth']==F and r[m][left]!=T and r[m][right]==T for r in rows),
                  removed_strict=sum(r['truth']==F and r[m][left]==T and r[m][right]!=T for r in rows))
    delta = result['into_true']-result['out_of_true']
    if interval and rows:
        sites = defaultdict(lambda:[0,0])
        for r in rows:
            a = sites[r['publisher']]
            a[0] += int(r[m][right]==T)-int(r[m][left]==T)
            a[1] += 1
        groups = np.asarray([sites[k] for k in sorted(sites)],dtype=np.int64)
        require(int(groups[:,0].sum())==delta,'Paired shift mismatches counts')
        n = len(groups)
        hits,den = (np.random.default_rng(42).multinomial(n,np.full(n,1/n),10000)@groups).T
        result.update(groups=n,yes_change=delta/len(rows),
                      ci95=np.quantile(hits/den,[.025,.975],method='inverted_cdf').tolist())
    return result


def overlap(rows,m):
    def compare(part):
        return dict(n=len(part),
                    both_changed=sum(r[m]['R']!=r[m]['A'] and r[m]['R']!=r['supplement'][m] for r in part),
                    same_new_answer=sum(r[m]['R']!=r[m]['A']==r['supplement'][m] for r in part),
                    index_to_true=sum(r[m]['R']!=T and r[m]['A']==T for r in part),
                    added_to_true=sum(r[m]['R']!=T and r['supplement'][m]==T for r in part),
                    both_to_true=sum(r[m]['R']!=T and r[m]['A']==r['supplement'][m]==T for r in part),
                    both_to_false=sum(r[m]['R']!=F and r[m]['A']==r['supplement'][m]==F for r in part))
    with_text = [r for r in rows if r['added']]
    old_errors = [r for r in with_text if r['truth']==T and r['C']['R']==F]
    return dict(supplied=compare(with_text),previously_rejected=compare(old_errors))


def panel(rows,model,full=False):
    return dict(n=len(rows),counts={k:counts(rows,model,k) for k in KEYS},
                differences={p:changes(rows,model,p,full) for p in PAIRS},
                overlap=overlap(rows,model))


def summary(rows,prior,extra,marks):
    data = check(rows,prior,extra,marks)
    main = [r for r in data if r['panel']=='main']
    extra = [r for r in data if r['panel']=='extra']
    no_drop = [r for r in main if not any(r['deferred'].values())]
    groups = dict(main=main,extra=extra,no_drop=no_drop,
                  supported=[r for r in main if r['truth']==T],refuted=[r for r in main if r['truth']==F],
                  insufficient=[r for r in main if r['relation']=='I'],article=[r for r in main if r['added']])
    for k,y,decision in [('rejected',T,F),('approved',F,T)]:
        subset = [r for r in main if r['truth']==y and r['C']['R']==decision]
        groups[k] = subset
        groups[k+'_insufficient'] = [r for r in subset if r['relation']=='I']
    models = {}
    for m in ('C','D'):
        reports = {k:panel(v,m,k in ('main','extra','no_drop')) for k,v in groups.items()}
        subset = {}
        for field in 'NUYA':
            subset_rows = [r for r in main if any(r['sizes'][f] for f in ('NUY' if field=='A' else field))]
            subset[field] = dict(delta=changes(subset_rows,m,'W'+field,True),
                          before=counts(subset_rows,m,'W'),after=counts(subset_rows,m,field))
        models[m] = dict(groups=reports,observed=subset)
    issues = {k:{i:sum(r['deferred'][i]>0 for r in subset) for i in KEYS}
              for k,subset in [('main',main),('extra',extra)]}
    return dict(kind='index_sensitivity',new_claims=0,human=0,models=models,deferred=issues)
