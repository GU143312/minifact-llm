"""Tie numeric cells in the written report to their anonymous inputs. Python standard library."""
from collections import Counter
import json
from pathlib import Path
import re

OUT=Path(__file__).resolve().parents[1]/'reports'/'grounding_20261221'
DATASETS=('article','search')
MAIN='DCX'
ALL='DCNX'
CORE=('correct','strict','missed','fp')


def load(k):
    return json.loads((OUT/(k+'.json')).read_text('utf8'))


def fields(d,names):
    return [d[k] for k in names]


def compare(text,series,where,skip=1):
    """Ignore descriptive labels but check every individual number in the remaining cells."""
    rows=[s.strip('|').split('|')[skip:] for s in text.splitlines()[2:]]
    total=0
    for i,(cells,wanted) in enumerate(zip(rows,series,strict=True)):
        got=[re.findall(r'[-+]?\d+(?:\.\d+)?',v.replace('−','-')) for v in cells]
        want=[v if isinstance(v,(list,tuple)) else [v] for v in wanted]
        values=[[float(k) for k in row] for row in got]
        if values!=want:
            raise ValueError(f'{where} row {i+1}: {values!r} != {want!r}')
        total+=sum(map(len,got))
    return total


class Checks:
    def __init__(self):
        self.files={}
        self.total=0
        self.rows=0
        self.tables=0

    def check(self,name,n,seq,skip=1):
        if name not in self.files:
            blocks=(OUT/(name+'.md')).read_text('utf8').split('\n\n')
            self.files[name]=[v for v in blocks if v.startswith('|')]
        s=self.files[name][n]
        self.total+=compare(s,seq,(name,n),skip)
        self.rows+=len(s.splitlines())-2
        self.tables+=1


def news(a,t):
    headers=[]
    for key,block in zip(DATASETS,[0,2]):
        r=a[key]['report']
        append=[]
        for m in MAIN:
            for view in ('lex','focus'):
                h=r['balanced']['summary'][view][m]
                risks=r['risk']['summary'][view][m]
                numbers=fields(h,CORE)+fields(risks,('strict','missed'))
                if view=='focus':
                    headers.append(numbers)
                append.append([numbers[0],100*numbers[0]/400,*numbers[1:]])
        def cap(k,field,x):
            return min([x]+[r[k]['summary'][v]['D'][field] for v in ('lex','focus')])
        append.append([321,80,*[cap('balanced',f,n) for f,n in zip(CORE[1:],(20,30,50))],
                       cap('risk','strict',20),cap('risk','missed',30)])
        t.check('NEWS',block,append)
    t.check('REPORT',0,headers,2)


def intervention(a,t):
    h=a['matched']
    def scores(m,v):
        return h['summary'][m]['overall'][v]
    k='INTERVENTION'
    t.check(k,0,[fields(scores(m,v),(*CORE,'abstain')) for m in 'CD'
                 for v in ('two','more','sham','plus','review')])
    t.check(k,1,[[scores(m,v)[f] for m in 'CD' for f in ('correct','missed','fp')]
                 for v in ('review','one','second','plus','first','foreign_last','foreign_first')])
    t.check(k,2,[fields(scores('X',v),(*CORE,'abstain'))
                 for v in ('two','more','sham','plus','first','review','one','second')])
    sc=['more','plus','review']
    t.check(k,3,[[h['masked'][m][v]['correct'] for v in sc] for m in 'DCAN']+
              [[scores('passage',v)['correct'] for v in sc]])
    t.check(k,4,[[[v['agent']['counts'].get(y,0) for y in 'SRUA'],
                 *[fields(v['m']['X'][s],('correct','n')) for s in ('decision','retention','against_source')]]
                 for v in [a['readings']['blind']['matched']['views'][z] for z in sc]])


def controls(a,t):
    k='DIRECTION'
    b,c,d,e=[],[],[],[]
    for m in ALL:
        x=a['cross_test'][m]
        def pair(q):
            return [q['perfect'],q['evidence_changed']['both'],q['claim_changed']['both']]
        y=x['conflict']['summary']
        b.append([y['correct'],*pair(x['conflict']),*fields(y,CORE[1:])])
        q=x['missing']
        c.append([*pair(q),*fields(q['summary']['confusion'],('SS','US','UR','UU'))])
        u=a['numeric'][m]['all']
        d.append([*fields(u['single']['summary']['confusion'],('SS','RR','RS')),
                  u['wrong_scope']['correct'],u['first']['summary']['correct'],
                  u['last']['summary']['correct'],u['order']['both']])
        v=a['speech'][m]
        e.append([*[sum(v[w][f]['correct'] for w in ('quote','record')) for f in ('right','wrong')],
                  v['chronological']['both'],v['reversed']['both']])
    for i,z in enumerate((b,c,d)):
        t.check(k,i,z)
    nums=a['numeric']['X']
    t.check(k,3,[[*fields(u['single']['summary']['confusion'],('RR','RS')),
              u['wrong_scope']['correct'],u['first']['summary']['correct'],
              u['last']['summary']['correct'],u['order']['changed']]
             for u in [nums[j] for j in ('year','relative','scale','unit','population')]])
    t.check(k,4,e)
    limits=load('limits')
    order=load('ordering')['summary']
    def cuts(*keys):
        return [order[keys[0]]['scores']['X']['groups'],
                [order[s]['breakdown']['perfect'] for s in keys],
                [limits[s]['shared'] for s in keys],[limits[s]['local'] for s in keys]]
    t.check(k,5,[cuts('revision'),cuts('year'),cuts('relative'),cuts('relative_first','relative_last'),
                 cuts('scale'),cuts('scale_first','scale_last'),cuts('speech','speech_reverse')])


def readings(a,t):
    g=a['readings']
    home=g['expanded']
    k='READINGS'
    before,after,review,limits=[],[],[],[]
    for name in DATASETS:
        row=home[name]
        views=row['views']
        def total(v,r):
            return sum(r.get(y,0) for y in v)
        for letters in ('SR','R'):
            items=[views[q]['agent']['counts'] for q in ('lex','focus')]+[row['pool']]
            items.extend(views[q]['agent']['counts'] for q in ('pair','anchor','other'))
            review.append([total(letters,q) for q in items])
        for m in MAIN:
            v=views['focus']['m'][m]
            before.append([fields(v[x],('correct','n')) for x in ('against_source','decision','retention','agent')])
            v=views['pair']['m'][m]
            after.append([v['against_source']['correct'],fields(v['decision'],('correct','n')),
                        [v['decision']['confusion']['RR'],v['decision']['r']],
                        fields(v['retention'],('correct','n')),row['effects'][m]['reversal_changed']])
        for group in ('balanced','risk'):
            both=[g['budget'][name][group][x]['interval'] for x in ('focus','pool')]
            limits.append([*[fields(x,('unknown','draws')) for x in both],
                           *[x['lower'] for x in both],both[1]['flips_to_inconclusive']])
    for n,items in [(0,review),(1,before),(2,after),(4,limits)]:
        t.check(k,n,items)


def regression(a,t):
    k='REGRESSION'
    old=a['supplement']
    v=load('feedback')['results']
    seq=['before',None,None,'after','filtered','with_agent','without_cue','consistent']
    ref=[]
    for i,label in enumerate(seq):
        data=({m:old['legacy'][m]['tier'+str(i+1)] for m in MAIN} if label is None else v[label])
        ref.append([data['D']['n'],*[data[m]['correct'] for m in MAIN]])
    t.check(k,1,ref)
    t.check(k,2,[fields(v['after'][m]['confusion'],('SS','RR','RS','UU')) for m in MAIN])
    t.check(k,3,[[old['legacy'][m][g][v]['correct'] for g in ('source','reading')
                 for v in ('main','more')] for m in MAIN])
    t.check(k,4,[[r['quote']['correct'],r['content']['correct'],r['all']['changed'],
                 r['all']['both'],r['hard']['both']] for r in [old['legacy'][m]['scope'] for m in MAIN]])
    deletions=load('answer_removal')['groups']['agreed_neither']['methods']
    t.check(k,5,[[*[round(r[v]['change']*100,2) for v in ('both','control','diff')],
                 fields(r,('greater','same','lower'))] for r in [deletions[m]['all'] for m in ALL]])
    values=[old['repair'][m] for m in ALL]
    t.check(k,6,[[*[fields(x['source'][v]['confusion'],('RR','RS','RU'))
                   for v in ('initial','full','with_old')],x['whole']['correct']] for x in values])
    t.check(k,7,[[x['full']['aligned']['correct'],*[x[v]['pairs']['both']
                 for v in ('full','key_first','with_old')],x['partial']['insufficient']['correct']]
                 for x in (r['all'] for r in values)])
    cases=load('supplement')
    tally=[]
    for m in ALL:
        j=cases['methods'].index(m)
        lookup=Counter()
        for row in cases['audit']:
            if 'probe' not in row.get('tests',{}):
                continue
            items=[row['tests'][p] for p in ('probe','opposite')]
            if all(u['votes']['full'][j]==u['label'] for u in items):
                lookup[sum(r['votes']['partial'][j]=='U' for r in items)]+=1
        tally.append([sum(lookup.values()),lookup[2],lookup[1],lookup[0]])
    t.check(k,8,tally)
    rows=old['units']['all']
    t.check(k,9,[[rows['X']['selection'][v]['kept'],rows['X']['selection'][v]['direction']['correct'],
                 *[rows[m]['selection'][v]['pairs']['both'] for m in 'XCN']]
                  for v in ('lex1','lex','focus','full')])
    t.check(k,10,[fields(rows[m]['pieces']['C'],('correct','unknown','inverted','retained')) for m in ALL])


def facts(a,t):
    data=load('atomic')
    g=data['groups']['all']
    k='FACTS'
    views=('main','extracted','reviewed')
    t.check(k,1,[[row['n'],*fields(row['agent'],'SRU')]
                 for row in [data['units']['X'][q] for q in ('intact','incomplete')]])
    t.check(k,2,[fields(g[m]['source'][v],(*CORE,'abstain')) for m in ALL for v in views])
    t.check(k,3,[[fields(g[m]['substitution']['correct'],('new','removed')),
                  fields(g[m]['compare']['reviewed']['correct'],('new','removed')),
                  *[[data['groups'][z][m]['source'][v]['correct'] for v in views]
                    for z in ('single','multi','incomplete')]]
                 for m in ALL])
    t.check(k,4,[[d['decision']['correct'],d['decision']['confusion']['RR'],
                  *fields(d,('retained','unsupported','unsupported_refute'))]
                 for d in [data['units'][m]['all'] for m in ALL]])

    ledger=load('ledger')
    numbers=ledger['summary']
    t.check(k,6,[[numbers[m]['scores'][key]['table'].get('UU' if key=='outside' else 'RR',0)
                 for key in ('plain','integer','scaled','outside')] for m in 'DCANX'])
    words={'R':'反驳','S':'支持','U':'不足','X':'无效'}
    actual=[row.split('|')[3:-1] for row in t.files[k][5].splitlines()[2:]]
    for cells,key in zip(actual,('given','digit','unit','fixed','removed'),strict=True):
        outcomes=ledger['archive']['main'][key]
        expected=[words[outcomes[ledger['methods'].index(m)]] for m in ALL]
        if [w.strip() for w in cells]!=expected:
            raise ValueError('Ledger verdicts do not match '+key)


def formats(a,t):
    raw=load('formats')
    sheet=raw['summary']
    modes=('LL','LP','LG','PL','PP','PG','GL','GP','GG')
    j=raw['methods'].index('X')
    q=sheet['all']['X']['scores']
    topic='FORMAT_RESULTS'
    def hits(mode,scope):
        return sheet[scope]['X']['scores'][mode]['confusion'].get('RR',0)
    t.check(topic,0,[[q[k]['confusion']['SS'],hits(k,'all'),q[k]['confusion'].get('RS',0),
                     48-hits(k,'all'),q[k]['perfect'],hits(k,'mass'),hits(k,'distance')]
                     for k in modes])
    def paired(old,new,subset):
        pair=Counter()
        for r in raw['rows']:
            if subset!='all' and r['axis']!=subset:
                continue
            for suffix in ('_low','_high'):
                if r['truth'][old+suffix]=='R':
                    pair[tuple(r['votes'][k+suffix][j]=='R' for k in (old,new))]+=1
        return [pair[s] for s in ((True,True),(True,False),(False,True),(False,False))]
    t.check(topic,1,[paired(x,y,k) for x,y in [('LP','LG'),('PL','GL')]
                    for k in ('all','mass','distance')]+[paired('LG',k,'all') for k in ('LL','GG')])
    t.check(topic,2,[[sheet['all'][m]['scores'][key]['perfect'] for key in modes] for m in 'DCANX'])
    t.check(topic,3,[[x['scores']['literal']['correct'],x['changes']['LL_high_literal']['both'],
                     *[x['scores'][v]['correct'] for v in ('decimal','outside_L','outside_G')]]
                     for x in [sheet['all'][m] for m in 'DCANX']])


def main():
    records=load('metrics')
    checks=Checks()
    for func in (news,controls,intervention,readings,regression,facts,formats):
        func(records,checks)
    print('Reviewed numerical entries in Markdown',checks.tables,'tables',checks.rows,'rows',checks.total,'numbers')


if __name__=='__main__':
    main()
