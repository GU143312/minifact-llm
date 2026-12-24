"""Extra comparison panels registered after the first two new baselines were known."""
from collections import Counter
from .core import require, unique, labels, read, RUN, sha
from .scoring import summary, shift, effect, metric, change, transitions, audit_risk


def attach(news):
    from . import transfer, question
    extra=unique(labels('enriched'))
    base=unique(labels('news'))
    def fetch(folder):
        path=folder/'output.json'
        require(sha(path)==read(folder/'sealed.json')['output'],'Diagnostic output was changed')
        return read(path)
    current=unique(fetch(transfer.ROOT/'news'))
    update=unique(fetch(transfer.ROOT/'enriched'))
    questions=fetch(question.ROOT)
    used=set()
    def judgments(key):
        used.add(key)
        return {task:{m:d['vote'] for m,d in x.items()} for task,x in questions[key].items()}
    for row in news:
        cid=row['id']
        k=base[cid]['cases']['main']
        row['transfer']=current[k]['votes']
        if cid in extra:
            r=extra[cid]
            require(k==r['original'] and 'audit' in row,'Unpaired supplementation')
            kk=r['cases'].get('main')
            row['new_transfer']=update[kk]['votes'] if kk else row['transfer']
            if r['content']!='-':
                row['targets']=judgments(k)
                row['new_targets']=judgments(kk or k)
    require(len(current)==600 and len(update)==73 and used==questions.keys(),
            'Unconsumed supplemental output')


def projection(row, value):
    focus=row['audit']
    return dict(id=row['id'],group=row['group'],truth=row['truth'],after=focus['after'],
                content=focus['content'],main=row[value],augmented=row['new_'+value])


def archive(rows,intervals=True):
    report={}
    for name,neg in (('balanced',False),('risk',True)):
        part=[dict(r,main={**r['main'],**r['transfer']}) for r in rows if r['panel']==name]
        require(len(part)==(200 if neg else 400) and
             all(set(r['transfer'])=={'A0','A1','A2'} and r['transfer']['A0'] in 'SRU' and
             r['transfer']['A1'] in 'SRU' and r['transfer']['A2'] in 'SRU' for r in part),
             'Unrecognized transfer decision')
        d=summary([dict(r,main=r['transfer']) for r in part],negative=neg)
        if intervals:
            d['vs_D']={k:effect(part,'D',k) for k in ['A0','A1','A2']}
            d['component']={k+'_'+m:effect(part,k,m) for k,m in [('C','A0'),('A0','A1'),('A1','A2')]}
        report[name]=d
    audit=[projection(t,'transfer') for t in rows if 'audit' in t]
    require(len(audit)==80 and all(x['main']==x['augmented'] for x in audit
              if not next(t for t in rows if t['id']==x['id'])['audit']['additions']),
             'A reading changed without new evidence')
    report['supplement']=dict(risks_by_reading=audit_risk(audit),source=shift(audit,'main','augmented'),
        after=shift([r for r in audit if r['after'] in 'SR'],'main','augmented','after'),
        uncertain=shift([r for r in audit if r['after']=='U'],'main','augmented','after',slim=True),
        transitions=transitions(audit,'main','augmented'))
    return report


def dual(rows):
    out={}
    require(rows and all(set(r['targets'])=={'quote','content'} and
            set(r['new_targets'])=={'quote','content'} for r in rows),'Missing target condition')
    for level,free,key in [('before','main','targets'),('after','augmented','new_targets')]:
        levels={}
        for m in ('V','W'):
            tab=Counter()
            base=Counter()
            for r in rows:
                left,right=(r[key][task][m] for task in ('quote','content'))
                z=r[free][m]
                require(left in 'SRUX' and right in 'SRUX' and z in 'SRUX','Unknown target verdict')
                tab[left+right]+=1
                base[z]+=1
            s=dict(n=len(rows),joint=dict(tab),changed=sum(n for k,n in tab.items() if k[0]!=k[1]),
                   free=dict(base))
            if level=='after':
                def scored(task):
                    label='after' if task=='quote' else task
                    usable=[t for t in rows if t['audit'][label]!='A']
                    y=[t['audit'][label] for t in usable]
                    base=[t[free][m] for t in usable]
                    focused=[t[key][task][m] for t in usable]
                    return dict(n=len(y),excluded=len(rows)-len(y),labels=dict(Counter(y)),
                                free=metric(y,base),focused=metric(y,focused),change=change(y,base,focused))
                s['quote']=scored('quote')
                s['content']=scored('content')
                clean=[r for r in rows if 'A' not in (r['audit']['after'],r['audit']['content'])]
                s['joint_n']=len(clean)
                s['free_correct']=sum(r[free][m]==r['audit']['after']==r['audit']['content'] for r in clean)
                s['both_correct']=sum(r[key]['quote'][m]==r['audit']['after'] and
                                      r[key]['content'][m]==r['audit']['content'] for r in clean)
            levels[m]=s
        out[level]=levels
    return out


def questions(rows):
    picked=[r for r in rows if 'audit' in r and r['audit']['content']!='-']
    contested=[r for r in picked if r['audit']['after']=='S' and r['audit']['content']=='R']
    require(len(picked)==38 and len(contested)==10 and
            all(r['audit']['additions'] or r['targets']==r['new_targets'] for r in picked),
            'Missing target or changed question')
    resolved=[t for t in picked if t['audit']['content'] in 'SR']
    return dict(n=len(picked),refs=dict(Counter(r['audit']['after']+r['audit']['content']
                  for r in picked)),matched=dual(picked),opposed=dual(contested),
                  clear_content=dual(resolved),content_vs_source=dict(Counter(
                      t['truth']+t['audit']['content'] for t in resolved)))


def requirements(record,d,only_false=False):
    """Optimistic number of answers to correct, ignoring uncertainty and future regressions."""
    n=record['n']
    f=record['f']
    strict_limit=min(f//10,d['strict'])
    miss_limit=min((f*15)//100,d['missed'])
    strict_gap=max(0,record['strict']-strict_limit)
    miss_gap=max(0,record['missed']-miss_limit)
    out=dict(strict_limit=strict_limit,missed_limit=miss_limit,strict_gap=strict_gap,
             missed_gap=miss_gap,changes=max(strict_gap,miss_gap))
    if not only_false:
        limit=min(record['t']//4,d['fp'])
        need=max(4*n//5+1,d['correct']+(n+19)//20)
        fp=max(0,record['fp']-limit)
        out.update(fp_limit=limit,minimum_correct=need,fp_gap=fp,
                   accuracy_gap=max(0,need-record['correct']),
                   changes=max(max(strict_gap,miss_gap)+fp,need-record['correct']))
    return out


def margins(primary,transfer):
    out={}
    for name,tag in [('main','balanced'),('extra','risk')]:
        table={**primary[name]['overall']['methods'],**transfer[tag]['methods']}
        out[tag]={m:requirements(r,table['D'],name=='extra') for m,r in table.items()}
    return out
