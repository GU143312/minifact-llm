"""Reconstruct every cell of the second reading from anonymous set membership."""
from collections import Counter
from .crosscheck import check,read


def relation(ids,ref,obs,out,record):
    same=(ref['S']&obs['S']) | (ref['R']&obs['R'])
    matched=(out['S']&ref['S']) | (out['R']&ref['R'])
    agrees=set().union(*(out[k]&obs[k] for k in 'SRU'))
    conflict=(out['R']&obs['S']) | (out['S']&obs['R'])
    stat=dict(n=ids,answer=matched|(ref['U']&out['U']),aligned=agrees,same=same,
              backed=matched&same,without=matched&obs['U'],conflict=matched&conflict,
              missing=obs['U'],stop=obs['U']&out['U'],FP=ref['S']&out['R'],FN=ref['R']-out['R'],
              FA=ref['R']&out['S'],false_without=ref['R']-obs['R'],
              false_found_without=(ref['R']-obs['R'])&out['R'],
              false_missed_despite=(ref['R']&obs['R'])-out['R'])
    matrix={v:[len(ids&obs[v]&out[c]) for c in 'SRU'] for v in 'SRU'}
    total={k:len(t&ids) for k,t in stat.items()}
    check(dict(**total,matrix=matrix)==record,'material and source ledger')


def validate(rows,z,source,original):
    def where(f):
        return {r['id'] for r in rows if f(r)}
    all_ids=where(lambda r:True)
    check(len(rows)==720 and all_ids==set(range(1,721))==set(source),'scope ids')
    check(len(original)==72,'first reading ids')
    cat=Counter(r['category'] for r in rows)
    check(set(z['categories'])==set('SRTEANVPCD') and cat==Counter(z['categories']),'category counts')
    check(sum(r['quotes'] for r in rows)==z['quotes'] and
          sum(r['masked'] for r in rows)==z['masked'],'citation and mask counts')
    for r in rows:
        i=r['id']
        s=source[i]
        check(all(r[k]==s[k] for k in ('part','truth','pair')),'scope strata')
        check(all(r[m]==s['pred']['aligned'][m] and r[m] in ('S','R','U') for m in 'XD'),'scope model')
        check(r['first']==original.get(i),'prior direction')
        c=r['category']
        check(r['verdict']==(c if c in ('S','R') else 'U') and
              r['assume']==('S' if c in 'ST' else 'R' if c in 'RD' else 'U'),'time assumption')
        check(type(r['masked']) is bool and type(r['quotes']) is int and
              r['quotes']>=int(c in 'SRTD'),'anchor count')
        check(r['calendar'] in ('absent','multiple','same','different'),'date category')
    def sets(column):
        return {c:where(lambda r:r[column]==c) for c in 'SRU'}
    truth=sets('truth')
    material=sets('verdict')
    x=sets('X')
    d=sets('D')
    time=sets('assume')
    fresh=all_ids-set(original)
    check(z['repeat']==dict(Counter(r['first']+r['verdict'] for r in rows if r['id'] not in fresh)),
          'repeat agreement')
    main=where(lambda r:r['pair']>0)
    strata=dict(all=all_ids,main=main,S=truth['S'],R=main&truth['R'],
                risk=truth['R']-main,unknown=truth['U'])
    strata.update({k+'_new':v&fresh for k,v in list(strata.items())})
    strata['unmasked']=main-where(lambda r:r['masked'])
    for k in ('absent','multiple','same','different'):
        strata[k]=where(lambda r:r['calendar']==k)
    good=Counter(r['pair'] for r in rows if r['id'] in main&strata['same'])
    strata['same_pairs']=where(lambda r:good[r['pair']]==2)
    for k in 'EAVNPCTD':
        ids=where(lambda r:r['category']==k)
        strata[k]=ids
        check(z['gaps'][k]==[len(v&ids) for v in (all_ids,x['U'],d['U'],truth['S']&x['R'],
                                                  strata['R']&x['R'])],'stopping by gap')
    for k in ('S','R','risk','unknown'):
        for c in 'SRU':
            ids=strata[k]&material[c]
            new=x['R']&ids
            old=d['R']&ids
            check(z['changes'][k][c]==[len(new-old),len(old-new)],'paired reversals')
    check(set(strata)==set(z['groups']),'report strata')
    for k,ids in strata.items():
        for label,obs,out in [('D',material,d),('X',material,x),('time',time,x)]:
            relation(ids,truth,obs,out,z['groups'][k][label])
    return len(strata)*3


def main():
    ledger=read('grounds')
    report=read('scope')
    reviews=read('evidence')
    check(ledger.keys()==report.keys()==reviews.keys()=={'recent','earlier'},'scope cohorts')
    for k,rows in ledger.items():
        data={r['id']:r for r in read(k)}
        early={r['id']:r['views']['aligned']['evidence'] for r in reviews[k]['rows']}
        n=validate(rows,report[k],data,early)
        print(k,len(data),'rows',n,'whole-claim tables OK')


if __name__=='__main__':
    main()
