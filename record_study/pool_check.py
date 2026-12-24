"""Independently reconstruct the pooled diagnosis from public rows and sets."""
from collections import Counter
from datetime import datetime
from .crosscheck import check, read
from .lift_check import index


def check_card(card,expanded):
    tag=card['category']
    check(tag in set('SREATDNVPC'),'invalid pooled category')
    strict=tag if tag in ('S','R') else 'U'
    relaxed={'D':'R','T':'S'}.get(tag,strict)
    check(card['verdict']==strict and card['assume']==relaxed,'pooled direction')
    q=card['quotes']
    m=card['common']
    check(type(q) is int and type(card['novel']) is int and 0<=card['novel']<=q
          and q>=int(relaxed!='U') and type(card['masked']) is bool,'pooled quotes')
    check((type(m) is int and 0<=m<=7) if q else m is None,'source membership')
    check(not card['novel'] or (expanded and m==0),'impossible quote')
    check(1<=card['pages']<=card['sections']<=6 and card['chars']>=card['sections']
          and (expanded or card['chars']<=1800),'pooled lengths')


def verify(first,additional,news,panel,stats):
    old=index(first)
    later=index(additional)
    features=index(news)
    main={i for i,t in old.items() if t['part']=='balanced'}
    checks={r['id']:r for r in panel}
    check(sorted(checks)==[r['id'] for r in panel] and set(checks)<=main,'case ids')
    controls={r['id'] for r in panel if r['missing'] is False}
    missing={r['id'] for r in panel if r['missing'] is True}
    expanded={r['id'] for r in panel if r['added']>0}
    check(controls|missing==checks.keys(),'pooled roles')
    counted=Counter(cases=len(checks),versions=len(checks)+len(expanded))
    for i,r in checks.items():
        check(type(r['added']) is int and r['added']>=0,'new character count')
        a,b=r['pieces'],r['context']
        check_card(a,False)
        check_card(b,i in expanded)
        counted['checked']+=a['quotes']
        if i not in expanded:
            check(a==b,'reuse pooled reading')
        else:
            check(b['chars']>=a['chars']+r['added'] and a['pages']==b['pages']
                  and b['sections']<=a['sections'],'full text extension')
            counted['checked']+=b['quotes']
    targets={y:{i for i in main if old[i]['truth']==y} for y in 'SR'}
    check(set(stats)=={'strict','time','gap','control'},'summary sections')
    for y,ids in targets.items():
        check(len(ids)==200 and len(ids&controls)==15,'panel strata')
    check(all((old[i]['truth'],old[i]['X'])==(features[i]['truth'],features[i]['pred']['aligned']['X'])
              and features[i]['part']=='balanced' for i in main),'prior directions')
    previous=None
    for name,field in [('strict','verdict'),('time','assume')]:
        origins={v:{i for i in main if v in [old[i][field],later[i]['expanded'][field],
                         later[i]['given'][field]]} for v in 'SR'}
        def correct(obs):
            return (obs['S']&targets['S'])|(obs['R']&targets['R'])
        initial=correct(origins)
        if name=='strict':
            check(main-initial==missing and controls<=initial,'missing subjects')
        else:
            check(previous<=initial,'lost actual anchor')
        previous=initial
        union={}
        for subset in ('three','pieces','context','either'):
            methods={'three':[],'either':['pieces','context']}.get(subset,[subset])
            directions={v:origins[v]|{i for i,r in checks.items()
                                      if any(r[k][field]==v for k in methods)} for v in 'SR'}
            hit=correct(directions)
            S=len(hit&targets['S'])
            R=len(hit&targets['R'])
            union[subset]=dict(S=S,R=R,available=len(hit),both=len(directions['S']&directions['R']),
                opposite=sum(len(directions[v]-targets[v]) for v in 'SR'),
                short_main=max(321-len(hit),0),short_R=max(170-R,0))
        check(union==stats[name],'pooled bounds')
    for key,which in [('gap',missing),('control',controls)]:
        for y,ids in targets.items():
            group=ids&which
            numbers={i for i in group if features[i]['tags']['number']}
            tagged={k:{t:{i for i in group if checks[i][k]['category']==t} for t in 'SREATDNVPC'}
                    for k in ('pieces','context')}
            a,b=tagged['pieces'][y],tagged['context'][y]
            matches=a|b
            reconstructed=dict(n=len(group),longer=len(expanded&group),pieces=len(a),
                retained=len(a&b),lost=len(a-b),added=len(b-a),either=len(matches),
                remaining=len(group-matches),first_multi=len({i for i in a if not checks[i]['pieces']['common']}),
                added_touched=len({i for i in b-a if checks[i]['context']['novel']}),
                before_X=dict(Counter(features[i]['pred']['aligned']['X'] for i in matches)),
                numeric=dict(n=len(numbers),N=len(numbers&tagged['context']['N']),
                             R=len(numbers&tagged['context']['R'])),
                categories={k:{v:len(s) for v,s in t.items() if s} for k,t in tagged.items()})
            check(reconstructed==stats[key][y],'change, citations and controls')
            if key=='gap':
                check(stats['strict']['three'][y]+len(matches)==stats['strict']['either'][y],
                      'double counted gain')
    return counted


def main():
    a,b,c,d=map(read,('grounds','lift','pool','pool_stats'))
    check(set(a)==set(b)==set(c)==set(d['groups'])=={'recent','earlier'},'group names')
    counts=Counter()
    for name in d['groups']:
        z=verify(a[name],b[name],read(name),c[name],d['groups'][name])
        print(name,'pooled readings checked',dict(z))
        counts.update(z)
    header=d['readings']
    dates=[datetime.fromisoformat(t) for t in header['utc']]
    check(len(dates)==3 and dates[0]<dates[1]<dates[2],'lock sequence')
    check(all(header[k]==counts[k] for k in ('versions','cases','checked')) and counts['cases']==278,
          'pooled total')
    print('Pooled totals checked',dict(counts))


if __name__=='__main__':
    main()
