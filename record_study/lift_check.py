"""Independently join anonymous claims, matched text readings and fixed decisions using ID sets."""
from collections import Counter
from .crosscheck import check, read
from .scope_check import relation


def inspect(note):
    label=note['category']
    check(label in set('SREATDNVPC'),'supplement reason')
    strict=label if label in ('S','R') else 'U'
    relaxed={'T':'S','D':'R'}.get(label,strict)
    check(note['verdict']==strict and note['assume']==relaxed,'supplement direction')
    check(type(note['masked']) is bool and type(note['same']) is bool and
          type(note['quotes']) is int and note['quotes']>=int(relaxed!='U'),'supplement anchor')


def index(rows):
    z={r['id']:r for r in rows}
    check(len(rows)==720 and set(z)==set(range(1,721)),'extra rows')
    return z


def count_paths(ids,a,b,x,y,trigger,flips,rejected,now):
    result={}
    for first,before in [('0',ids-a),('1',ids&a)]:
        for last,after in [('0',ids-b),('1',ids&b)]:
            group=before&after
            gains={'00':group-x-y,'01':(group-x)&y,'10':(group-y)&x,'11':group&x&y}
            gains.update(n=group,trigger=group&trigger,changed=group&flips,
                         was_reject=group&rejected,now_reject=group&now)
            result[first+last]={k:len(z) for k,z in gains.items()}
    return result


def best(ids,views,aligned,opposite,correct):
    pos=set().union(*(aligned[v]&ids for v in views))
    neg=set().union(*(opposite[v]&ids for v in views))
    hits=set().union(*(aligned[v]&correct[v]&ids for v in views))
    return dict(n=len(ids),same=len(pos),opposite=len(neg),both=len(pos&neg),matched=len(hits),
                uncontested=len(hits-neg),none=len(ids-pos-neg))


def verify(source,base,supplement,statistics):
    data=index(source)
    a=index(base)
    more=index(supplement)
    all_ids=set(data)
    def where(condition):
        return {i for i in all_ids if condition(i)}
    def labels(value):
        return {c:where(lambda i:value(i)==c) for c in 'SRU'}
    target=labels(lambda i:data[i]['truth'])
    def matches(sets):
        return (sets['R']&target['R'])|(sets['S']&target['S'])
    main=where(lambda i:data[i]['part']=='balanced')
    strata=dict(all=all_ids,main=main,S=main&target['S'],R=main&target['R'],
                risk=target['R']-main,unknown=target['U'])
    fresh=where(lambda i:a[i]['first'] is None)
    controls=where(lambda i:'repeat' in more[i])
    paired=Counter(data[i]['pair'] for i in controls&main)
    check(controls<=fresh and [len(strata[k]&controls) for k in ('S','R','risk','unknown')]==[24,24,12,12]
          and len(paired)==24 and set(paired.values())=={2},'paired retest')
    for key in ('verdict','assume','category'):
        counts=Counter(a[i][key]+more[i]['repeat'][key] for i in controls)
        check(dict(counts)==statistics['repeat'][key],'control drift')
    triggered=where(lambda i:not data[i]['coverage']['aligned']['enough'])
    check(triggered==where(lambda i:data[i]['flags']['screened']),'policy trigger')
    expanded=where(lambda i:'expanded' in more[i])
    given=where(lambda i:'given' in more[i])
    check(expanded==main|triggered and given==main,'supplement population')
    changed=where(lambda i:data[i]['flags']['new_material'])
    check(changed&triggered==where(lambda i:data[i]['flags']['altered']),'policy swaps')
    total=Counter()
    for i,z in more.items():
        check(set(z)<={'id','given','expanded','repeat'},'unknown material')
        for v,t in z.items():
            if v=='id':
                continue
            inspect(t)
            if v=='repeat':
                check(t['same'] and t['masked']==a[i]['masked'],'retest materials')
            else:
                if v=='expanded':
                    check(t['same']==(i not in changed),'expansion change')
                if t['same']:
                    check(all(t[k]==a[i][k] for k in ('verdict','assume','category','masked','quotes')),
                          'failed to reuse')
                    continue
            total['questions']+=1
            total['citations']+=t['quotes']
    check(set(strata)==set(statistics['groups']),'supplement levels')
    x={}
    hits={}
    moves={}
    swaps={}
    same={k:{} for k in ('strict','time')}
    opposite={k:{} for k in same}
    views=('aligned','add','expanded','given')
    for v in views:
        def at(i):
            k=('expanded' if i in triggered else 'aligned') if v=='add' else v
            return a[i] if k=='aligned' else more[i].get(k,a[i])
        masked=where(lambda i:at(i)['masked'])
        swaps[v]=where(lambda i:not at(i).get('same',True))
        x[v]=labels(lambda i:data[i]['pred'][v]['X'])
        d=labels(lambda i:data[i]['pred'][v]['D'])
        hits[v]=matches(x[v])
        moves[v]=all_ids-set().union(*(x[v][c]&x['aligned'][c] for c in 'SRU'))
        ids=all_ids if v in ('aligned','add') else main
        check((moves[v]&ids)<=swaps[v],'X changed on identical material')
        for k,field in [('strict','verdict'),('time','assume')]:
            evidence=labels(lambda i:at(i)[field])
            same[k][v]=matches(evidence)
            opposite[k][v]=(target['S']&evidence['R'])|(target['R']&evidence['S'])
            for name,subset in strata.items():
                if not subset<=ids:
                    continue
                box=statistics['groups'][name][v]
                if k=='strict':
                    check([len(subset&z) for z in (swaps[v],triggered,moves[v])]==
                          [box['swaps'],box['trigger'],box['changed']],'cost')
                    relation(subset,target,evidence,d,box['D'])
                    relation(subset,target,evidence,x[v],box['X'])
                    relation(subset-masked,target,evidence,x[v],box['unmasked'])
                    relation(subset&fresh,target,evidence,x[v],box['fresh'])
                else:
                    relation(subset,target,evidence,x[v],box['time'])
                if v=='aligned' or name in ('all','unknown'):
                    continue
                cells=count_paths(subset,same[k]['aligned'],same[k][v],hits['aligned'],hits[v],
                                  triggered,moves[v],x['aligned']['R'],x[v]['R'])
                check(cells==statistics['groups'][name][k][v],'paired evidence and predictions')
    for m,ids in strata.items():
        if not ids<=main:
            continue
        for k in same:
            for t,choices in [('auto',['aligned','expanded']),('three',['aligned','expanded','given'])]:
                check(best(ids,choices,same[k],opposite[k],hits)==statistics['groups'][m][k][t],
                      'upper bounds')
    return total


def main():
    base=read('grounds')
    extra=read('lift')
    results=read('lift_stats')
    check(set(base)==set(extra)==set(results)=={'recent','earlier'},'supplement cohorts')
    total=Counter()
    for k in base:
        z=verify(read(k),base[k],extra[k],results[k])
        total.update(z)
        print(k,'supplement tables and controls OK',dict(z))
    receipt=read('receipts')['supplement']
    check(all(v==receipt[k] for k,v in total.items()),'supplement receipt')
    print('Two-group totals checked',dict(total))


if __name__=='__main__':
    main()
