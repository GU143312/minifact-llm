"""Audit published news confusion counts and risk arithmetic using only Python's standard library."""
from collections import Counter, defaultdict
import json
import math
from pathlib import Path


def check(value,why='invalid results'):
    if not value:
        raise ValueError(why)


def readback(path):
    return json.loads(path.read_text('utf-8'))


def upper(k,n):
    """One-sided 97.5% bound by inverting binomial tails in log space."""
    check(0<=k<=n and n>0)
    if k==n:
        return 1.
    # Solve for the probability of at least n-k failures.
    idx=range(n-k,n+1)
    coeff=[math.lgamma(n+1)-math.lgamma(i+1)-math.lgamma(n-i+1) for i in idx]
    left,right=0.,1.
    for _ in range(50):
        mid=(left+right)/2
        a,b=math.log(mid), math.log1p(-mid)
        tail=math.fsum(math.exp(x+i*a+(n-i)*b) for x,i in zip(coeff,idx))
        if tail<0.025:
            left=mid
        else:
            right=mid
    return 1-(left+right)/2


def raw_counts(truth,votes):
    check(len(truth)==len(votes) and set(truth)<=set('SRU') and set(votes)<=set('SRUX'))
    pairs=Counter(zip(truth,votes))
    return dict(n=len(votes),strict=pairs['R','S'],
              missed=sum(pairs['R',c] for c in 'SUX'),fp=pairs['S','R'],
              correct=sum(pairs[c,c] for c in 'SRU'),abstain=votes.count('U'),
              retained=pairs['U','U'],invalid=votes.count('X'),
              true_hit=pairs['S','S'],false_hit=pairs['R','R'])


def counts(rows,table,arm='main',ref='truth',negative=False):
    y=[r[ref] for r in rows]
    check(table['n']==len(y) and Counter(y)==table['labels'] and
          all(set(r[arm])==set(table['methods']) for r in rows),'Changed denominator')
    for method,col in table['methods'].items():
        z=[r[arm][method] for r in rows]
        raw=raw_counts(y,z)
        for key in ('strict','missed','fp','abstain','retained','invalid'):
            check(col[key]==raw[key],arm+' '+method+' '+key)
        if negative:
            check('accuracy' not in col and 'correct' not in col and set(y)=={'R'})
        else:
            check(col['correct']==raw['correct'])
            if 'accuracy' in col:
                check(abs(col['accuracy']-raw['correct']/len(y))<1e-12)


def alternatives(rows,table):
    y=[r['truth'] for r in rows]
    d=[r['main']['D'] for r in rows]
    for method,block in table.items():
        pair=block['pair']
        z=[r['transfer' if method.startswith('A') else 'main'][method] for r in rows]
        check(pair['change_count']==sum(t!=w for t,w in zip(d,z)))
        if 'S' in y:
            wins=sum(e==c!=b for e,b,c in zip(y,d,z))
            losses=sum(e==b!=c for e,b,c in zip(y,d,z))
            check((pair['wins'],pair['losses'],pair['net'])==(wins,losses,wins-losses))
        for metric,change in pair['risk_changes'].items():
            if metric=='strict':
                category,bad='R',{'S'}
            elif metric=='missed':
                category,bad='R',{'S','U','X'}
            else:
                check(metric=='fp')
                category,bad='S',{'R'}
            def events(votes):
                return {i for i,(key,value) in enumerate(zip(y,votes)) if key==category and value in bad}
            old,new=events(d),events(z)
            n=y.count(category)
            added=len(new-old)
            removed=len(old-new)
            check((change['n'],change['new'],change['removed'],change['net'])==
                  (n,added,removed,len(new)-len(old)))
            bound=upper(added,n)-(1-upper(n-removed,n))
            check(abs(change['net_upper95_iid']-bound)<1e-10,'Paired risk bound changed')
            check(change['nonincrease_supported']==(bound<=0 and pair['delta_ci95'][metric][1]<=0))
        if 'S' in y:
            gates=[5*sum(u==v for u,v in zip(y,z))>4*len(y),
                   20*(wins-losses)>=len(y),
                   pair['delta_ci95']['accuracy'][0]>0,pair['delta_ci95_per_row']['accuracy'][0]>0,
                   4*raw_counts(y,z)['fp']<=y.count('S')]
        else:
            gates=[]
        response=raw_counts(y,z)
        gates.extend([10*response['strict']<=y.count('R'),20*response['missed']<=3*y.count('R')])
        for key,change in pair['risk_changes'].items():
            gates.append(change['net']<=0)
            if key!='fp':
                gates.append(change['nonincrease_supported'])
        check(all(gates)==block['all_numerical'],'Wrong numerical acceptance')


def check_patterns(rows,stats):
    # Independently invert the count frontier. Use minimum false positives for
    # each exact detection count, and tuple keys in a different method order.
    sample=[r for r in rows if r['panel']=='balanced']
    fp_limit=min(50,sum(r['truth']=='S' and r['main']['D']=='R' for r in sample))
    for tag,arms in [('controls',[]),('same_two',['main']),('including_archive',['transfer','main']),
                     ('any_search_view',['target','diverse','lead','transfer','main'])]:
        groups=defaultdict(Counter)
        for r in sample:
            label=tuple(r[a][m] for a in arms for m in sorted(r[a],reverse=True)) if arms else (
                        r['main']['C'],r['main']['D'])
            groups[label][r['truth']]+=1
        q=stats[tag]
        check(len(groups)==q['patterns'] and sum(len(g)==2 for g in groups.values())==q['mixed_patterns'])
        check(sum(sum(g.values()) for g in groups.values() if len(g)>1)==q['mixed_cases'])
        for k in ('selection_only','unrestricted_label'):
            best={0:0}
            errors=0
            for labels,t in groups.items():
                allowed=set(labels) if k=='selection_only' else set('SRU')
                errors+=min(sum(t.values())-t[z] for z in allowed)
                actions={(t['R'],t['S']) if z=='R' else (0,0) for z in allowed}
                nxt={}
                for gain,cost in actions:
                    for hit,fp in best.items():
                        nxt[gain+hit]=min(nxt.get(gain+hit,401),cost+fp)
                best=nxt
            series=[max((h for h,p in best.items() if p<=bound),default=None) for bound in range(201)]
            check(series==q[k]['detections_by_fp'],'Incorrect risk slider')
            largest=series[fp_limit]
            smallest=min((p for h,p in best.items() if h>=170),default=None)
            check(q[k]['max_correct']==400-errors and q[k]['max_detected']==largest and
                  q[k]['min_fp_for_miss_limit']==smallest and
                  q[k]['min_missed']==(None if largest is None else 200-largest))


def verify(public,data):
    check_patterns(public["news"],data["hard_votes"])
    news=data['news']
    check([len(public[t]) for t in ['news','science']]==[600,260])
    groups=defaultdict(list)
    for r in public['news']:
        groups[r['group']].append(r)
    check(len(groups)==400)
    for pair in groups.values():
        check(len({r['site'] for r in pair})==1)
        check(sorted((r['panel'],r['truth']) for r in pair) in
              [[('balanced','R'),('balanced','S')],[('risk','R')]])
    for name,key in [('balanced','main'),('risk','extra')]:
        rows=[r for r in public['news'] if r['panel']==name]
        neg=name=='risk'
        panel=news[key]
        prior=data['transfer'][name]
        check(len(rows)==(200 if neg else 400))
        counts(rows,panel['overall'],negative=neg)
        counts(rows,prior,'transfer',negative=neg)
        for arm,table in panel['retrieval']['views'].items():
            counts(rows,table,arm,negative=neg)
        alternatives(rows,{**panel['vs_D'],**prior['vs_D']})
        if 'stable' in panel['syntax']:
            for m,o in panel['syntax']['stable'].items():
                choices=[list(r['q']['maxima'][m].values()) for r in rows]
                unique=[c for c in choices if len(''.join(c))==3]
                check(o['unique_all']==len(unique))
                check(o['unique_changed']==sum(len(set(c))>1 for c in unique))
                check(o['no_common_winner']==sum(not any(all(t in e for e in c) for t in 'SRU')
                                               for c in choices))
        for branch,table in [('single','rebatch'),('single_robust','separated')]:
            for m in ('V','W'):
                s=raw_counts([r['truth'] for r in rows],[r['isolation'][branch][m] for r in rows])
                expected=data['isolation'][name][table]['end']['methods'][m]
                check(all(s[k]==expected[k]for k in ('strict','missed','fp','abstain','invalid')))
                if not neg:
                    check(s['correct']==expected['correct'])
        largest=data['selection'][name]['any_search_view']['extremes']
        for tag in ['R'] if neg else ['R','S']:
            selected=[r for r in rows if r['truth']==tag]
            pool=[set(z for k in ('main','transfer','lead','target','diverse')
                   for z in r[k].values()) for r in selected]
            lack=sum(tag not in vals for vals in pool)
            check(lack==largest['missed' if tag=='R' else 'unreachable_support'])
            check(sum(s==({'S'} if tag=='R' else {'R'}) for s in pool)==
                largest['strict' if tag=='R' else 'fp'])
        if not neg:
            check(largest['correct']==len(rows)-largest['missed']-largest['unreachable_support'])
        print(name,len(rows),'ok')
    # Replicate direct standardization with exact rational arithmetic.
    from fractions import Fraction
    main=[r for r in public['news'] if r['panel']=='balanced']
    for flag in ('attributed','number'):
        for y in 'SR':
            group=[r for r in main if r['truth']==y]
            stats=data['source_mix'][flag][y]
            for key,results in stats['events'].items():
                bad={'strict':'S','missed':'SUX','accepted':'S','fp':'R'}[key]
                for method,value in results.items():
                    totals=Counter()
                    for r in group:
                        k=(r['site'],r[flag])
                        totals[k]+=1
                        if r['transfer' if method.startswith('A') else 'main'][method] in bad:
                            totals[k+('bad',)]+=1
                    z,q=Fraction(0),0
                    for site,(w,t) in stats['sizes'].items():
                        check((w,t)==(totals[site,False],totals[site,True]))
                        if w and t:
                            q+=w+t
                            z+=(w+t)*(Fraction(totals[site,True,'bad'],t)-Fraction(totals[site,False,'bad'],w))
                    check(sum(sum(g) for g in stats['sizes'].values())==200)
                    check(value['n']==q and (abs(value['by_count']-float(z/q))<1e-12 if q
                                             else value['by_count'] is None))
    audit=[r for r in public['news'] if 'audit' in r]
    check(len(audit)==80)
    for name in ('initial','pool','updated'):
        report=data['evidence_limit']['sets'][name]
        raw=[(r['truth'],r['pool']['label'] if name=='pool' else
              r['audit']['before' if name=='initial' else 'after']) for r in audit]
        table=Counter(y+e for y,e in raw)
        check(report['joint']==table)
        for kind in ('withhold','directions'):
            follow=kind=='directions'
            missed=table['RU']+(table['RS'] if follow else 0)
            wrong=table['SU']+missed+(table['SR'] if follow else 0)
            limit=report[kind]
            check(limit['whole_correct_at_most']==400-wrong)
            check(limit['correct_at_most']==80-wrong)
            check(limit['strict_at_least']==(table['RS'] if follow else 0))
            check(limit['missed_at_least']==missed and limit['miss_slack']==30-missed)
    for name,group in [(news['audit'],('main','augmented')),(data['transfer']['supplement'],('transfer','new_transfer'))]:
        for m,block in name['risks_by_reading'].items():
            for action,(a,b) in zip(['added','removed'],[group,group[::-1]]):
                changes=[r for r in audit if r['truth']=='R' and r[a][m]!='S' and r[b][m]=='S']
                check(block['strict'][action]['after']==Counter(r['audit']['after'] for r in changes))
    counts(audit,news['audit']['original']['start'])
    counts(audit,news['audit']['original']['end'],'augmented')
    counts([dict(r,full=r['pool']['decision']) for r in audit],data['pool80']['source']['end'],'full')
    check(sum(r['pool']['passages'] for r in audit)==473)
    for m in ('V','W'):
        checked=[r for r in audit if 'targets' in r and r['audit']['after']=='S' and
                 r['audit']['content']=='R']
        check(len(checked)==10)
        paired=sum(r['new_targets']['quote'][m]=='S' and r['new_targets']['content'][m]=='R'
                   for r in checked)
        check(paired==data['question']['opposed']['after'][m]['both_correct'])
    science=data['science']
    rows=public['science']
    check(len({r['group'] for r in rows})==260)
    counts(rows,science['full'])
    known=[r for r in rows if r['truth']!='U']
    counts(known,science['evidence'])
    counts(known,science['sham'],'sham')
    counts(known,science['only'],'only')
    counts([r for r in rows if r['truth']=='U'],science['no_rationale'])
    for arm,v in science['position']['coverage'].items():
        check(v==sum(r['cover'][arm] for r in known))
    for m,v in science['position']['citation'].items():
        for y,record in v['direction'].items():
            matched=[r for r in known if r['truth']==y and r['cited'][m]]
            check(len(matched)==record['n'])
            for arm in ('main','only'):
                check(Counter(r[arm][m] for r in matched)==record[arm])
    for m,e in science['removal']['removed'].items():
        hit=[r for r in known if r['main'][m]==r['truth']]
        check(len(hit)==e['original_correct']['n'])
        check(sum(r['gap'][m]=='U' for r in hit)==e['original_correct']['unknown'])
        check(sum(r['sham'][m]=='U' for r in hit)==e['sham_unknown'])
    for m,by_code in science['contrast'].items():
        for code,record in by_code.items():
            check(record['added']==sum(r['sham'][m]!=code==r['gap'][m] for r in known))
            check(record['removed']==sum(r['sham'][m]==code!=r['gap'][m] for r in known))
    sub=[r for r in rows if 'reading' in r]
    check(Counter(r['truth'] for r in sub)=={'U':60,'R':20,'S':20})
    for kind,v in data['abstracts']['by_reference'].items():
        group=[r['reading'] for r in sub if r['truth']==kind]
        check(Counter(r['label'] for r in group)==v['labels'])
        check(sum(r['covered'] and r['label']==kind for r in group)==v['same_covered'])
    for m,vals in data['abstracts']['without_rationale'].items():
        paired=Counter((r['main'][m],r['reading']['label']) for r in sub if r['truth']=='U')
        check(paired=={(v,k):n for v,d in vals.items() for k,n in d.items()})
    print('supplement and abstract contrasts ok')


def check_history(extra,result):
    """The regression rows follow the preceding release's public order, without text or IDs."""
    source=Path(__file__).resolve().parents[1]/'reports/alignment_20261216/decisions'
    old=readback(source/'claims_test.json')
    ratings={r['id']:r for r in readback(source/'basis.json')}
    mapping={'SUPPORTED':'S','REFUTED':'R','NOT_ENOUGH_INFO':'U',None:'X'}
    groups={'balanced':[],'risk':[]}
    for i,(r,d) in enumerate(zip(old,extra,strict=True)):
        scores={m:mapping[r['main'][k]] for m,k in
                     [('A0','adapt'),('A1','score'),('A2','verify'),('D','D'),('C','C')]}
        row=dict(truth=mapping[r['truth']],main={**scores,**d['main']})
        if not r['extra']:
            row['gap']=d['changed']
            y=r['review'] if 'review' in r else ratings[r['id']]
            row.update(unknown=y['relation']=='NOT_ENOUGH_INFO',cause=y['reason'])
        groups['risk' if r['extra'] else 'balanced'].append(row)
    check(len(groups['balanced'])==304 and len(groups['risk'])==577)
    for p,items in groups.items():
        counts(items,result[p],negative=p=='risk')
    main=groups['balanced']
    incorrect=[r for r in main if r['truth']!=r['main']['A1']]
    unknown=[r for r in incorrect if r['unknown']]
    scope=[r for r in unknown if r['cause']=='scope']
    check([len(w) for w in (incorrect,unknown,scope)]==[70,54,31])
    for k,items in [('old_errors',incorrect),('old_insufficient',unknown),('old_scope',scope)]:
        counts(items,result['errors'][k])
    for k in 'PKG':
        counts_by_pair=Counter(r['main'][k]+r['gap'][k] for r in main)
        check(counts_by_pair==result['changes'][k])
    for k in ['D','P','A1']:
        pair=result['contrast'][k]['pair']
        hit=lambda v:{j for j,t in enumerate(main) if t['main'][v]==t['truth']}
        check(pair['wins']==len(hit('K')-hit(k)) and pair['losses']==len(hit(k)-hit('K')))
    print('historical Snopes 304 + 577, swaps and old error subsets ok')


if __name__=='__main__':
    folder=Path(__file__).resolve().parents[1]/'reports/essential_20261217'
    verify(readback(folder/'decisions.json'),readback(folder/'external.json'))
    check_history(readback(folder/'snopes.json'),readback(folder/'development.json')['snopes'])
