"""Independent accounting from public rows for the two A/J review designs."""
from collections import Counter,defaultdict


def check(ok,why):
    if not ok:
        raise ValueError('Evidence recount failed: '+why)


def side(row,s,key='answer'):
    return row['read'][s][key]


def answer(row,title):
    prefix,col=title.split('.')
    return row['pred'][prefix][col]


def result(rows,outputs):
    v=list(outputs)
    s,r=([p for x,p in zip(rows,v,strict=True) if x['truth']==k] for k in 'SR')
    check(len(v)==len(s)+len(r),'truth')
    return dict(n=len(v),s=len(s),r=len(r),correct=s.count('S')+r.count('R'),
        true_correct=s.count('S'),false_correct=r.count('R'),strict=r.count('S'),
        missed=len(r)-r.count('R'),fp=s.count('R'),true_u=s.count('I')+s.count('U'),
        false_u=r.count('I')+r.count('U'))


def verify_evidence(rows,records):
    for s in 'AJ':
        for col in ('answer','assumed'):
            expected=result(rows,[side(r,s,col) for r in rows])
            required=(expected['r']*85+99)//100
            free=expected['false_correct']-required
            check(dict(**expected,required=required,margin=free,remaining_allowance=max(free,0),
                      unsupported_to_recover=max(-free,0))==records[s][col],'available evidence')


def verify_panel(rows,data):
    pairs=defaultdict(list)
    for x in rows:
        pairs[x['pair']].append(x['truth'])
    check(data['pairs']==len(pairs) and all(sorted(v)==['R','S'] for v in pairs.values()),'main pairs')
    verify_evidence(rows,data['evidence'])
    for k,s in [('aligned.X','A'),('original.Y','A'),('joint.Y','J')]:
        chart=data['models'][k]
        groups=defaultdict(list)
        why=defaultdict(Counter)
        for r in rows:
            v=side(r,s)
            y=r['truth']
            p=answer(r,k)
            tag=side(r,s,'tag')
            groups['grounded' if y==v else 'unclear' if v=='U' else 'opposite'].append(r)
            groups['clear' if v!='U' else 'time' if tag in ('T','D') else 'other'].append(r)
            if y=='S' and p=='R':
                why['fp'][tag]+=1
            if y=='R' and p!='R':
                why['missed'][tag]+=1
                if p=='S':
                    why['strict'][tag]+=1
        check(chart['total']==result(rows,[answer(r,k) for r in rows]),'census score')
        for kind in ['fp','strict','missed']:
            check(chart['mistakes'][kind]==why[kind],'risk by reading')
        for level in ['basis','gaps']:
            for tag,rec in chart[level].items():
                part=groups[tag]
                check(result(part,[answer(r,k) for r in part])==rec,'evidence groups')
        for kinds in ('S','R','SR'):
            res=chart['pauses'][kinds]
            keep=[v if v==side(r,s) or v not in kinds else 'U' for r in rows for v in [answer(r,k)]]
            check(dict(stopped=sum(y!=answer(r,k) for y,r in zip(keep,rows,strict=True)),
                       **result(rows,keep))==res,'hypothetical pauses')
    for old in ('original.Y','aligned.X'):
        d=data['effects'][old]
        before,after=data['models'][old],data['models']['joint.Y']
        for tag,entry in d['changes'].items():
            for count,v in entry.items():
                check(v==after['basis'][tag][count]-before['basis'][tag][count],'decomposition')
        for y in 'SR':
            panel=[r for r in rows if r['truth']==y]
            tab=d['against'][y]
            codes=Counter(side(r,'A')+side(r,'J') for r in panel)
            check(tab['reading']=={a+b:codes[a+b] for a in 'SRU' for b in 'SRU'}
                  and tab['n']==len(panel),'reading changes')
            for h,g,title in [(1,1,'kept'),(1,0,'lost'),(0,1,'gained'),(0,0,'none')]:
                val=tab['cells'][title]
                block=[r for r in panel if (side(r,'A')==y)==h and (side(r,'J')==y)==g]
                moves=Counter(answer(r,old)+answer(r,'joint.Y') for r in block)
                check(moves==val['movements'] and val['n']==len(block),'decision moves')
                oldn=sum(moves[y+b] for b in 'SRUI')
                newn=sum(moves[b+y] for b in 'SRUI')
                kept=moves[y+y]
                check([oldn,newn,kept,oldn-kept,newn-kept,len(block)-oldn-newn+kept]==
                      [val[x] for x in ('before','after','already_correct','broken','fixed','still_wrong')],
                      'corrections')
                for name,s in [('prior','A'),('current','J')]:
                    check(Counter(side(r,s,'tag') for r in block)==val[name],'reason changes')

def recover(rows,report):
    old=[r for r in rows if r['part']=='balanced' and r['read'] is not None]
    indices={r['id']:r for r in rows if r['part']=='balanced' and r['read'] is None}
    extras={r['id']:r['read'] for r in report['additional']}
    check(len(old)==160 and len(report['additional'])==len(extras)==240 and
          indices.keys()==extras.keys(),'unseen identifiers')
    appended=[dict(indices[i],read=m) for i,m in extras.items()]
    notes=[]
    for r in appended:
        rec=r['read']
        check(set(rec) in ({'A','J','repeat'},{'A','J'}) and
             {rec['A']['round'],rec['J']['round']}=={'first','second'},'read sequence')
        for k,v in rec.items():
            notes.append(v)
            tag=v['tag']
            check(set(v)==set('side round answer assumed tag quotes masked'.split()) and
                  len(tag)==1 and tag in 'SRAENTDVPC' and v['answer']==(tag if tag in 'SR' else 'U')
                  and v['assumed']=={'T':'S','D':'R'}.get(tag,v['answer'])
                  and type(v['quotes']) is int and v['quotes']>=int(tag in 'SRTD')
                  and type(v['masked']) is bool,'reading fields')
            if k!='repeat':
                check(v['side']==k,'panel')
            else:
                check(v['side'] in ('A','J') and v['round']=='second' and rec[v['side']]['round']=='first',
                      'repeat of first')
    check(report['observations']==dict(n=len(notes),citations=sum(v['quotes'] for v in notes),
          masked=sum(v['masked'] for v in notes)) and len(notes)==504,'supplemental count')
    return old,appended


def verify(rows,report):
    first,second=recover(rows,report)
    for name,part in [('original',first),('supplement',second),('full',first+second)]:
        verify_panel(part,report[name])
    for s in 'AJ':
        group=[r for r in second if side(r,s,'round')=='first']
        table=report['order']['first'][s]
        p=defaultdict(dict)
        for r in group:
            y=r['truth']
            p[r['pair']][y]=int(side(r,'J')==y)-int(side(r,'A')==y)
        check(len(group)==120 and len(p)==table['pairs']==60 and
              all(set(x)==set('SR') for x in p.values()),'order split')
        verify_evidence(group,table['evidence'])
        for label,cols in [('true','S'),('false','R'),('both','SR')]:
            values=[sum(slot[k] for k in cols) for slot in p.values()]
            check(table['match_change'][label]=={str(k):values.count(k) for k in range(-2,3)},'unit is pair')
        repeats=[r for r in group if 'repeat' in r['read']]
        stability=report['order']['repeat'][s]
        check(stability['n']==len(repeats)==12 and
              stability['same']==sum(side(r,s)==side(r,'repeat') for r in repeats),'repeat count')
        for tag in ['answer','tag']:
            check(Counter(side(r,s,tag)+side(r,'repeat',tag) for r in repeats)==stability[tag],'retest')
    return len(first)+len(second)


def check_readings(rows,data):
    a=Counter(side(r,'A')+side(r,'J') for r in rows)
    check(data['n']==len(rows) and a==data['movement'],'reserve inputs')
    for s in 'AJ':
        check(Counter(side(r,s,'tag') for r in rows)==data['tags'][s],'reserve gaps')
    bins=Counter((side(r,'A')!='U',side(r,'J')!='U') for r in rows)
    for k,q in zip(('kept','gained','lost','unclear'),[(1,1),(0,1),(1,0),(0,0)],strict=True):
        check(data[k]==bins[q],k)


def check_risk(rows,data):
    check_readings(rows,data)
    verify_evidence(rows,data['scenarios'])
    for name in ['aligned.X','original.Y']:
        d=data['changes'][name]
        def moves(part):
            return Counter(answer(r,name)+answer(r,'joint.Y') for r in part)
        def validate(part,rec):
            check(len(part)==rec['n'] and moves(part)==rec['moves'],'reserve transitions')
            for field,losses in [('missed','SUI'),('strict','S')]:
                a={r['id'] for r in part if answer(r,name) in losses}
                b={r['id'] for r in part if answer(r,'joint.Y') in losses}
                check(rec[field]==dict(added=len(b-a),removed=len(a-b),retained=len(a&b),
                                       neither=len(part)-len(a|b)),'reserve paired '+field)
        validate(rows,d['total'])
        for x in 'RSU':
            for y in 'RSU':
                validate([r for r in rows if side(r,'A')==x and side(r,'J')==y],d['by_read'][x+y])
        for k,x,y in [('kept',1,1),('lost',1,0),('gained',0,1),('none',0,0)]:
            part=[r for r in rows if (side(r,'A')=='R')==x and (side(r,'J')=='R')==y]
            a={r['id'] for r in part if answer(r,name)=='R'}
            b={r['id'] for r in part if answer(r,'joint.Y')=='R'}
            check(d['against'][k]==dict(n=len(part),before=len(a),after=len(b),
                 fixed=len(b-a),broken=len(a-b),already_correct=len(a&b),still_wrong=len(part)-len(a|b),
                 movements=moves(part),prior=Counter(side(r,'A','tag') for r in part),
                 current=Counter(side(r,'J','tag') for r in part)),'reserve repairs')


def check_unknown(rows,data):
    check_readings(rows,data)
    for k,s in [('aligned.X','A'),('original.Y','A'),('joint.Y','J'),('aligned.D','A'),('joint.D','J')]:
        given=[side(r,s) for r in rows]
        model=[answer(r,k) for r in rows]
        counts=Counter(a+b for a,b in zip(given,model,strict=True))
        check(data['predictions'][k]==dict(all=Counter(model),table=counts,
              supported_direction=counts['RR']+counts['SS'],contrary_direction=counts['RS']+counts['SR'],
              direction_when_unclear=counts['UR']+counts['US'],unclear_kept=counts['UU']),'unknown directions')
        if s=='A':
            target='joint.D' if k=='aligned.D' else 'joint.Y'
            before=[r for r in rows if answer(r,k)=='U']
            after=[r for r in rows if answer(r,target)=='U']
            check(data['changes'][k]==dict(to=target,moves=Counter(answer(r,k)+answer(r,target) for r in rows),
                to_direction=sum(answer(r,target) in 'SR' for r in before),
                to_unknown=sum(answer(r,k) in 'SR' for r in after)),'unknown turns')


def verify_reserve(rows,main,report):
    _,complement=recover(rows,main)
    lookup={r['id']:r for r in complement}
    extra={r['id']:r['read'] for r in report['additional']}
    checks={r['id']:r['note'] for r in report['controls']}
    check(len(extra)==len(report['additional'])==280 and len(checks)==len(report['controls'])==64 and
          checks.keys()<=lookup.keys(),'reserve size')
    check(extra.keys()=={r['id'] for r in rows if r['part']!='balanced' and r['read'] is None},
          'reserve assignment')
    notes=[q for v in extra.values() for q in v.values()]+list(checks.values())
    for v in notes:
        tag=v['tag']
        check(set(v)==set('side round answer assumed tag quotes masked'.split()) and
              len(tag)==1 and tag in 'SRAENTDVPC' and v['answer']==(tag if tag in 'SR' else 'U') and
              v['assumed']=={'T':'S','D':'R'}.get(tag,v['answer']) and v['side'] in ('A','J') and
              v['round'] in ('left','right') and type(v['quotes']) is int and
              v['quotes']>=int(tag in 'SRTD') and type(v['masked']) is bool,'reserve reading')
    check(len(notes)==624 and report['observations']==dict(n=624,citations=sum(v['quotes'] for v in notes),
            masked=sum(v['masked'] for v in notes)),'reserve counters')
    for round_no in ('left','right'):
        for s in 'AJ':
            ids=[k for k,v in checks.items() if v['round']==round_no and v['side']==s]
            check(len(ids)==16 and set(Counter(lookup[k]['pair'] for k in ids).values())=={2},'control pairs')
            def tab(key):
                return Counter(side(lookup[k],s,key)+checks[k][key] for k in ids)
            check(report['repeat'][round_no][s]==dict(n=16,
                  same=sum(side(lookup[k],s)==checks[k]['answer'] for k in ids),
                  direction=tab('answer'),category=tab('tag')),'check repeat')
    for field,n,truth,checker in [('risk',200,'R',check_risk),('unknown',120,'U',check_unknown)]:
        sampled=[r for r in rows if r['part']==field and r['read'] is not None]
        new=[dict(r,read=extra[r['id']]) for r in rows if r['part']==field and r['read'] is None]
        check(len(sampled)==20 and len(sampled+new)==n and all(r['truth']==truth for r in sampled+new),
              'reserve grouping')
        for s in 'AJ':
            check(2*sum(side(r,s,'round')=='left' for r in new)==len(new) and
                  all(set(r['read'])==set('AJ') and side(r,s,'side')==s and
                  side(r,'A','round')!=side(r,'J','round') for r in new),'reserve side')
        for key,part in [('original',sampled),('supplement',new),('full',sampled+new)]:
            checker(part,report[field][key])
    return len(extra)+40


def verify_specified(rows,primary,reserve,report):
    extra={r['id']:r['read'] for r in primary['additional']+reserve['additional']}
    initial={r['id']:(r['read'] or extra[r['id']])['J'] for r in rows}
    all_items=report['items']
    by={r['id']:r for r in all_items}
    check(len(by)==len(all_items)==len(rows)==720 and initial.keys()==by.keys(),'reference size')
    repeated=[r for r in all_items if 'repeat' in r]
    check(report['repeat']['n']==len(repeated)==36,'reference repeats')
    for k in ('answer','tag'):
        val=Counter(r['H'][k]+r['repeat'][k] for r in repeated)
        check(val==report['repeat'][k],'reference consistency')
    check(report['repeat']['agree']==sum(r['H']['answer']==r['repeat']['answer'] for r in repeated),
          'reference stability')
    citations=0
    for r in all_items:
        check(set(r) in ({'id','literal','H'},{'id','literal','H','repeat'}) and type(r['literal']) is bool,
              'reference fields')
        for k in ('H','repeat'):
            if k not in r:
                continue
            note=r[k]
            tag=note['tag']
            check(set(note)==set('tag answer assumed quotes masked'.split())
                  and len(tag)==1 and tag in 'SRTDNEAPVC' and
                  note['answer']==(tag if tag in 'SR' else 'U') and
                  note['assumed']==dict(T='S',D='R').get(tag,note['answer']) and
                  type(note['masked']) is bool and type(note['quotes']) is int and
                  note['quotes']>=int(tag in 'SRTD'),'reference note')
            citations+=note['quotes']
    check(citations==report['citations'],'reference citation totals')
    for axis,part,target in [('positive','balanced','S'),('negative','balanced','R'),('extra','risk','R'),
                             ('unknown','unknown','U')]:
        filtered=[r for r in rows if r['part']==part and r['truth']==target]
        stats=report['by'][axis]
        ids=[r['id'] for r in filtered]
        check(len(ids)==stats['n'] and stats['literal']==sum(by[i]['literal'] for i in ids),
              'reference representation')
        check(stats['gaps']['J']==Counter(initial[i]['tag'] for i in ids)
              and stats['gaps']['H']==Counter(by[i]['H']['tag'] for i in ids)
              and stats['layout']==Counter(initial[i]['answer']+by[i]['H']['answer'] for i in ids),
              'reference same-item comparison')
        check(all(by[r['id']]['literal'] for r in filtered if r['hits']['J']['all']),'reference span')
        if target=='U':
            check('answer' not in stats and 'assumed' not in stats,'unknown source label')
            continue
        for mode in ('answer','assumed'):
            matching={i for i in ids if initial[i][mode]==target}
            designated={i for i in ids if by[i]['H'][mode]==target}
            check(stats[mode]['available']==len(matching|designated),'coverage')
            for k,subset in [('both',matching&designated),('only_J',matching-designated),
                             ('only_H',designated-matching),('neither',set(ids)-matching-designated)]:
                z=stats[mode]['cells'][k]
                f=[r for r in filtered if r['id'] in subset]
                check(z['n']==len(subset) and z['literal']==sum(by[i]['literal'] for i in subset) and
                      z['span']==sum(r['hits']['J']['all'] for r in f)
                      and z['page']==sum(r['hits']['J']['document'] for r in f),'coverage breakdown')
                for method in ('aligned.X','joint.Y'):
                    pred=[answer(r,method) for r in f]
                    v=result(f,pred)
                    check(z['decisions'][method]==dict(correct=v['correct'],strict=v['strict'],
                                                    missed=v['missed'],fp=v['fp'],votes=Counter(pred)),
                          'model performance by reference')
    for key,ceiling in report['ceiling'].items():
        n,f,e=[report['by'][g][key]['available'] for g in ('positive','negative','extra')]
        check(ceiling==dict(main=n+f,positive=n,negative=f,extra=e,
             short_main=max(170-f,0),short_extra=max(170-e,0)),'reference ceiling')
    return len(all_items)
