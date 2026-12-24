"""From anonymous JSON to the headline results. Run directly with -I and NumPy.

No experiment package, checkpoints, private text, model outputs directory or network.
The previous standalone checker supplies the separate implementation of binomial
arithmetic, stratified/paired bootstrap and direction counting.
"""
from collections import Counter,defaultdict
from importlib.util import module_from_spec,spec_from_file_location
from itertools import product
from pathlib import Path
import json
import math
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'reports/repair_20261223'
spec=spec_from_file_location('old_replay',ROOT/'record_study/crosscheck.py')
prior=module_from_spec(spec)
spec.loader.exec_module(prior)
check,decision,ledger=prior.check,prior.pred,prior.ledger
KEYS=prior.DIRECTION
THREATS=[k for k in KEYS if k!='fp']
X,Y='aligned.X','joint.Y'
GROUPS=('late','early')
BASE=('literal.D','aligned.D')
PANELS=('balanced','retrieved','tokens','combined','larger','detail')
SPLITS={'cal':140,'earlier':200,'recent':200}
KINDS='original convert magnitude unit year period entity delete_false delete_true wrong_year'.split()


def read(name):
    return json.loads((OUT/(name+'.json')).read_text('utf8'))


def mask(used,unit,neutral,center,gap):
    # State values are signed integers with a scale of 10^7, settings in hundredths.
    s,u=np.asarray(unit,dtype=np.int64).T
    available=np.asarray(used,dtype=bool)
    accept=available & (u<neutral*100000)
    left=s<=(center-gap)*100000
    right=s>=(center+gap)*100000
    return np.where(accept & right,'S',np.where(accept & left,'R','U'))


def counts(y,out):
    pos,neg,extra,ins=[out[y==t] for t in ('S','R','extra','U')]
    def n(a,b):
        return int(np.count_nonzero(a==b))
    yes,no=n(pos,'S'),n(neg,'R')
    return dict(correct=yes+no,true_correct=yes,false_correct=no,fp=n(pos,'R'),
         missed=len(neg)-no,strict=n(neg,'S'),extra_strict=n(extra,'S'),
         extra_missed=len(extra)-n(extra,'R'),unknown_kept=n(ins,'U'),unknown_s=n(ins,'S'),
         unknown_r=n(ins,'R'),unknown_i=n(ins,'I'))


def bounds(n,ref):
    a,l,x=[ref[k] for k in 'ALX']
    cap={k:min(n*(10 if k.endswith('strict') else 15)//100,a[k],l[k]) for k in THREATS}
    full={k:min(v,x[k]) for k,v in cap.items()}
    full['fp']=min(n//4,a['fp'],l['fp'],x['fp']-1)
    full['correct']=max(8*n//5+1,x['correct']+1,max(a['correct'],l['correct'])+n//10)
    return dict(n=n,baseline=cap,required=full)


def loss(counts_by_group,control,num):
    def points(n,delta):
        return (20000*max(delta,0)+n)//(2*n)
    simple,complete,against=[],[],[]
    for name,n in SPLITS.items():
        t=counts_by_group[name]
        q=control[name]
        for k,b in q['limits']['baseline'].items():
            simple.append(points(n,t[k]-b))
            against.append(points(n,t[k]-q['reference']['X'][k]))
        for k,b in q['limits']['required'].items():
            complete.append(points(n,t[k]-b) if k!='correct' else points(2*n,b-t[k]))
    def sum_key(k):
        return sum(g[k] for g in counts_by_group.values())
    return [max(simple),sum(simple),max(complete),sum(complete),sum(against),-sum_key('correct'),
            -sum_key('unknown_kept'),sum_key('strict')+sum_key('extra_strict'),num]


def development():
    report=read('development')
    inputs=read('held_out')
    check(report['n'] in (936,1872) and set(inputs)==set(SPLITS),'development size')
    names=PANELS[:3] if report['n']==936 else PANELS
    keys=list(product(names,(1.5,6)))
    refs={}
    arrays={}
    for g,n in SPLITS.items():
        group=inputs[g]
        y,ok,*baselines=zip(*group['control'],strict=True)
        check(Counter(y)==dict(S=n,R=n,extra=n,U=120 if n==200 else 100),'old strata')
        check(all(type(x) is bool for x in ok),'old availability')
        actual={k:counts(np.array(y),np.array(v)) for k,v in zip('ALX',baselines,strict=True)}
        refs[g]=dict(reference=actual,limits=bounds(n,actual))
        scores=group['estimates']
        check([(r['title'],r['penalty']) for r in scores]==keys,'missing readout')
        arrays[g]=(np.array(y),ok,[np.asarray(r['values'],np.int64) for r in scores])
    check(report['reference']==refs,'development comparator')
    grid=[]
    for j,(t,p) in enumerate(keys):
        for u,s,g in product((45,60,75),range(-6,31,3),(0,3,6,9)):
            rule=dict(title=t,penalty=p,neutral=u,center=s,gap=g)
            stats={name:counts(y,mask(ok,z[j],u,s,g)) for name,(y,ok,z) in arrays.items()}
            i=len(grid)
            grid.append(dict(rule=rule,counts=stats,index=i,key=loss(stats,refs,i)))
    check(len(grid)==report['n'],'configurations')
    ranks=sorted(grid,key=lambda c:c['key'])
    check(ranks[0]==report['winner'] and
          min(ranks,key=lambda c:c['key'][5])==report['most_correct'],'development winner')
    check({t:next(c for c in ranks if c['rule']['title']==t) for t in names}==report['by_title'],
          'winner per block')
    for field,k in [('safe',0),('passed',2)]:
        check(sum(c['key'][k]==0 for c in ranks)==report[field],'development eligibility')
    return ranks[0]['rule']


def frozen(rows,values,rule):
    written={'original':'original.Y','supplement':'supplement.Y'}
    check(len(rows)==len(values)==720,'prediction size')
    for r,v in zip(rows,values,strict=True):
        check(r['id']==v['id'] and r['availability']==(v['a'] or v['c']),'availability')
    for k in values[0]['values']:
        side={'original':'a','supplement':'c','refit_A':'a','refit_C':'c'}.get(k)
        usable=[v[side] if side else v['a'] or v['c'] for v in values]
        numbers=[v['values'][k] for v in values]
        p=mask(usable,numbers,rule['neutral'],rule['center'],rule['gap'])
        arm=written.get(k,'joint.'+k)
        check(p.tolist()==[decision(r,arm) for r in rows],'fixed decisions '+arm)


def risk_limit(new,gone):
    return prior.largest(new,200)+prior.largest(200-gone,200)-1


def compare(rows,prior_name,title,report,strong=False):
    old,before=ledger(rows,prior_name)
    new,after=ledger(rows,title)
    delta=prior.bootstrap(rows,prior_name,title)
    check(old==report['before' if strong else 'metrics'],'comparator')
    check(delta==report['delta' if strong else 'confidence'],'intervals')
    plus=delta['delta']
    subset=[r for r in rows if r['part']=='balanced']
    gained=sum(decision(r,prior_name)!=r['truth']==decision(r,title) for r in subset)
    changes=sum(decision(r,prior_name)!=decision(r,title) for r in subset)
    check(dict(n=400,gained=gained,lost=gained-plus,net=plus,changed=changes)==
          report['changes' if strong else 'moves'],'same-item movements')
    bounded=True
    point=True
    for k,i,j in zip(KEYS,before,after,strict=True):
        x,y=len(j-i),len(i-j)
        hi=risk_limit(x,y)
        z=report['risks'][k]
        check((z['before'],z['after'],z['added'],z['removed'],z['n'])==
              (len(i),len(j),x,y,200),'risk counts')
        prior.cmp(z['limit'],hi,'one-sided bound')
        prior.cmp(z['change'],(x-y)/200,'risk change')
        check(z['not_higher']==(x<=y) and z['demonstrated']==(hi<=0),'risk flag')
        if k!='fp':
            bounded &= hi<=0
            point &= x<=y
    intervals=min(delta['pairs'][0],delta['stratified'][0])>0
    if strong:
        point &= plus>=1 and new['fp']<old['fp']
        check(report['passed_counts']==point and new==report['after'],'strong checks')
    else:
        point &= plus>=20 and new['fp']<=old['fp']
    check(report['passed']==(point and bounded and intervals),'relative check')
    return report['passed']


def gate(rows,arm,report):
    x=ledger(rows,arm)[0]
    check(x==report['metrics'] and arm==report['method'] and not report['deployment'],'denominator')
    absolute={k:x[k]<=n for k,n in zip(KEYS,prior.CAP,strict=True)}
    absolute['over80']=x['correct']>=321
    check(report['absolute']==absolute,'absolute gate')
    for k,v in report['bands'].items():
        n=400 if k=='correct' else 120 if k=='unknown_kept' else 200
        prior.cmp(1-prior.largest(n-x[k],n),v[0],'count lower band')
        prior.cmp(prior.largest(x[k],n),v[1],'count upper band')
    controls=[ledger(rows,d)[0] for d in BASE]
    target=max(321,max(t['correct'] for t in controls)+20)
    minimum={k:min(n,*(a[k] for a in controls)) for k,n in zip(KEYS,prior.CAP,strict=True)}
    check(report['limits']==minimum and report['required']==target and
          report['short']==max(0,target-x['correct']) and
          report['excess']=={k:max(0,x[k]-c) for k,c in minimum.items()},'required counts')
    tests=[compare(rows,d,arm,report['comparators'][d]) for d in BASE]
    check(report['numeric_pass']==(all(absolute.values()) and all(tests)),'gate')
    return report['numeric_pass']


def statistics(rows,rec):
    fields='id pair part truth year domain tags hits rank surface reuse flags availability qa read pred'
    check(all(set(r)==set(fields.split()) for r in rows),'unexpected fields')
    check([r['id'] for r in rows]==list(range(1,721)) and
          Counter((r['part'],r['truth']) for r in rows)=={
           ('balanced','S'):200,('balanced','R'):200,('risk','R'):200,('unknown','U'):120},'test mix')
    settings=set(rec['all'])
    for r in rows:
        check((r['part']=='balanced')==bool(r['pair']),'pair id')
        current={v+'.'+k for v,x in r['pred'].items() if v!='evidence' for k in x}
        check(current==settings,'prediction arms differ')
        check(('evidence' in r['pred'])==(r['read'] is not None),'review link')
        check(not r['flags']['known_page'],'known evidence page')
        a,c,j=[r['hits'][s] for s in 'ACJ']
        for v in r['hits'].values():
            check(v['document'] or not any(v[k] for k in ('thirty','majority','all')),'missing page')
            check(not v['all'] or v['majority'],'full citation')
        for k in j:
            check(j[k] or not (a[k] or c[k]),'joint retrieval')
        check(j['document']==(a['document'] or c['document']),'document union')
        q=r['qa']
        check(0<=q['critical']<=q['n'] and q['n']>0 and q['given']<=0 and q['empty']<=0 and
              abs(q['difference']-q['given']+q['empty'])<=1.51e-7,'token summary')
    for title in settings:
        check(ledger(rows,title)[0]==rec['all'][title],'incorrect matrix '+title)
    base=gate(rows,Y,rec['primary'])
    gate(rows,X,rec['reference'])
    strong=compare(rows,X,Y,rec['prior'],True)
    check(rec['numerical']==(strong and base) and not rec['independent_review'] and
          not rec['eligible'],'replacement check')
    check(rec['paired'].keys()==rec['movements'].keys() and
          {'joint.D joint.Y','joint.refit_A original.Y','original.Y joint.Y'}<=rec['paired'].keys(),
          'Missing controls')
    for title,u,v in zip(KEYS,ledger(rows,'joint.D')[1],ledger(rows,Y)[1],strict=True):
        r=rec['joint_control'][title]
        check([len(u),len(v),len(v-u),len(u-v)]==[r[k] for k in ('before','after','added','removed')],
              'same-union comparison')
        prior.cmp(risk_limit(len(v-u),len(u-v)),r['limit'],'same-union bound')
    for comparison,item in rec['paired'].items():
        a,b=comparison.split()
        check(item==prior.bootstrap(rows,a,b),'paired analysis '+comparison)
        for suffix,t in rec['movements'][comparison].items():
            part,tag=suffix.split('_')
            panel=[r for r in rows if (r['part'],r['truth'])==(part,tag)]
            expected=Counter(decision(r,a)+decision(r,b) for r in panel)
            check(expected==t['moves'] and sum(v for k,v in expected.items() if k[0]!=k[1])
                  ==t['changed'] and len(panel)==t['n'],'paired movements')
    groups={'all':rows,'balanced':[r for r in rows if r['part']=='balanced'],
            'true':[r for r in rows if r['truth']=='S'],
            'false':[r for r in rows if r['part']=='balanced' and r['truth']=='R'],
            'risk':[r for r in rows if r['part']=='risk'],'unknown':[r for r in rows if r['truth']=='U']}
    for name,items in groups.items():
        t=rec['retrieval'][name]
        check(t['n']==len(items),'retrieval size')
        for s,hits in t['hit'].items():
            for k,v in hits.items():
                check(sum(r['hits'][s][k] for r in items)==v,'citation count')
        for sides,record in t['change'].items():
            a,b=sides.split('_')
            for k in ('document','thirty','majority','all'):
                keep=record[k]
                gained=sum(r['hits'][b][k] and not r['hits'][a][k] for r in items)
                lost=sum(r['hits'][a][k] and not r['hits'][b][k] for r in items)
                check((keep['gained'],keep['lost'],keep['net'])==(gained,lost,gained-lost),
                      'citation movement')
        qa=rec['logprob'][dict(true='S',false='R',risk='extra',balanced='main').get(name,name)]
        total=sum(r['qa']['n'] for r in items)
        check(qa['items']==len(items) and qa['tokens']==total and
              qa['critical']==sum(r['qa']['critical'] for r in items),'token count')
        for k in ('empty','given','difference'):
            v=qa[k]
            check(abs(v['by_token']-sum(r['qa'][k]*r['qa']['n'] for r in items)/total)<5.1e-7 and
                  abs(v['by_statement']-sum(r['qa'][k] for r in items)/len(items))<5.1e-7,'log means')
    for cat,arms in rec['by'].items():
        group=None
        if cat.startswith('with_') or cat.startswith('no_') and cat[3:] in rows[0]['tags']:
            prefix,attr=cat.split('_',1)
            group=[r for r in rows if r['tags'][attr]==(prefix=='with')]
        elif cat.startswith('domain_'):
            group=[r for r in rows if r['domain']==cat[len('domain_'):]]
        elif cat in rows[0]['flags']:
            group=[r for r in rows if r['flags'][cat]]
        elif cat=='no_train_exposure':
            group=[r for r in rows if not (r['flags']['reference_reused'] or r['flags']['overlap']
              or any(r['reuse']['J'].values()))]
        elif cat=='new_reference':
            group=[r for r in rows if not r['hits']['A']['document'] and r['hits']['C']['document']]
        elif cat=='no_reference':
            group=[r for r in rows if not r['hits']['J']['document']]
        elif cat in ('no_copy','no_ruling'):
            key='copy' if cat=='no_copy' else 'hint'
            group=[r for r in rows if not r['surface']['J'][key]]
        check(group is not None and all(ledger(group,t)[0]==v for t,v in arms.items()),'slice '+cat)


def readings(rows,audit):
    data=[r for r in rows if r['read']]
    repeats=[r for r in data if 'repeat' in r['read']]
    check(len(data)==200 and len(repeats)==20,'review size')
    check(Counter(r['pair'] for r in data if r['pair']).most_common() and
          len({r['pair'] for r in data if r['pair']})==80,'review pairs')
    for k in ('Q','A','C','J','repeat'):
        recs=[r['read'][k] for r in data if k in r['read']]
        check(len(recs)==audit['samples'][k] and sum(z.get('anchors',z.get('quotes')) for z in recs)
              ==audit['references'][k],'citations')
        if k=='Q':
            continue
        for rec in recs:
            t=rec['tag']
            v=t if t in ('S','R') else 'U'
            check(len(t)==1 and t in 'SREANVPCTD' and v==rec['answer'] and
                  rec['assumed']=={'T':'S','D':'R'}.get(t,v) and
                  (rec['quotes']>0 or t not in 'SRTD'),'direction')
    for r in data:
        for k in 'ACJ':
            check(r['read'][k]['answer']==decision(r,'evidence.'+k),'audit join')
    for side in 'ACJ':
        check(ledger(data,'evidence.'+side)[0]==audit['main'][side]['readable'],'reading scores')
    def same(r):
        s=r['read']['repeat']
        return r['read'][s['side']]['answer']==s['answer']
    check(sum(map(same,repeats))==audit['repeat']['repeated_same'],'repeat answers')
    mapping=dict(true=('balanced','S',80),false=('balanced','R',80),
                 extra=('risk','R',20),unknown=('unknown','U',20))
    for name,(part,y,n) in mapping.items():
        subset=[r for r in data if (r['part'],r['truth'])==(part,y)]
        stats=audit['by'][name]
        check(n==len(subset)==stats['n'],'review sample')
        for k in 'ACJ':
            check(Counter(r['read'][k]['tag'] for r in subset)==stats['reading'][k],'categories')
        for k,v in stats['directions'].items():
            check(Counter(''.join(r['read'][s]['answer'] for s in k) for r in subset)==v,'evidence changes')
        for arm,info in stats['by_method'].items():
            prefix=arm.split('.')[0]
            side='A' if prefix in ('aligned','original') or arm=='joint.refit_A' else (
                 'C' if prefix in ('expanded','supplement') or arm=='joint.refit_C' else 'J')
            dist=Counter(r['read'][side]['answer']+decision(r,arm) for r in subset)
            check(dist==info['table'] and info['correct']==sum(v for k,v in dist.items() if k[-1]==y)
                  and dist['RR']==info['refuted_with_basis'] and dist['SS']==info['supports_with_basis']
                  and dist['U'+y]==info['without_evidence'] and
                  (dist[y+y] if y!='U' else 0)==info['with_evidence'],'basis of verdict')
        for label,s,t,left,right in [('X_to_Y','A','J',X,Y),('Y_plus_C','A','J','original.Y',Y),
               ('Y_plus_A','C','J','supplement.Y',Y),('switch_D','A','C','aligned.D','expanded.D'),
               ('switch_X','A','C',X,'expanded.X')]:
            tab=defaultdict(Counter)
            for r in subset:
                k,t2=(r['read'][z]['answer']==y!='U' for z in (s,t))
                kind=('none','gained','lost','kept')[2*int(k)+int(t2)]
                tab[kind][decision(r,left)+decision(r,right)]+=1
            for kind,diff in stats['changes'][label].items():
                m=tab[kind]
                check(diff['n']==sum(m.values()) and diff['movements']==m and
                      diff['fixed']==sum(v for pair,v in m.items() if pair[0]!=y==pair[1]) and
                      diff['broken']==sum(v for pair,v in m.items() if pair[0]==y!=pair[1]),'cue movement')
    return sum(r['read']['Q']['anchors'] for r in data)


def numeric():
    data=read('numbers')
    items=data['items']
    stats=data['table']
    check(stats['n']==len(items)==114 and [r['id'] for r in items]==list(range(1,115)),
          'numeric sample')
    per=defaultdict(set)
    for r in items:
        per[r['release']].add((r['period'],r['section']))
        c=r['cases']
        check(list(c)==KINDS and all(set(t['pred'])==set(stats['methods']) for t in c.values()),
              'numeric methods')
        check(''.join(c[t]['truth'] for t in KINDS[:4])=='SSRR' and
              ''.join(c[t]['truth'] for t in KINDS[7:])=='UUU' and
              all(c[t]['truth'] in 'SR' for t in KINDS[4:7]),'expected answers')
    check(len(per)==stats['releases']==19 and all(len(v)==6 for v in per.values()),'release units')
    check(sum(t['parsed'] for r in items for t in r['cases'].values())==stats['parsed'],'table parsing')
    for title,result in stats['methods'].items():
        good={}
        out={}
        for k,rec in result['conditions'].items():
            out[k]=[r['cases'][k]['pred'][title] for r in items]
            good[k]={j for j,r in enumerate(items) if r['cases'][k]['truth']==out[k][j]}
            pairs=Counter(r['cases'][k]['truth']+out[k][j] for j,r in enumerate(items))
            check(rec['correct']==len(good[k]) and rec['table']==pairs and rec['n']==114,
                  'numeric direction '+title)
            if k!='original':
                base='magnitude' if k=='delete_false' else 'original'
                check(rec['prerequisite']==base and rec['prior_correct']==len(good[base]) and
                      rec['both']==len(good[base]&good[k]) and
                      Counter(a+b for a,b in zip(out[base],out[k],strict=True))==rec['transition'],
                      'numeric contrast')
        for name,keys in [('stable',KINDS[:2]),('all',KINDS),('stops',KINDS[7:]),
                ('five_changes',KINDS[2:7]),('magnitude_and_pause',('original','magnitude','delete_false')),
                ('support_and_pause',('original','convert','delete_true','wrong_year'))]:
            check(len(set.intersection(*(good[k] for k in keys)))==result[name],'same-case '+name)
        for group,report in stats['groups'].items():
            if title in report:
                chosen={j for j,x in enumerate(items) if x['period']==group or x['release'].startswith(group+'-')}
                check(len(chosen)==report['n'] and
                      {k:len(chosen&idx) for k,idx in good.items()}==report[title],'numeric group')
    return items


def check_omissions(panels):
    records=read('omissions')
    sums=read('withdraw')
    seen=set()
    for r in records:
        k=(r['group'],r['id'])
        check(k not in seen,'duplicate intervention')
        seen.add(k)
        parent=panels[k[0]][k[1]-1]
        a,b=r['sizes']
        check(min(a,b)>=10 and max(a,b)<=2*min(a,b) and parent['id']==k[1] and
              r['judgment']==decision(parent,'evidence.J')!='U' and
              decision(parent,'evidence.A')=='U' and r['estimate']==decision(parent,Y),'intervention origin')
    def validate(rows,x):
        changed=[r for r in rows if r['keyed']['direction']=='U' and r['placebo']['direction']==r['judgment']]
        eligible=[r for r in changed if r['estimate']==r['judgment']]
        both=sum(r['keyed']['prediction']=='U' and r['placebo']['prediction']==r['estimate'] for r in eligible)
        check((x['n'],x['changed'],x['agreed'],x['both'])==
              (len(rows),len(changed),len(eligible),both),'omitted totals')
        for field in ('keyed','placebo'):
            dirs=Counter(r['judgment']+r[field]['direction'] for r in rows)
            pred=Counter(r['estimate']+r[field]['prediction'] for r in rows)
            counts=Counter(('pause' if r[field]['prediction']=='U' else 'same'
                           if r[field]['prediction']==r['estimate'] else 'opposite') for r in eligible)
            check(x[field]==dict(readings=dirs,predictions=pred,within=counts),'omission control')
    validate(records,sums['combined'])
    for name in GROUPS:
        for t,x in sums['groups'][name].items():
            validate([r for r in records if r['group']==name and t in ('all',r['judgment'])],x)
    return len(records)


def check_focus(panels,cases):
    from statistics import median
    data=read('focus')
    for n,rows in panels.items():
        subset={r['id']:r for r in rows if r['read']}
        records=data['news'][n]['items']
        check(len(records)==len(subset) and {r['id'] for r in records}==set(subset),'keypoint sample')
        for r in records:
            orig=subset[r['id']]
            t=r['coverage']
            check(t['anchors']==orig['read']['Q']['anchors'] and t['words']==orig['qa']['n']
                  and t['both']<=min(t['marked'],t['manual'])<=max(t['marked'],t['manual'])<=t['words']
                  and t['complete']+t['missed']<=t['anchors'],'key point coverage')
            seen=r['hits']
            check(max(seen['A'],seen['C'])<=seen['J']<=min(t['anchors'],seen['A']+seen['C']),
                  'phrase containment')
            a,b=r['scores']['focus'],r['scores']['other']
            for block in (a,b):
                check(len({(x['n'],x['empty']) for x in block.values()})==1 and
                      all(x['empty']<=0 and x['given']<=0 for x in block.values()),'context alignment')
            check(a['J']['n']==t['manual'] and b['J']['n']==t['words']-t['manual'],'marked denominator')
            for k in ('empty','given'):
                prior.cmp((a['J'][k]+b['J'][k])/t['words'],orig['qa'][k],'key point log probabilities')
        for group,report in data['news'][n]['summary'].items():
            def wanted(local):
                if group in ('all',local['part']):
                    return True
                if group.startswith('U_'):
                    x=local['pred']['evidence']
                    return x['A']=='U' and x['J']==group[-1]
                if group=='extra':
                    return local['part']=='risk'
                if group=='unknown':
                    return local['part']=='unknown'
                return local['part']=='balanced' and (group=='main' or
                   group==('positive' if local['truth']=='S' else 'negative'))
            selected=[r for r in records if wanted(subset[r['id']])]
            check(len(selected)==report['n'] and all(sum(r['coverage'][k] for r in selected)==v
                  for k,v in report['counts'].items()),'coverage summary')
            for side,h in report['found'].items():
                check(h['matched']==sum(r['hits'][side] for r in selected) and
                      sum(h['cases'].values())==len(selected),'exact anchors')
            for k,x in report['logprob'].items():
                entries=[r['scores'][k] for r in selected if r['scores'][k]['A']['n']]
                words=sum(v['A']['n'] for v in entries)
                check(x['words']==words and len(entries)==x['n'],'summary size')
                if not entries:
                    continue
                for key in ('A','C','J','empty','diff'):
                    values=[v[key]['given'] if key in 'ACJ' else v['A']['empty'] if key=='empty'
                        else v['J']['given']-v['A']['given'] for v in entries]
                    prior.cmp(sum(values)/words,x[key]['token'],'token mean')
                    prior.cmp(sum(z/v['A']['n'] for z,v in zip(values,entries))/len(entries),
                              x[key]['sentence'],'statement mean')
    test=data['numeric']
    axes=['original','magnitude','delete_true','delete_false']
    for m,x in test['verdicts'].items():
        patterns=Counter(''.join(z['cases'][k]['pred'][m] for k in axes) for z in cases)
        check(len(cases)==x['n'] and patterns==x['combinations'] and patterns['SRUU']==x['both']
              and sum(v for k,v in patterns.items() if k[:2]=='SR')==x['full']
              and sum(v for k,v in patterns.items() if k[2:]=='UU')==x['removed'],'four-cell test')
    for i,r in zip(cases,test['items'],strict=True):
        check((i['id'],i['release'])==(r['id'],r['release']),'log contrast index')
        for k in ('point','total'):
            prior.cmp(r['full'][k]-r['removed'][k],r['effect'][k],'withdrawal difference')
    for field,levels in test['summary']['logprob'].items():
        for var,results in levels.items():
            months=defaultdict(list)
            for t in test['items']:
                months[t['release']].append(t[field][var])
            for arm,res in results.items():
                v=([t[field][var] for t in test['items']] if arm=='clauses' else
                   [math.fsum(a)/6 for a in months.values()])
                check(len(v)==res['n'] and res['up']==sum(x>0 for x in v)
                      and res['zero']==v.count(0) and res['down']==sum(x<0 for x in v),'month signs')
                prior.cmp(median(v),res['median'],'contrast median')
                prior.cmp(math.fsum(v)/len(v),res['mean'],'contrast mean')


def check_swaps(cases,simulated):
    from statistics import median
    vals=simulated['items']
    check(len(vals)==len(cases)==114,'swap set')
    for r,c in zip(vals,cases,strict=True):
        check(all(r[k]==c[k] for k in ('id','release','section','period')),'matching periods')
        check(set(r['axes'])=={'year','period','entity'},'swapped fields')
    def signs(x,expected):
        check(expected['n']==len(x) and expected['up']==sum(v>0 for v in x)
          and expected['down']==sum(v<0 for v in x) and expected['zero']==x.count(0),'logprob signs')
        prior.cmp(median(x),expected['median'],'permutation median')
        prior.cmp(math.fsum(x)/len(x),expected['mean'],'permutation means')
    for axis in ('year','period','entity'):
        group=[r['axes'][axis] for r in vals]
        months=defaultdict(list)
        for entry,r in zip(vals,group,strict=True):
            months[entry['release']].append(r)
        ref=simulated['summary'][axis]
        methods=set(group[0]['pred'])
        check({'D','X','Y','table','four_direct','four_match'}<=methods and
              all(set(x['pred'])==methods and type(x['before']) is bool and len(x['log'])==2 and
              all(len(s)==4 and not set(s)-set('SRUI') for s in x['pred'].values())
              for x in group),'permutation layout')
        for part in ('full','before','after'):
            data=[v for v in group if part=='full' or (part=='before')==v['before']]
            item=ref[part]
            check(item['n']==len(data)>0 and set(item['methods'])==methods,'order subset')
            for k in methods:
                t=item['methods'][k]
                s=[v['pred'][k] for v in data]
                table=[Counter(p) for p in zip(*s)]
                check(len(s)==t['n'] and table==t['cells'] and Counter(s)==t['patterns'],'swap cases')
                confusion=Counter(x+y for grid in s for x,y in zip('SRRS',grid,strict=True))
                for label,keys in [('supported',['SS']),('refuted',['RR']),('fp',['SR']),
                    ('strict',['RS']),('missed',['RS','RU','RI']),('invalid',['RI','SI']),('paused',['SU','RU'])]:
                    check(t[label]==sum(confusion[u] for u in keys),'performance after exchange')
                check(t['first']==sum(p.startswith('SR') for p in s) and
                      t['second']==sum(p.endswith('RS') for p in s) and t['all']==s.count('SRRS'),'all four')
                for j,key in enumerate(('original','changed')):
                    pairs=[''.join(v[j::2]) for v in s]
                    code=('RS' if j else 'SR')
                    a,b=pairs.count(code),pairs.count(code[::-1])
                    c=sum(v[0]==v[1] for v in pairs)
                    check(t[key]==dict(right=a,wrong=b,same=c,other=len(s)-a-b-c),'both decisions')
            p=item['logprob']
            pairs=[r['log'] for r in data]
            for key,intake in [('first',lambda a,b:a),('second',lambda a,b:b),
                                ('difference',lambda a,b:round(a-b,9))]:
                signs([intake(a,b) for a,b in pairs],p[key])
            check(p['n']==len(data) and p['max_drift']==max(v['drift'] for v in data) and
                p['both']==sum(a>0>b for a,b in pairs),'both choices')
        deltas=[]
        check(len(months)==19 and set(months)==set(ref['months']),'all reports')
        for release,part in months.items():
            row=ref['months'][release]
            check(len(part)==6 and row['all']=={k:sum(x['pred'][k]=='SRRS' for x in part) for k in methods}
                  and row['both']==sum(x['log'][0]>0>x['log'][1] for x in part),'monthly patterns')
            diff=round(math.fsum(x['log'][0]-x['log'][1] for x in part)/6,8)
            check(row['delta']==diff,'by-month preference')
            deltas.append(diff)
        signs(deltas,ref['by_month'])


def min_risk(a,b):
    # Independent enumeration by the number of new and shared errors retained.
    best=None
    for i in range(len(a-b)+1):
        for j in range(len(a&b)+1):
            if risk_limit(i,len(b)-j)<=0:
                n=len(a)-i-j
                best=n if best is None else min(n,best)
    return best


def verify_gaps(rows,main,other,estimates):
    extra={r['id']:r['read'] for r in main['additional']+other['additional']}
    baseline={k:ledger(rows,k) for k in (*BASE,X)}
    check(set(estimates)==set('unrestricted gained readable relaxed evidence_A evidence_J assume_J'.split()),
          'oracle scope')
    for case,report in estimates.items():
        test=[]
        for q in rows:
            label=q['truth']
            reading=q['read'] or extra[q['id']]
            a=reading['A']['answer']==label
            j=reading['J']['answer']==label
            h=reading['J']['assumed']==label
            start=end=decision(q,Y)
            if label!='U':
                can={'unrestricted':True,'gained':j and not a,'readable':j,'relaxed':h}
                if case in can:
                    if can[case]:
                        end=label
                else:
                    end=label
                    start=label if {'evidence_A':a,'evidence_J':j,'assume_J':h}[case] else 'U'
            test.append(dict(q,pred=dict(q['pred'],ideal=dict(start=start,end=end))))
        here,there=[ledger(test,k) for k in ('ideal.start','ideal.end')]
        for key,stat in [('current',here[0]),('best',there[0])]:
            check(report[key]=={k:stat[k] for k in (*KEYS,'correct')},'oracle score')
        for who,table in report['tests'].items():
            check(prior.bootstrap(test,who,'ideal.end')==table['gain'],'extreme gain')
            for num,title in enumerate(KEYS):
                if title=='fp':
                    continue
                b=baseline[who][1][num]
                for t,c in [('original',here),('end',there)]:
                    a=c[1][num]
                    d=table[t][title]
                    u=risk_limit(len(a-b),len(b-a))
                    prior.cmp(u,d['limit'],'extreme bound')
                    check(d['minimum']==min_risk(a,b) and d['demonstrated']==(u<=0) and
                          d['added']==len(a-b) and d['removed']==len(b-a),'oracle risk')
        for level,controls in [('base',BASE),('both',(*BASE,X))]:
            tab=report[level]
            target=dict(zip(KEYS,prior.CAP,strict=True),correct=321)
            problems=set()
            for control in controls:
                res=baseline[control][0]
                test_bounds=report['tests'][control]
                gain=test_bounds['gain']
                if min(gain['stratified'][0],gain['pairs'][0])<=0:
                    problems.add((control,'accuracy'))
                for k in KEYS:
                    target[k]=min(target[k],res[k]-int(control==X and k=='fp'))
                    if k!='fp' and test_bounds['end'][k]['limit']>0:
                        problems.add((control,k))
                target['correct']=max(target['correct'],res['correct']+(1 if control==X else 20))
            check(target==tab['required'],'combined goal')
            def excess(stats):
                return {k:max(0,(stats[k]-v)*(-1 if k=='correct' else 1)) for k,v in target.items()}
            a=excess(here[0])
            b=excess(there[0])
            ok=not any(b.values())
            check(tab['short']==a and tab['remaining']==b and tab['counts_possible']==ok,'oracle shortfall')
            check(set(map(tuple,tab['interval_failures']))==problems and
                  tab['numeric_possible']==(ok and not problems),'upper endpoint')
            def minimum(x):
                if any(v is None for v in x.values()):
                    return None
                # Total corrections must cover all distinct true and false mistakes.
                f=next(q for q in range(201) if q>=x['strict'] and q>=x['missed'])
                e=next(q for q in range(201) if q>=x['extra_strict'] and q>=x['extra_missed'])
                n=next(q for q in range(402) if q>=x['correct'] and q-f>=x['fp'])
                return dict(main=n,main_false=f,extra_false=e)
            check(tab['minimum_counts']==(minimum(a) if ok else None),'oracle cost')
            for metric in THREATS:
                costs=[report['tests'][k]['original'][metric]['minimum'] for k in controls]
                a[metric]=None if None in costs else max(a[metric],*costs)
            check(tab['lower_by_risk']==a and tab['lower_with_risk']==minimum(a),'risk lower bound')


def main():
    spec1=spec_from_file_location('additional_checks',ROOT/'repair_study/census_check.py')
    census=module_from_spec(spec1)
    spec1.loader.exec_module(census)
    more=read('census')
    reserve=read('reserve')
    gaps=read('gaps')
    designated=read('reference')
    rule=development()
    print('Development winner',rule)
    news,audit,values=map(read,['news','readings','values'])
    anchors=0
    panels={}
    for name in GROUPS:
        rows=panels[name]=read(name)
        frozen(rows,values[name],rule)
        statistics(rows,news[name])
        anchors+=readings(rows,audit[name])
        check(census.verify(rows,more[name])==400,'main evidence census')
        check(census.verify_reserve(rows,more[name],reserve[name])==320,'reserve evidence census')
        verify_gaps(rows,more[name],reserve[name],gaps[name])
        check(census.verify_specified(rows,more[name],reserve[name],designated[name])==720,'excerpts')
        print(name,len(rows),'anonymous decisions,',len(news[name]['all']),'arms')
    verifier=spec_from_file_location('boundary_check',ROOT/'repair_study/boundary_check.py')
    boundary=module_from_spec(verifier)
    verifier.loader.exec_module(boundary)
    check(boundary.verify(prior,panels,values,rule,read('boundary'))==24,'calibration cases')
    check(anchors==1372,'focus count')
    cases=numeric()
    check_focus(panels,cases)
    check_swaps(cases,read('swap'))
    print(anchors,'anchors,',check_omissions(panels),'omission pairs,',len(cases),'controlled statements')
    print('Independent public recalculation OK')


if __name__=='__main__':
    main()
