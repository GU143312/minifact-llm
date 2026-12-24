"""Separate standard-library arithmetic check. Run python -I -S -B grounding_study/crosscheck.py."""
from pathlib import Path
import csv
import json
import math
from collections import Counter, defaultdict

FOLDER=Path(__file__).resolve().parents[1]/'reports'/'grounding_20261221'
BASE='D C A N'.split()
MAIN=BASE+['X']
METHODS=MAIN+'raw no_edit no_news no_gate no_band equal article edits passage statement'.split()


def check(condition,where):
    if not condition:
        raise ValueError('Inconsistent report at '+str(where))


def fetch(name):
    obj=json.loads((FOLDER/(name+'.json')).read_text(encoding='utf8'))
    if name!='metrics':
        check(obj['name']==name and obj['methods']==METHODS and obj['base']==BASE and
              obj['review']==MAIN,name+' columns')
        if 'rows' in obj:
            check(len({r['id'] for r in obj['rows']})==len(obj['rows']),name+' IDs')
    return obj


def count(goals,answers):
    pairs=Counter(y+v for y,v in zip(goals,answers,strict=True))
    check(all(u[0] in 'SRU' and u[1] in 'SRUX' and len(u)==2 for u in pairs),'class code')
    return dict(n=len(goals),s=goals.count('S'),r=goals.count('R'),u=goals.count('U'),
            correct=sum(pairs[k+k] for k in 'SRU'),
            strict=pairs['RS'],missed=sum(pairs['R'+k] for k in 'SUX'),fp=pairs['SR'],
            abstain=answers.count('U'),invalid=answers.count('X'),
            decided=answers.count('S')+answers.count('R'),
            confusion={a+b:pairs[a+b] for a in 'SRU' for b in 'SRUX'})


def above(k,n):
    # Invert the exact lower binomial tail with log-space terms and independent rounding.
    if k==n:
        return 1.
    terms=[math.log(math.comb(n,i)) for i in range(k+1)]
    lo,hi=0.,1.
    for _ in range(53):
        x=(hi+lo)/2.
        a,b=math.log(x),math.log1p(-x)
        cdf=sum(math.exp(c+i*a+(n-i)*b) for i,c in enumerate(terms))
        if cdf>=.025:
            lo=x
        else:
            hi=x
    return (lo+hi)/2


def risk_sets(y,v):
    good={i for i,k in enumerate(v) if k==y[i]}
    bad={i for i,k in enumerate(v) if k=='S' and y[i]=='R'}
    missed={i for i,k in enumerate(v) if k!='R' and y[i]=='R'}
    fp={i for i,k in enumerate(v) if k=='R' and y[i]=='S'}
    return dict(correct=good,strict=bad,missed=missed,fp=fp)


def compare(y,before,after,given):
    old=risk_sets(y,before)
    new=risk_sets(y,after)
    for k,n in [('correct',len(y)),('strict',y.count('R')),('missed',y.count('R')),('fp',y.count('S'))]:
        if n==0:
            check(k not in given,k+' absent')
            continue
        gained=len(new[k]-old[k])
        removed=len(old[k]-new[k])
        obj=given[k]
        check([obj[x] for x in ('n','new','removed','diff')]==[n,gained,removed,gained-removed],k)
        if k!='correct':
            u=above(gained,n)-1+above(n-removed,n)
            check(abs(obj['upper']-u)<1e-10,k+' risk bound')
    check(Counter(a+b+c for a,b,c in zip(y,before,after,strict=True))==given['transitions'],
          'transition table')


def vote(rows,view,m):
    return [r['votes'][view][METHODS.index(m)] for r in rows]


def gates(y,old,new,out):
    d,c=count(y,old),count(y,new)
    check(out['baseline']==d and out['actual']==c,'paired results')
    change=out['changes']
    compare(y,old,new,change)
    caps={'strict':20,'missed':30}
    if 'S' in y:
        caps['fp']=50
    rules={k:min(d[k],threshold) for k,threshold in caps.items()}
    check(out['limits']==rules,'gate caps')
    ok={k:c[k]<=threshold for k,threshold in rules.items()}
    for k in ('strict','missed'):
        ok[k+'_bound']=change[k]['upper']<=0
    if 'S' in y:
        ok.update(accuracy=c['correct']>=321,gain=c['correct']-d['correct']>=20,
                  row=change['row']['accuracy'][0]>0,pair=change['pair']['accuracy'][0]>0)
    check(ok==out['checks'] and all(ok.values())==out['passed_numerical'],'gate')
    return all(ok.values())


def thresholds(rows,rules,policy):
    # Independent search. Cover the possible support suffixes first, then move the
    # refutation cut to the right, one block of tied values at a time.
    blocks=defaultdict(Counter)
    for r in rows:
        if policy in r['keep']:
            group='extra' if r['panel']=='risk' else r['truth']
            blocks[r['rank']][group]+=1
    active=[blocks[q] for q in sorted(blocks)]
    top,bottom=rules['balanced'],rules['risk']
    tail=Counter()
    accepted=0
    distance=600
    best=0
    risk_bound=None
    for stop in range(len(active),-1,-1):
        if stop<len(active):
            tail.update(active[stop])
        head=Counter()
        for index in range(stop+1):
            if index:
                head.update(active[index-1])
            hits=head['R']+tail['S']
            best=max(best,hits)
            b=max(0,tail['R']-top['strict'],200-head['R']-top['missed'])
            f=max(0,head['S']-top['fp'])
            q=max(0,tail['extra']-bottom['strict'],200-head['extra']-bottom['missed'])
            gap=max(b+f,top['target']-hits)+q
            distance=min(distance,gap)
            if b+f+q==0:
                risk_bound=max(hits,risk_bound or 0)
            accepted+=int(gap==0)
    return distance,best,risk_bound,accepted


def verify_news(name,metrics):
    data=fetch(name)
    rows=data['rows']
    report=metrics[name]
    check(len(rows)==600,name)
    ok=True
    for panel,goals in [('balanced',{'S':200,'R':200}),('risk',{'R':200})]:
        items=[x for x in rows if x['panel']==panel]
        y=[r['truth'] for r in items]
        check(Counter(y)==goals,name+' mix')
        g=defaultdict(list)
        for r in items:
            g[r['group']].append(r)
            check(r['changed'] or r['votes']['lex']==r['votes']['focus'],'same passages')
        check(len(g)==200 and all(len(set(r['cluster'] for r in v))==1 and
              sorted(r['truth'] for r in v)==sorted(goals) for v in g.values()),name+' pairing')
        s=report['report'][panel]
        expected=[]
        for view in ('lex','focus'):
            for m in METHODS:
                a=vote(items,view,m)
                check(s['summary'][view][m]==count(y,a),(name,panel,view,m))
                if m in MAIN and view=='focus':
                    compare(y,vote(items,'lex',m),a,s['selection'][m]['net'])
            expected.append(gates(y,vote(items,view,'D'),vote(items,'focus','X'),s['acceptance'][view]))
        check(s['passed_numerical']==all(expected),'local gate')
        ok=ok and all(expected)
        print(name,panel,'n/correct/R->S/missed/S->R',[(m,)+tuple(s['summary'][v][m][k]
              for k in ('n','correct','strict','missed','fp')) for v,m in [('lex','D'),('focus','X')]])
    check(report['passed_numerical']==ok,name+' gate')
    for mode in ('absolute','joint'):
        spec=report['ceilings'][mode]
        for k,v in spec['policies'].items():
            got=thresholds(rows,spec['limits'],k)
            check(got==(v['min_corrections_joint'],v['unrestricted'],
                        v['correct_at_both_caps'],v['perfect_points_joint']),'thresholds '+name+k)
    return rows

def verify_matched(metrics):
    rows=fetch('matched')['rows']
    check(len(rows)==256 and Counter(r['truth'] for r in rows)=={'S':128,'R':128},'same-claim set')
    y=[r['truth'] for r in rows]
    for m,v in metrics['matched']['summary'].items():
        for k,d in v['overall'].items():
            check(count(y,vote(rows,k,m))==d,'intervention '+k)
        for pair,result in v['effect'].items():
            u,w=pair.split(':')
            compare(y,vote(rows,u,m),vote(rows,w,m),result)
    print('Matched',len(rows))
    return rows


def neighborhood(rows):
    """Post-hoc check of the other two positive corners adjacent to each false release."""
    groups=defaultdict(dict)
    for row in rows:
        cells=groups[row['group']]
        for side in ('a','b'):
            key=(row['i'],side)
            check(key not in cells and key[0] in (0,1),'duplicate corner')
            cells[key]=(row['truth'][side],dict(zip(METHODS,row['votes'][side],strict=True)))
    nearby=Counter()
    across=Counter()
    neutral=Counter()
    for cells in groups.values():
        check(len(cells)==4,'incomplete comparison')
        for (i,side),(target,v) in cells.items():
            if v['N']=='U':
                neutral[target+v['X']]+=1
            if target=='R' and v['X']=='S':
                a,b=cells[i,'a' if side=='b' else 'b'],cells[1-i,side]
                check(a[0]==b[0]=='S','adjacent corners should be supported')
                nearby[a[1]['X']+b[1]['X']]+=1
                across[v['N']+v['edits']]+=1
    return dict(neighbors=dict(sorted(nearby.items())),readers=dict(sorted(across.items())),
                neutral=dict(sorted(neutral.items())))


def verify_controls(metrics):
    for name in ('cross_dev','cross_test','numeric','speech'):
        rows=fetch(name)['rows']
        for m,results in metrics[name].items():
            j=METHODS.index(m)
            def ok(r,k):
                return r['truth'][k]==r['votes'][k][j]
            if name.startswith('cross'):
                for relation in ('missing','conflict'):
                    target=results[relation]
                    hits=Counter()
                    all_groups=Counter()
                    answers=[]
                    truth=[]
                    for r in rows:
                        if ('U' in r['truth'].values())!=(relation=='missing'):
                            continue
                        for k in 'ab':
                            votes=r['votes'][k]
                            all_groups[r['group']]+=1
                            hits[r['group']]+=ok(r,k)
                            truth.append(r['truth'][k])
                            answers.append(votes[j])
                    check(set(all_groups.values())=={4} and
                        target['perfect']==sum(v==4 for v in hits.values()),name+' four corners')
                    check(target['summary']==count(truth,answers),'quartet ballots')
            if name=='numeric':
                for axis in ('year','relative','scale','unit','population','all'):
                    selected=[r for r in rows if axis=='all' or axis==r['axis']]
                    for sub,suffix in [('single',''),('first','_first'),('last','_last')]:
                        hits=sum(ok(r,'high'+suffix) and ok(r,'low'+suffix) for r in selected)
                        check(results[axis][sub]['together']['both']==hits,'numerical contrast')
                    held=sum(r['votes'][k][j]=='U' for r in selected for k in ('off_high','off_low'))
                    check(results[axis]['wrong_scope']['correct']==held,'wrong reference')
            if name=='speech':
                for part,tail in [('chronological',''),('reversed','_reverse')]:
                    both=defaultdict(list)
                    for r in rows:
                        for scenario in ('oc','co'):
                            both[(r['group'],r['word'],scenario)].append(ok(r,scenario+tail))
                    check(len(both)==48 and all(len(v)==2 for v in both.values())
                        and sum(all(v) for v in both.values())==results[part]['both'],'target swap')
        print(name,len(rows))


def verify_readings(metrics,catalogue):
    r=fetch('readings')['rows']
    summary=metrics['readings']
    check(len(r)==248,'reading count')
    for name in ('matched','article','search'):
        sel=[v for v in r if v['group']==name]
        check(len(sel)==(48 if name=='matched' else 100),'reading sample size')
        report=summary['blind'][name] if name=='matched' else summary['expanded'][name]
        cases={v['id']:v for v in catalogue[name]}
        for view,info in report['views'].items():
            y=[v['truth'] for v in sel]
            evidence=[v['views'][view]['whole'] for v in sel]
            check(info['decisive']==sum(v in 'SR' for v in evidence) and
                  info['agent']['counts']==Counter(evidence),'independent case reading')
            for i,m in enumerate(MAIN):
                a=[v['views'][view]['votes'][i] for v in sel]
                check(info['m'][m]['against_source']==count(y,a),'source alignment')
                if view in summary['blind'][name]['views']:
                    check(all(cases[v['id']]['votes'][view][i]==code and
                              cases[v['id']]['truth']==v['truth']
                              for v,code in zip(sel,a,strict=True)),'readings cross-reference')
                clear=[(t,p) for t,p in zip(evidence,a,strict=True) if t in 'SR']
                check((count(*zip(*clear)) if clear else None)==info['m'][m]['decision'],'reading evidence')
        if name=='matched':
            continue
        for panel,b in summary['budget'][name].items():
            vals=[s for s in sel if s['truth']=='R' and s['panel']==panel]
            for v in ('focus','pool'):
                marked=sum((x['pool'] if v=='pool' else x['views'][v]['whole'])=='U' for x in vals)
                n=len(vals)
                # Linear enumeration independent from the bisection used when scoring.
                bound=next(k for k in range(201) if 160*sum(math.comb(k,l)*math.comb(200-k,n-l)
                           for l in range(marked,n+1))>=math.comb(200,n))
                cell=b[v]['interval']
                check((n,marked,bound)==(cell['draws'],cell['unknown'],cell['lower']),'finite population')
        for k in ('lex','focus'):
            c=report['compare'][k]
            check(sum(v['cover'][k]['anchor'] for v in sel)==c['anchor'],'anchor coverage')
    print('Readings',len(r))


def removal_histogram(records,method):
    # Use the three-component subexperiment, not the display's full/partial lookup.
    events=defaultdict(list)
    j=records['methods'].index(method)
    for item in records['units']:
        events[item['code']].append((item['votes']['7'][j]==item['label'],
                                     item['votes']['3'][j]=='U'))
    check(len(events)==26 and all(len(z)==2 for z in events.values()),'removal count')
    tally=Counter(sum(stop for _,stop in pair) for pair in events.values()
                  if all(agreed for agreed,_ in pair))
    return [tally[k] for k in range(3)]


def verify_supplement(metrics):
    records=fetch('supplement')
    s=metrics['supplement']
    records32=[v for v in records['audit'] if v['gap']]
    check(len(records32)==32 and len(records['audit'])==80 and len(records['units'])==52,
          'audit samples')
    for j,m in enumerate(METHODS):
        cases=defaultdict(list)
        full=Counter()
        for row in records32:
            p=row['tests']
            full[p['raw']['votes']['full'][j]]+=1
            for k in ('probe','opposite'):
                if k in p:
                    cases[row['code']].append(p[k]['votes']['full'][j]==p[k]['label'])
        d=s['repair'][m]
        check(len(cases)==26 and d['all']['full']['pairs']['both']==sum(all(v) for v in cases.values()),
              'controlled rewrites')
        check(d['source']['full']['missed']==32-full['R'],'32 coding')
        if m in MAIN:
            counts=removal_histogram(records,m)
            check(sum(counts)==d['all']['full']['pairs']['both'],'paired direction and abstention')
            print('Key deletion, stop on neither / one / both',m,counts)
        # Equivalent Shapley calculation using subset size, without permutations.
        values=Counter()
        for row in records['units']:
            utility=[]
            for k in range(8):
                v=row['votes'][str(k)][j]
                utility.append(int(row['label']==v)*2-1 if v in 'SR' else 0)
            for p,b in [('A',1),('B',2),('C',4)]:
                for mask in range(8):
                    if mask & b:
                        continue
                    w=1 if mask.bit_count()==1 else 2
                    values[p]+=w*(utility[mask+b]-utility[mask])
        check(all(values[p]==s['units']['all'][m]['pieces'][p]['sixfold'] for p in 'ABC'),
              'attribution')
    print('Traces',len(records32))


def verify_feedback(metrics):
    feedback=json.loads((FOLDER/'feedback.json').read_text('utf8'))
    tests=json.loads((FOLDER/'answer_removal.json').read_text('utf8'))
    counts=feedback['transition']
    check(sum(counts.values())==120 and counts['YY']+counts['NY']==98 and
          counts['YY']+counts['YN']==91,'feedback changes')
    for k,n in [('before',91),('after',98)]:
        matrix=Counter(feedback[k]['cells'])
        a={v:sum(w for t,w in matrix.items() if t[0]==v) for v in 'SRU'}
        b={v:sum(w for t,w in matrix.items() if t[1]==v) for v in 'SRU'}
        product=sum(a[q]*b[q] for q in a)/120**2
        unknown=2*matrix['UU']/(a['U']+b['U'])
        check(sum(matrix.values())==120 and sum(matrix[x+x] for x in a)==n and
            abs(feedback[k]['kappa']-(n/120-product)/(1-product))<1e-10 and
            abs(unknown-feedback[k]['unknown_agreement'])<1e-10,'feedback counts')
    for name,totals in feedback['results'].items():
        for method,row in totals.items():
            mix=row['confusion']
            y=''.join(k[0]*v for k,v in mix.items())
            predicted=''.join(k[1]*v for k,v in mix.items())
            check(row==count(y,predicted),('agreement',name,method))
            if name=='before' and method in MAIN:
                check(row==metrics['supplement']['legacy'][method]['tier1'],'old agreements')
    check(tests['multi']==tests['repeated']==54,'multi-answer test coverage')
    for k,f in tests['groups'].items():
        for result in f['methods'].values():
            for stage,v in result.items():
                if v is None:
                    continue
                check(v['n']==v['greater']+v['same']+v['lower'] and
                      (stage!='all' or v['n']==f['info']['n']),'leave-one-out sample')
                check(all(abs(v['both'][m]-v['control'][m]-x)<1e-10 for m,x in v['diff'].items()),
                      'leave-one-out difference')
    print('Aggregate feedback and intervention counts OK')


def verify_ledger():
    obs=json.loads((FOLDER/'ledger.json').read_text(encoding='utf8'))
    prior=json.loads((FOLDER/'atomic.json').read_text(encoding='utf8'))['rows'][21]
    check(obs['methods']==MAIN and len(obs['rows'])==24 and len(obs['archive'])==5,'fiscal cases')
    for field,versions in obs['archive'].items():
        base=field.rstrip('0123456789')
        index=int(field[-1]) if base!=field else 0
        check(versions['given']==prior[base][index]['labels'] and
              set(versions)=={'given','digit','unit','fixed','removed'},'P22 reproduction')
    for j,m in enumerate(MAIN):
        data=obs['summary'][m]
        transitions=Counter()
        expected={'plain':{'R':24,'S':24},'integer':{'R':24,'S':24},
                  'outside':{'U':48},'scaled':{'R':48}}
        for tag,limit in expected.items():
            t=Counter()
            grouped=Counter()
            for r in obs['rows']:
                for n in (0,1):
                    suffix=str(n)
                    k=tag+suffix
                    y='U' if tag=='outside' else 'R' if tag=='scaled' or n!=r['index'] else 'S'
                    check(r['truth'][k]==y and len(r['votes'][k])==5,'ledger label drift')
                    v=r['votes'][k][j]
                    t[y+v]+=1
                    grouped[(r['group'],r['index'])]+=int(v==y)
                    first=r['votes']['plain'+suffix][j]
                    if tag=='integer':
                        transitions['format_changed']+=int(v!=first)
                    if n==r['index'] and first=='S':
                        transitions['eligible' if tag=='plain' else tag+'_'+v]+=1
            check(len(grouped)==24 and all((a,b) in grouped for a in range(12) for b in [0,1]),
                  'ledger coverage')
            correct=sum(counts==2 for counts in grouped.values())
            all4=sum(grouped[k,0]+grouped[k,1]==4 for k in range(12))
            check(dict(table=dict(t),expected=limit,both=correct,full=all4)==data['scores'][tag],
                  'year and unit accounting')
        check(transitions==data['transitions'],'same-value shifts')
    print('Fiscal controls OK')


def verify_atomic():
    panel=json.loads((FOLDER/'atomic.json').read_text(encoding='utf8'))
    rows=panel['rows']
    cache={}
    order=('main','extracted','reviewed')
    for r in rows:
        check(len(r['main'])==1 and len(r['reviewed'])==len(r['intact']) and
              set(r['intact'])<=set('01'),'atomic assignment')
        for part in order:
            for v in r[part]:
                check(cache.setdefault(v['i'],v)==v,'repeated text')
    check(len(rows)==60 and set(cache)==set(range(1,173)) and panel['methods']==MAIN
        and [sum(len(row[k]) for row in rows) for k in order]==[60,126,81],'atomic dimensions')
    def aggregate(row,s,m):
        def grade(v):
            return v['agent'] if m=='read' else v['labels'][MAIN.index(m)]
        if s=='main':
            return grade(row[s][0])
        options={grade(v) for v in row[s]}
        if options=={'S'}:
            return 'S'
        return next((x for x in ('R','A','U') if x in options),'U')
    def evidence(pairs):
        marks=Counter(pairs)
        decided=[(a,b) for a,b in pairs if a in 'SR']
        return dict(n=len(pairs),agent={k:sum(x==k for x,y in pairs) for k in 'SRUA'},
          decision=count([a for a,b in decided],[b for a,b in decided]) if decided else None,
          retained=marks[('U','U')],unsupported=marks[('U','S')],unsupported_refute=marks[('U','R')])
    masks={'all':lambda x:True,'complete':lambda x:'0' not in x,
        'incomplete':lambda x:'0' in x,'single':lambda x:len(x)==1,'multi':lambda x:len(x)>1}
    for group,select in masks.items():
        keep=[r for r in rows if select(r['intact'])]
        y=[v['truth'] for v in keep]
        for m in MAIN+['read']:
            given=panel['groups'][group][m]
            full=[v['main'][0]['agent'] for v in keep]
            predictions={}
            for view in order:
                raw=[aggregate(v,view,m) for v in keep]
                p=['U' if x=='A' else x for x in raw]
                predictions[view]=p
                check(count(y,p)==given['source'][view],('atomic total',m,view))
                if m!='read':
                    check(evidence(list(zip(full,p,strict=True)))==given['whole'][view],
                          'whole reading comparison')
                elif view!='main':
                    check(Counter(x+t for x,t in zip(full,raw,strict=True))==given['whole'][view],
                          'agreement between readings')
            for left,right,out in [('main','extracted',given['compare']['extracted']),
                                   ('main','reviewed',given['compare']['reviewed']),
                                   ('extracted','reviewed',given['substitution'])]:
                a,b=predictions[left],predictions[right]
                old,new=risk_sets(y,a),risk_sets(y,b)
                check(Counter(''.join(x) for x in zip(y,a,b,strict=True))==out['transitions'],
                      'atomic transitions')
                for k in old:
                    n=len(y) if k=='correct' else y.count('S' if k=='fp' else 'R')
                    if n:
                        check(out[k]==dict(n=n,new=len(new[k]-old[k]),removed=len(old[k]-new[k]),
                            diff=len(new[k])-len(old[k])),'atomic differences')
                    else:
                        check(k not in out,'empty atomic denominator')
    for j,m in enumerate(MAIN):
        for part,mask in [('all','01'),('intact','1'),('incomplete','0')]:
            pairs=[(v['agent'],v['labels'][j]) for r in rows
                   for t,v in zip(r['intact'],r['reviewed'],strict=True) if t in mask]
            check(evidence(pairs)==panel['units'][m][part],'individual reviewed propositions')
    print('Atomic replay OK')


def verify_selection():
    dev=json.loads((FOLDER/'selection.json').read_text('utf8'))
    know=json.loads((FOLDER/'receipts.json').read_text('utf8'))
    check(dev['selected']==know['selected'],'locked selection')
    grid=dev['grid']
    candidates=set()
    scores=[]
    names=['off','joint','uncertain','learned']
    limits={}
    for subset,group in dev['limits'].items():
        goal=['strict','missed']+(['fp'] if subset=='balanced' else [])
        limits[subset]={k:min(limit,*[v[k] for v in group['references']])
            for k,limit in zip(goal,[4,7,12])}
        check(limits[subset]==group['cap'],'calibration caps')
    for row in grid:
        gate,cut,band=[row['config'][k] for k in ('gate','cut','band')]
        check(cut in (-.12,-.06,0,.06,.12) and band in (0,.06) and gate in names,'grid coverage')
        candidates.add((gate,cut,band))
        for key,s,r,u in [('balanced',48,48,0),('risk',0,48,0),('cross',216,144,72)]:
            t=row[key]
            truth=''.join(k[0]*v for k,v in t['confusion'].items())
            guess=''.join(k[1]*v for k,v in t['confusion'].items())
            check(count(truth,guess)==t and (s,r,u)==(t['s'],t['r'],t['u']),'grid confusion')
        cost=[max(0,row[q][k]-val) for q,v in limits.items() for k,val in v.items()]
        ranks=[max(cost),sum(cost),max(0,36-row['cross']['confusion']['UU']),
               -row['balanced']['correct'],-row['cross']['correct'],abs(cut),band,names.index(gate),cut]
        check(ranks==row['rank'] and (not any(cost))==row['within_caps'] and
              ranks[:2]==[row['max_excess'],row['total_excess']],'grid decision order')
        scores.append(ranks)
    check(len(candidates)==len(grid)==40 and scores==sorted(scores)
          and grid[0]['config']==know['selected'],'grid order')
    cells=fetch('cross_dev')['rows']
    y=''.join(r['truth'][k] for r in cells for k in ('a','b'))
    x=''.join(r['votes'][k][METHODS.index('X')] for r in cells for k in ('a','b'))
    check(count(y,x)==grid[0]['cross'],'development continuity')
    print('Development selection OK')


def verify_ordering():
    data=json.loads((FOLDER/'ordering.json').read_text(encoding='utf8'))
    tests={r['id']:r for p in ('cross_test','numeric','speech') for r in fetch(p)['rows']}
    counts=defaultdict(lambda:defaultdict(Counter))
    why=defaultdict(Counter)
    seen=set()
    for row in data['rows']:
        name=row['test']
        a,b=(tests[i] for i in row['ids'])
        check(a['group']==b['group'] and a!=b,'ranking table group')
        token=(name,a['group'],a.get('word'))
        check(token not in seen,'repeated grid')
        seen.add(token)
        expected=[(r,k) for r in (a,b) for k in row['views']]
        y=''.join(r['truth'][k] for r,k in expected)
        check(y in ('SRRS','RSSR') and y==row['truth'],'ranking table truth')
        for k,m in [('chosen','X'),('ungated','no_gate')]:
            p=''.join(r['votes'][v][METHODS.index(m)] for r,v in expected)
            check(p==row[k],('ranking reference',k))
        for method,rank in row['ranks'].items():
            check(len(rank)==4 and set(rank)==set('0123'[:len(set(rank))]),'dense ranks')
            score=counts[name][method]
            score['groups']+=1
            possible=False
            for cut in '0123':
                if ''.join('R' if t<=cut else 'S' for t in rank)==y:
                    possible=True
            ties=any(rank[i]==rank[j] for i in (0,3) for j in (1,2))
            category='separable' if possible else ('border' if ties and
                all(rank[i]>=rank[j] for i in range(4) for j in range(4)
                    if y[i]=='S' and y[j]=='R') else 'inverted')
            score[category]+=1
            for i in range(4):
                if y[i]=='S':
                    for flip,key in ((1,'evidence'),(2,'claim')):
                        score[key]+=int(rank[i]>rank[i^flip])
                        score['tie_'+key]+=int(rank[i]==rank[i^flip])
            if method=='X':
                if row['chosen']==y:
                    check(possible and row['ungated']==y,'rank success impossible')
                    cause='perfect'
                elif row['ungated']==y:
                    check(possible,'rank cannot precede gate')
                    cause='stop'
                else:
                    cause='threshold' if possible else 'order'
                why[name][cause]+=1
    check(len(seen)==364 and set(counts)==set(data['summary']) and len(counts)==18,'rank group count')
    for name,stats in data['summary'].items():
        check(set(counts[name])==set(stats['scores'])==set('X c a article delta edits'.split()),
              'ranking score set')
        for k,values in stats['scores'].items():
            check(counts[name][k]==Counter(values),('ranking counts',name,k))
        check(why[name]==Counter(stats['breakdown']),'rank interpretation')
    # Recompute the best shared result by trying all divisions of the joint order,
    # independent of the sweep on endpoints used by direction_limits.py.
    ceilings=json.loads((FOLDER/'limits.json').read_text(encoding='utf8'))
    check(ceilings.keys()==data['summary'].keys(),'shared cut conditions')
    for name,entry in ceilings.items():
        ref=[r for r in data['rows'] if r['test']==name]
        ranks=entry['ranks']
        all_values={v for row in ranks for v in row}
        check(all_values==set(range(len(all_values))) and
              all(type(x) is int for row in ranks for x in row),'condition ranks')
        counts=Counter()
        local=0
        for r,order in zip(ref,ranks,strict=True):
            dense=''.join(str(sorted(set(order)).index(x)) for x in order)
            check(dense==r['ranks']['X'],'within-grid rank order')
            ok=[i for i in all_values if ''.join('R' if v<=i else 'S' for v in order)==r['truth']]
            local+=int(bool(ok))
            counts.update(ok)
        check(entry['local']==local==data['summary'][name]['scores']['X']['separable']
              and entry['shared']==max(counts.values(),default=0)
              and entry['shared']>=data['summary'][name]['breakdown']['perfect'],'shared cut bounds')
    print('Ordering checks',len(seen),'shared cut checks',len(ceilings))


def verify_table():
    with (FOLDER/'scores.csv').open(encoding='utf-8-sig',newline='') as f:
        table=list(csv.DictReader(f))
    seen=set()
    for row in table:
        key=tuple(row[k] for k in ('study','panel','view','method','reference'))
        check(key not in seen,('duplicate',key))
        seen.add(key)
        t={k:int(row[k]) for k in (a+b for a in 'SRU' for b in 'SRUX')}
        s,r,u=[sum(t[k+q] for q in 'SRUX') for k in 'SRU']
        check(int(row['n'])==s+r+u and [s,r,u]==[int(row[k]) for k in
              ('supported','refuted','insufficient')],('row totals',key))
        for field,x in [('false_as_true',t['RS'] if r else ''),('all_missed',r-t['RR'] if r else ''),
                        ('true_as_false',t['SR'] if s else ''),
                        ('correct',t['SS']+t['RR']+t['UU'] if s else ''),
                        ('invalid',sum(t[k+'X'] for k in 'SRU')),('withheld',sum(t[k+'U'] for k in 'SRU'))]:
            check(row[field]==str(x),(field,key))
    print('CSV groups',len(table))


def verify_formats():
    """Derive expectations only from each view's role; reconstruct paired counts independently."""
    data=fetch('formats')
    rows=data['rows']
    check(len(rows)==48 and len({r['group'] for r in rows})==24,'new numeric scenes')
    modes=[a+b for a in 'LPG' for b in 'LPG']+['outside_L','outside_G']
    singles=['literal','decimal']
    names=[a+b for a in modes for b in ('_high','_low')]+singles
    for r in rows:
        check(set(r['votes'])==set(names)==set(r['truth']),'unexpected format')
        for k in names:
            y='U' if k.startswith('outside') else ('S' if r['above']==k.endswith('_high') else 'R')
            check(r['truth'][k]==y and len(r['votes'][k])==len(METHODS) and
                  set(r['votes'][k])<={'S','R','U','X'},'checked representation truth')
    for scope in ('all','mass','distance'):
        sample=[r for r in rows if scope=='all' or r['axis']==scope]
        size=48 if scope=='all' else 24
        check(len(sample)==size and sum(r['edge'] for r in sample)==size//3 and
              len({(r['group'],r['above']) for r in sample})==size and
              len({r['group'] for r in sample})==size//2,'scene balance')
        for idx,method in enumerate(METHODS):
            out=data['summary'][scope][method]
            check(set(out['scores'])==set(modes+singles),'all representations')
            for style,g in out['scores'].items():
                keys=[x for x in names if x==style or x.startswith(style+'_')]
                a=[(r['group'],r['truth'][k],r['votes'][k][idx]) for r in sample for k in keys]
                misses=[u for u,y,v in a if y!=v]
                check(g==dict(n=len(a),correct=len(a)-len(misses),perfect=size//2-len(set(misses)),
                       confusion=dict(Counter(y+v for u,y,v in a))),'scene score')
            alternatives={k+'_LL':(k,'LL') for k in modes[1:9]}
            for a,b in [('LP','LG'),('PL','GL'),('outside_G','outside_L'),
                        ('literal','decimal'),('LL_high','literal')]:
                alternatives[a+'_'+b]=a,b
            check(set(alternatives)==set(out['changes']),'all measurement contrasts')
            for k,(a,b) in alternatives.items():
                mark=Counter()
                for r in sample:
                    for suf in ([''] if b in singles else ['_high','_low']):
                        left,right=a+suf,b+suf
                        v=r['votes'][left][idx]
                        w=r['votes'][right][idx]
                        mark[v==r['truth'][left],w==r['truth'][right]]+=1
                        mark['change']+=int(v!=w)
                        mark['total']+=1
                check(out['changes'][k]==dict(changed=mark['change'],both=mark[True,True],
                     fixed=mark[False,True],lost=mark[True,False],n=mark['total']),
                     'case-aligned quantity changes')
    print('Unit representations',len(rows),'claims',len(rows)*len(names),'judgments per method')


def verify_receipts():
    """Independently reconstruct recorded counts and the ordering of test events."""
    from datetime import datetime
    doc=json.loads((FOLDER/'receipts.json').read_text(encoding='utf8'))
    units=doc['measurements']
    ticks=doc['events']
    schedule=doc['layer_schedule']
    aux=schedule['groups']
    overall=doc['total']
    check(len(units)==overall['panels']==32 and
          overall['model_inputs']==sum(r['n'] for r in units.values()) and
          overall['stages']==96 and overall['records']==len(ticks),'measurement counts')
    seconds=overall['seconds']
    check(math.isclose(overall['hours']*3600,sum(seconds.values())),'recorded hours')
    for name in ('baseline','NLI','newer'):
        check(math.isclose(seconds[name],sum(item['signals'][name]['seconds']
                                        for item in units.values())),name+' total time')
    dt=datetime.fromisoformat
    def when(name):
        return dt(ticks[name]['utc'])
    for k in ('article','search','cross_test','numeric','speech'):
        info=units[k]
        check(when('method/selected')<dt(info['signals']['baseline']['first'])
            <dt(info['measured']['utc'])<=when('predictions/'+k+'.lock')
            <=when('comparisons/'+k+'.lock'),'timing '+k)
        if k in ('article','search'):
            check(when('reading/J/ratings.lock')<when('witness/answers.lock')
                <when('review20/packet.lock')<when('witness/backing.lock')
                <when('predictions/'+k+'.lock'),'blind reader priority')
    for k in ('formats','formats_controls'):
        check(when('comparisons/numeric.lock')<=dt(units[k]['registered'])
              <=dt(units[k]['signals']['baseline']['first'])<dt(units[k]['measured']['utc'])
              <=when('comparisons/formats.outputs.lock')<=when('comparisons/formats.lock'),
              'numeric follow-up sequence '+k)
    check(set(schedule['used'])==set(aux) and 'article' not in aux,'measurements eligible for grouping')
    if aux:
        check(schedule['pilot']['n']==48 and schedule['pilot']['reference_rows']==8,
              'grouped reader admission')
        for k,g in aux.items():
            info=units[k]
            n=info['n']
            check(n+3==g['inputs'] and g['chunks']==(n+8)//6 and
                  3+math.ceil(n/200)<=g['checked']<=4+math.ceil(n/200)
                  and g['reference_seconds']>0,'serial reference sample '+k)
            check(dt(schedule['plan']['utc'])<dt(schedule['pilot']['utc'])
                  <dt(info['signals']['newer']['first'])<=dt(g['utc'])<=dt(info['measured']['utc']),
                  'grouped execution sequence '+k)
    opt=doc['parameter_transfers']
    check(set(opt['used'])=={'baseline','newer'} and set(opt['trials'])<=set(opt['used']),
          'placement records')
    for k,trial in opt['trials'].items():
        subset=trial['after_warmup']
        check(trial['n']==48 and trial['pairs']==(48 if k=='baseline' else 8)
              and 0<subset['original']<trial['original'] and 0<subset['fast']<trial['fast']
              and trial['accepted']==(subset['fast']<=.95*subset['original'])
              and dt(opt['plan']['utc'])<=dt(trial['utc']),'paired placement trials')
    for key,groups in opt['used'].items():
        for k,g in groups.items():
            check(k!='article' and (key!='baseline' or k!='search')
                  and opt['trials'][key]['accepted'],'placement treatment')
            if key=='newer':
                check(k in aux and g['checks']==aux[k]['chunks_sha']
                      and g['reference_seconds']==aux[k]['reference_seconds'],'reader chunks')
            m=units[k]
            n=m['n']
            check(g['inputs']==n+3 and g['moves']>0 and g['reference_seconds']>0 and
                  3+math.ceil(n/200)<=g['checked']<=4+math.ceil(n/200)
                  and dt(opt['trials'][key]['utc'])<=dt(m['signals'][key]['first'])
                  <dt(g['utc'])<=dt(m['measured']['utc']),'transfer control records')
    print('Measurements',len(units),overall['model_inputs'],'grouped panels',len(aux))


def main():
    report=fetch('metrics')
    catalogue={k:verify_news(k,report) for k in ('article','search')}
    catalogue['matched']=verify_matched(report)
    verify_controls(report)
    print('Other corners, single-reader directions, N neutral by truth and X',
          neighborhood(fetch('cross_test')['rows']))
    verify_ordering()
    verify_selection()
    verify_readings(report,catalogue)
    verify_supplement(report)
    verify_table()
    verify_feedback(report)
    verify_atomic()
    verify_ledger()
    verify_formats()
    verify_receipts()
    print('Independent checks OK')


if __name__=='__main__':
    main()
