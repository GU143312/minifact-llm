"""One primary C contrast. Keep raw vetoes, decisions, and labels distinct."""
from collections import Counter, defaultdict
import re

from direct_study.common import T,F,U,require
from evidence_study import revision_score as first
from evidence_study.caution import REASONS
from evidence_study.caution_data import PAIRS


def checked(row):
    require(set(row)=={'case','event','panel','truth','D','C','kind','original','veto','reason'} and
            re.fullmatch('[a-f0-9]{18}',row['case']) and row['panel'] in PAIRS and
            row['truth'] in (T,F,U) and all(row[k] in (T,F,U,None) for k in ('D','C')) and
            row['kind'] in ('none','value','date') and row['reason'] in REASONS and
            all(type(row[k]) is bool for k in ('veto','original')) and
            (not row['veto'] or row['original']) and row['veto']==(row['reason']=='conflict') and
            (row['kind']=='none')==(row['reason']=='clear') and
            (not row['original'] or row['reason'] not in ('clear','review')), 'Invalid guard row')


def rates(rows):
    def counts(part):
        v = Counter(r['truth'] for r in part)
        return dict(n=v.total(),supported=v[T],refuted=v[F],unknown=v[U])
    stopped = [r for r in rows if r['original'] and not r['veto']]
    return dict(before=counts(r for r in rows if r['original']),after=counts(r for r in rows if r['veto']),
                withdrawn=counts(stopped),advice_only=counts(r for r in rows if r['reason']=='review'),
                reasons={k:counts(r for r in stopped if r['reason']==k) for k in sorted(REASONS)
                         if any(r['reason']==k for r in stopped)})


def comparison(rows,m):
    """K is the original proposal, J is the restricted one. Only T may change to F."""
    baseline=first.pairs(rows,m)
    k_rows=[dict(r,veto=r['original']) for r in rows]
    k=first.pairs(k_rows,m+'_check')
    j=first.pairs(rows,m+'_check')
    items,complete=[],[]
    for pair in first.cluster(rows):
        def score(key):
            return sum(first.apply(r[m],r[key])==r['truth'] for r in pair)
        a,b=score('original'),score('veto')
        items.append(b-a)
        complete.append(int(b==2)-int(a==2))
    gain,loss=complete.count(1),complete.count(-1)
    require(j['correct']-k['correct']==sum(items) and j['both']-k['both']==gain-loss and
            baseline['strict']>=j['strict']>=k['strict'] and baseline['missed']>=j['missed']>=k['missed'] and
            baseline['fp']<=j['fp']<=k['fp'] and j['changed']<=k['changed'], 'Non-monotone gate')
    delta = dict(gain=gain,loss=loss,sign_p=first.sign_test(gain,loss),
                 unscaled_joint95=first.interval(complete),unscaled_item95=first.interval(items),
                 restored_true=k['rejected']-j['rejected'],missed_again=k['caught']-j['caught'],
                 nei_preserved_true=k['nei_shift']-j['nei_shift'])
    changed = [r for r in rows if r[m]==T and r['original'] and not r['veto']]
    require(len(changed)==k['changed']-j['changed'] and
            delta['restored_true']-delta['missed_again']==sum(items), 'Bad withdrawal counts')
    return dict(raw=baseline,K=k,J=j,from_K=delta,withdrawals=rates(changed)['reasons'])


def panel(rows):
    return dict(n=len(rows),proposals=rates(rows),**{m:comparison(rows,m) for m in ('C','D')})


def summary(rows):
    groups=defaultdict(list)
    for r in rows:
        checked(r)
        groups[r['panel']].append(r)
    require(len(rows)==len({r['case'] for r in rows})==1342 and
            Counter(r['panel'] for r in rows)=={k:2*n for k,n in PAIRS.items()}
            and len(first.cluster(rows))==671,'Missing or duplicate cases')
    main=panel(groups['year']+groups['number'])
    panels={k:panel(groups[k]) for k in PAIRS}
    raw,k,j=[main['C'][a] for a in ('raw','K','J')]
    gates=dict(fewer_false_alarms=j['fp']<k['fp'],strict=j['strict']<=k['strict'],
               missed=j['missed']<=k['missed'],pairs=j['both']>=k['both'],items=j['correct']>=k['correct'])
    original=dict(added=j['correct']>raw['correct'],strict=j['strict']<=raw['strict'],
                  missed=j['missed']<=raw['missed'],fp=j['fp']<=raw['fp'])
    return dict(main=main,panels=panels,gates=gates,against_original=original,meets_both=all(gates.values())
                and all(original.values()),humans=0,default_change=False)


def segments(added,earlier):
    """A separate, retrospective count of conflicts in individual, non-decisive extracts."""
    reference={r['case']:r for r in earlier if r['panel'] in ('history','news','extra')}
    require(len(reference)==1794 and len(added)==len({v['case'] for v in added})==19
            and all(r['veto'] is False for r in reference.values()),'Unexpected news reference')
    results=defaultdict(Counter)
    for p in added:
        r=reference[p['case']]
        require(set(p)=={'case','segments','conflicts'} and type(p['segments']) is int and
                type(p['conflicts']) is int and 1<=p['segments'] and 0<=p['conflicts']<=p['segments']
                and (r['kind']=='none' or (p['segments']==1 and not p['conflicts'])),'Invalid segment counts')
        out=results[r['panel']]
        out['located']+=1
        if p['conflicts']:
            out['conflict']+=1
            for m in ('D','C'):
                if r[m]==T:
                    out[m+('_fp' if r['truth']==T else '_caught')]+=1
    return {k:dict(v) for k,v in results.items()}
