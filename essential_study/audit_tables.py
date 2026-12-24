"""Check CSV invariants and human-facing result tables without loading a model."""
from pathlib import Path
import csv
import json
import re

BASE=Path(__file__).resolve().parents[1]/'reports/essential_20261217'


def ensure(test,message):
    if not test:
        raise ValueError(message)


def csv_checks(rows):
    seen=set()
    for i,row in enumerate(rows,2):
        key=tuple(row[s] for s in ('panel','condition','endpoint','method'))
        ensure(key not in seen,'Duplicate observation '+str(key))
        seen.add(key)
        def number(k):
            return int(row[k]) if row[k] else 0
        n,t,f,u,miss,strict,fp,unknown,x,kept=map(number,('n','support','refute','insufficient',
             'all_missed','false_as_true','true_as_false','unknown','invalid','insufficient_correct'))
        why='Check CSV row '+str(i)
        ensure(t+f+u==n>0 and 0<=strict<=miss<=f and 0<=fp<=t and 0<=kept<=u,why)
        ensure(kept<=unknown and unknown+x<=n and miss-strict+kept<=unknown+x,why)
        for col,den in [('false_as_true',f),('all_missed',f),('true_as_false',t),
                        ('insufficient_correct',u)]:
            ensure(bool(row[col])==bool(den),why)
        if key[0] in ('snopes_risk','news_risk'):
            ensure(n==f and not row['percent_correct'] and not row['correct'],why)
        else:
            c=number('correct')
            ensure(bool(row['correct']) and f-miss+kept<=c<=f-miss+kept+t-fp,why)
            ensure(row['percent_correct']==f'{100*c/n:.3f}',why)
            # On binary panels each row belongs to exactly one of these disjoint bins.
            if not u:
                ensure(c+strict+fp+unknown+x==n,why)
    return len(seen)


def tables(name):
    runs=[]
    for line in (BASE/(name+'.md')).read_text('utf8').splitlines():
        if line.startswith('|'):
            if not runs or runs[-1] is None:
                runs.append([])
            runs[-1].append([s.replace('**','').strip() for s in line.strip('|').split('|')])
        elif runs and runs[-1] is not None:
            runs.append(None)
    for table in (v for v in runs if v is not None):
        ensure(len(table)>2 and all(len(r)==len(table[0]) for r in table),name+' table')
        yield table[0][0],table[2:]


def audit():
    def load(name):
        return json.loads((BASE/(name+'.json')).read_text('utf8'))
    d,x=load('development'),load('external')
    sn=d['snopes']
    flags=('strict','missed','fp')
    nchecked=0
    def pick(z,keys=flags):
        return [z[k] for k in keys]
    def group(panel):
        tag='main' if panel=='balanced' else 'extra'
        return {**x['news'][tag]['overall']['methods'],**x['transfer'][panel]['methods']}
    def primary(z,q):
        return [z['correct'],f"{100*z['correct']/z['n']:.2f}%"]+pick(z)+pick(q,flags[:2])
    def check(actual,expect,label):
        nonlocal nchecked
        expect=list(map(str,expect))
        ensure(actual==expect,f'{label} displays {actual}, expected {expect}')
        nchecked+=1
    for name in ('REPORT','PRIMARY','HISTORY','TRANSFER_RESULTS','ANNOTATIONS'):
        _,rows=next(tables(name))
        for row in rows:
            m=row[0].split()[0]
            if m not in group('balanced'):
                ensure(m in ('绝对要求','本组点估计要求'),name+' method')
                continue
            if name=='ANNOTATIONS':
                r=d['development']['nested']
                expected=[r[k]['methods'][m]['correct'] for k in ('91','59','37')]
                expected+=pick(r['91']['methods'][m])+[r['91']['methods'][m]['retained']]
            elif name=='HISTORY':
                z=sn['balanced']['methods'][m]
                expected=primary(z,sn['risk']['methods'][m])
                expected.insert(5,f"{z['abstain']} / {z['invalid']}")
            else:
                expected=primary(group('balanced')[m],group('risk')[m])
                if name=='TRANSFER_RESULTS':
                    expected.insert(0,sn['balanced']['methods'][m]['correct'])
            check(row[1:],expected,name+' '+m)
    for row in list(tables('HISTORY'))[2][1]:
        m=row[0]
        expected=[sn['errors'][k]['methods'][m]['correct']
                  for k in ('old_errors','old_insufficient','old_scope','old_correct')]
        check(row[1:],expected,'HISTORY errors '+m)
    for row in list(tables('DECISIONS'))[-1][1]:
        m=row[0]
        t=d['twins']
        expected=[t['pairs']['by_method'][m]['both'],t['paired_changes'][m]['both_right_then_unknown']]
        expected+=pick(x['science']['evidence']['methods'][m],('correct','missed'))
        expected+=[x['science']['no_rationale']['methods'][m]['retained']]
        expected+=pick(group('balanced')[m],('correct','missed'))
        check(row[1:],expected,'DECISIONS '+m)
    for row in list(tables('STABILITY'))[1][1]:
        m,mode=row[:2]
        k='rebatch' if mode=='原规则' else 'separated'
        def pair(panel,key):
            item=x['isolation'][panel][k]
            return ' → '.join(str(item[a]['methods'][m][key]) for a in ('start','end'))
        expected=[x['isolation']['balanced'][k]['change'][m]['switched']]
        expected+=[pair('balanced',z) for z in ('correct',*flags)]
        expected+=[pair('risk',z) for z in flags[:2]]
        check(row[2:],expected,'STABILITY '+m)
    for row in list(tables('NEWS_GAPS'))[1][1]:
        m=row[0]
        a=x['news']['audit']['original']
        p=a['start']['methods'][m]
        q=a['end']['methods'][m]
        v=a['change'][m]
        expected=[p['correct'],x['pool80']['source']['end']['methods'][m]['correct'],
                  q['correct'],f"{v['wins']} / {v['losses']}"]+[f'{p[k]} → {q[k]}' for k in flags]
        check(row[1:],expected,'NEWS_GAPS '+m)
    for row in list(tables('EVIDENCE'))[2][1]:
        m=row[0]
        p=x['science']['evidence']['methods'][m]
        q=x['science']['only']['methods'][m]
        expected=[p['correct'],q['correct']]+[f'{p[k]} → {q[k]}' for k in flags]
        check(row[1:],expected,'EVIDENCE '+m)
    for i,(_,rows) in enumerate(tables('VOTES')):
        names=['controls','same_two','including_archive','any_search_view']
        for label,row in zip(names,rows,strict=True):
            if not i:
                v=x['selection']
                expected=pick(v['balanced'][label]['extremes'],('correct','strict','missed'))
                expected+=pick(v['risk'][label]['extremes'],flags[:2])
            else:
                v=x['hard_votes'][label]
                expected=pick(v,('patterns','mixed_patterns','mixed_cases'))
                expected+=pick(v['selection_only'],('max_correct','min_missed'))
            check(row[1:],expected,'VOTES '+label)
    for path in BASE.glob('*.md'):
        list(tables(path.stem))
        for link in re.findall(r'\]\(([^)]+)\)',path.read_text('utf8')):
            if not link.startswith(('https://','http://','#')):
                ensure((BASE/link.split('#')[0]).is_file(),'Missing link '+link)
    with (BASE/'scores.csv').open('r',encoding='ascii',newline='') as f:
        n=csv_checks(csv.DictReader(f))
    ensure(n==510 and nchecked>=60,'Insufficient table coverage')
    print('CSV rows checked',n,'report rows checked',nchecked,'local document links ok')


if __name__=='__main__':
    audit()
