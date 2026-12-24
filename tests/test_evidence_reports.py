"""Cross-check the Chinese tables directly from anonymous decisions using only the standard library."""
from collections import Counter,defaultdict
import json
import math
from pathlib import Path
import re
import unittest


FOLDER = Path(__file__).resolve().parents[1]/'reports/evidence_20261214'
T,F,U = 'SUPPORTED','REFUTED','NOT_ENOUGH_INFO'


def rows(source):
    return json.loads((FOLDER/(source+'.json')).read_text(encoding='utf8'))


def table(report,leading):
    result = []
    include = False
    for line in (FOLDER/(report+'.md')).read_text(encoding='utf8').splitlines():
        if include:
            if not line.startswith('|'):
                break
            if not re.fullmatch(r'[|\s:\-]+',line):
                result.append([x.strip().replace('**','') for x in line[1:-1].split('|')])
        if line.startswith('| '+leading):
            include = True
    if not result:
        raise ValueError('Missing table '+report+' / '+leading)
    return result


def score(data,prediction):
    matrix = Counter((a['truth'],prediction(a)) for a in data)
    return dict(correct=matrix[T,T]+matrix[F,F]+matrix[U,U],binary=matrix[T,T]+matrix[F,F],
                strict=matrix[F,T],missed=sum(a['truth']==F for a in data)-matrix[F,F],fp=matrix[T,F],
                abstain=sum(count for (y,p),count in matrix.items() if p==U),
                unknown=f'{matrix[U,T]} / {matrix[U,F]}')


class SourceToTableTests(unittest.TestCase):
    def test_news(self):
        data = rows('news_cases')
        main = [r for r in data if r['panel']=='main']
        extra = [r for r in data if r['panel']=='extra']
        self.assertEqual(Counter(r['truth'] for r in main),{T:200,F:200})
        self.assertEqual(Counter(r['truth'] for r in extra),{F:300})
        first = table('NEWS','方法 | 正确数 / 400')
        last = table('NEWS','方法 | 假判真 / 300')
        self.assertEqual(len(first),9)
        self.assertEqual(len(last),9)
        for name,count,rate,ft,miss,tf,abstain in first:
            s = score(main,lambda x:x['results'][name[0]])
            self.assertEqual([int(n) for n in (count,ft,miss,tf,abstain)],
                             [s[k] for k in ('correct','strict','missed','fp','abstain')])
            self.assertEqual(float(rate[:-1]),s['correct']/4)
        for name,strict,missed in last:
            s = score(extra,lambda x:x['results'][name[0]])
            self.assertEqual((int(strict),int(missed)),(s['strict'],s['missed']))

    def test_reference(self):
        old = {r['case'] for r in rows('series_cases') if r['selection']=='independent'}
        full = rows('reference_cases')
        for group,n in [('replay',205),('transformed',300)]:
            sub = [r for r in full if r['kind']==group and r['truth'] in (T,F,U)
                   and (group=='transformed' or r['case'] in old)]
            self.assertEqual(len(sub),n)
            values = table('REFERENCE','方法 | 三类答对 / '+str(n))
            for f,x in zip(('D','legacy','explicit','C'),values,strict=True):
                s = score(sub,lambda r:r[f] if f in ('D','C') or r[f] in (T,F) else r['D'])
                self.assertEqual(x[1:],[str(s[k]) for k in ('correct','binary','strict','missed','fp','unknown')])

    def test_controls(self):
        sub = rows('contrast_cases')
        for k,cell in zip(('D','D_math','C','C_math','calc','direct_calc','refute_only'),
                          table('CONTROL','方法 | 真判真'),strict=True):
            matrix = Counter((x['truth'],x['results'][k]) for x in sub)
            self.assertEqual(list(map(int,cell[1:])),[matrix[T,T],matrix[T,F],matrix[F,T],
                             120-matrix[F,F],matrix[U,T],matrix[U,U]])

    def test_piece_changes(self):
        old = rows('piece_cases')
        choices = [(T,'S',F),(F,'R',T)]
        data = table('PIECES','原 C 的错误')
        for line,(truth,relation,decision) in zip((data[:2],data[2:]),choices,strict=True):
            sub = [x for x in old if x['panel']!='new' and x['truth']==truth and x['relation']==relation
                   and x['results']['C']['raw']==decision]
            for model,record in zip(('C','D'),line,strict=True):
                values = []
                for key in ['raw','cited','rest','swap','empty']:
                    c = Counter(x['results'][model][key] for x in sub)
                    values.append(' / '.join(str(c[v]) for v in (T,F,U)))
                self.assertEqual(record[2:],values)

    def test_repair_ceiling(self):
        focus = {x['case']:x['point'] for x in rows('reading_cases')}
        new = [x for x in rows('news_cases') if x['panel']=='main']
        self.assertEqual(len(focus),400)
        self.assertEqual(sum(t in ('N','U','Y') for t in focus.values()),97)
        values = table('TRIAGE','原方法 | 假设全修后正确 / 400')
        self.assertEqual(len(values),9)
        for row in values:
            stats = score(new,lambda x:x['truth'] if focus[x['case']] in ('N','U','Y') else x['results'][row[0]])
            self.assertEqual([int(row[i]) for i in (1,3,4,5)],[stats[k] for k in ('correct','strict','missed','fp')])
            self.assertEqual(float(row[2][:-1]),stats['correct']/4)
            self.assertFalse(stats['correct']>=321 and stats['strict']<=12 and stats['missed']<=30 and stats['fp']<=50)

    def test_revision_pairs(self):
        sub = [x for x in rows('revision_cases') if x['panel'] in ('year','number')]
        group = defaultdict(list)
        for t in sub:
            group[t['event']].append(t)
        self.assertEqual(len(group),356)
        def correct(items,use):
            return all((F if use and x['veto'] and x['C']==T else x['C'])==x['truth'] for x in items)
        data = json.loads((FOLDER/'revision_metrics.json').read_text(encoding='utf8'))
        flags = Counter((correct(pair,False),correct(pair,True)) for pair in group.values())
        b = data['main']['arms']['C_check']
        self.assertEqual((b['pair_gain'],b['pair_loss']),(flags[False,True],flags[True,False]))
        self.assertEqual(b['both'],flags[True,True]+flags[False,True])
        n = b['pair_gain']+b['pair_loss']
        # Independently sum the exact binomial masses at least as extreme as the observed split.
        mass = math.comb(n,b['pair_loss'])
        p = sum(math.comb(n,k) for k in range(n+1) if math.comb(n,k)<=mass)/2**n
        self.assertAlmostEqual(b['sign_p'],p,places=15)
        s = score(sub,lambda x:F if x['C']==T and x['veto'] else x['C'])
        self.assertEqual([s[t] for t in ('correct','strict','missed','fp')],
                         [b[t] for t in ('correct','strict','missed','fp')])

    def test_opportunity(self):
        news = [r for r in rows('news_cases') if r['panel']=='main' and r['truth']!=r['results']['C']]
        focus = {r['case'] for r in rows('reading_cases') if r['point'] in 'NUY'}
        excerpts = {r['case']:r for r in rows('opportunity_cases')+rows('target_cases')}
        lines = table('OPPORTUNITY','原判决 | 失分')
        selected = set()
        for line,(y,decision) in zip(lines,[(T,F),(F,T),(T,U),(F,U),(None,None)],strict=True):
            sub = {r['case'] for r in news if not y or (r['truth'],r['results']['C'])==(y,decision)}
            available = {i for i in sub if excerpts[i]['target']=='O'}
            actual = {r['case']:r['truth'] for r in news}
            matches = {i for i in available if excerpts[i]['relation']=={T:'S',F:'R'}[actual[i]]}
            opposite = {i for i in available if excerpts[i]['relation']=={T:'R',F:'S'}[actual[i]]}
            selected.update(matches)
            self.assertEqual(list(map(int,line[1:])),[len(sub),len(available),len(matches),len(focus & matches),
                             len(opposite),sum(excerpts[i]['clipped'] for i in sub)])
        for line,taken in zip(table('OPPORTUNITY','假设能修对的失分集合'),[set(),focus,selected,selected|focus],strict=True):
            c=Counter((r['truth'],r['results']['C']) for r in news if r['case'] not in taken)
            n=400-c.total()
            self.assertEqual(line[1:],[str(n),f'{n/4:.2f}%',str(c[F,T]),str(c[F,T]+c[F,U]),str(c[T,F]),str(c[T,U])])

    def test_revision_table_and_multisegment_risk(self):
        entries=rows('revision_cases')
        pairs=defaultdict(list)
        for x in entries:
            if x['panel'] in ('number','year'):
                pairs[x['event']].append(x)
        report=table('REVISIONS','方法 | 整对答对 / 356')
        modes=['D','D_check','C','C_check','C_date','C_value','C_literal']
        for line,mode in zip(report,modes,strict=True):
            def decide(x):
                veto=(x['literal_miss'] if mode=='C_literal' else
                      x['veto'] and (mode.endswith('_check') or mode=='C_'+x['kind']))
                return F if veto and x[mode[0]]==T else x[mode[0]]
            both=sum(all(decide(x)==x['truth'] for x in pair) for pair in pairs.values())
            ctr=Counter((r['truth'],decide(r)) for p in pairs.values() for r in p)
            self.assertEqual(list(map(int,line[1:])),[both,ctr[T,T]+ctr[F,F],ctr[T,T],ctr[F,F],
                ctr[F,T],356-ctr[F,F],ctr[T,F],ctr[T,U]+ctr[F,U],ctr[T,None]+ctr[F,None]])
        segment={r['case']:r for r in rows('segment_counts')}
        known=[r for r in entries if r['panel'] in ('news','extra','history')]
        self.assertEqual((len(known),len(segment)),(1794,19))
        self.assertFalse(any(x['veto'] for x in known))
        hits=[x for x in known if x['case'] in segment and segment[x['case']]['conflicts']]
        self.assertEqual(len(hits),5)
        self.assertTrue(all(x['kind']=='none' for x in hits))
        self.assertEqual(Counter(x['truth'] for x in hits if x['C']==T),{T:2,F:1})
        self.assertEqual(Counter(x['truth'] for x in hits if x['D']==T),{F:1})

    def test_original_true_cases(self):
        data=rows('diagnostic_cases')
        self.assertEqual(Counter(x['truth'] for x in data),{T:547,F:547})
        true=[r for r in data if r['truth']==T]
        for arm,recorded in zip((T,F,U),table('DIAGNOSIS','结果 | 原 3B 直判 D'),strict=True):
            self.assertEqual(list(map(int,recorded[1:])),[sum(r[m]==arm for r in true) for m in ('D','C')])
        rejected=[r for r in true if r['C']==F]
        self.assertEqual(len(rejected),101)
        for code,recorded in zip(('S','I','A','R',None),table('DIAGNOSIS','C 判假的 101 条'),strict=True):
            counts=Counter(r['D'] for r in rejected if not code or r['relation']==code)
            self.assertEqual(list(map(int,recorded[1:])),[counts[T],counts[F],counts[U],counts.total()])
        for correct,k in zip(('N','U','Y','NUY'),table('DIAGNOSIS','最关键的核验点'),strict=True):
            t=[r for r in true if r['C']!=T and r['focus'] in correct]
            f=[r for r in data if r['truth']==F and r['C']==T and r['focus'] in correct]
            self.assertEqual([int(k[1]),int(k[2])],[sum(r['C']==m for r in t) for m in (F,U)])
            self.assertEqual(list(map(int,k[3].split(' / '))),[sum(r['relation']==a for r in t) for a in 'SIAR'])
            self.assertEqual(list(map(int,k[4:])),[len(f),sum(r['relation']=='R' for r in f)])
        self.assertEqual(Counter(x['truth'] for x in data if x['D']==T and x['C']==F),{T:12,F:42})
        self.assertEqual(Counter(x['truth'] for x in data if x['D']==U and x['C']==F),{T:43,F:93})

    def test_index_table(self):
        original={r['case']:r for r in rows('news_cases')}
        v=rows('index_cases')
        for r in v:
            x=original[r['case']]
            r.update(truth=x['truth'],panel=x['panel'],publisher=x['publisher'])
        important=[r for r in v if r['panel']=='main']
        other=[r for r in v if r['panel']=='extra']
        for model in ('C','D'):
            cols=table('INDEX',model+' 输入 | 判真')
            for rec,k in zip(cols,'RHOWNUYA',strict=True):
                def pick(x):
                    return x[model][k]
                s=score(important,pick)
                freqs=Counter(pick(i) for i in important)
                scores=score(other,pick)
                expect=[freqs[T],freqs[F],freqs[U],freqs[None],s['correct'],s['strict'],s['missed'],s['fp']]
                self.assertEqual([int(x) for x in rec[1:-1]],expect)
                self.assertEqual(rec[-1],str(scores['strict'])+' / '+str(scores['missed']))
            summary=rows('index_metrics')['models'][model]['groups']['main']['differences']['OW']
            pairs=Counter((r[model]['O'],r[model]['W']) for r in important)
            self.assertEqual(summary['groups'],len({x['publisher'] for x in important}))
            self.assertEqual(summary['changed'],sum(n for (a,b),n in pairs.items() if a!=b))
            self.assertEqual(summary['into_true'],sum(n for (a,b),n in pairs.items() if a!=T and b==T))
            self.assertEqual(summary['out_of_true'],sum(n for (a,b),n in pairs.items() if a==T and b!=T))

    def test_default_tables(self):
        old = rows('diagnostic_cases')
        new = [dict(case=r['case'],truth=r['truth'],**r['results'])
               for r in rows('news_cases') if r['panel']=='main']
        first = {r['case']:(r['relation'],r['focus']) for r in old if r['relation']}
        added = {r['case']:(r['relation'],r['focus']) for r in rows('default_cases')}
        newer = {r['case']:(r['before'],r['point']) for r in rows('reading_cases')}
        self.assertEqual([len(x) for x in (old,new,first,added,newer)],[1094,400,366,131,400])
        self.assertFalse(first.keys() & added.keys())
        self.assertEqual(sum(not x for x,y in added.values()),2)
        frame = {'旧四组':(old,first | added),'新主组':(new,newer)}
        move = table('DEFAULT','新闻组 | D 原判')
        self.assertEqual(len(move),6)
        for panel,answer,n,*rest in move:
            selection = [r for r in frame[panel][0] if r['truth']==T and
                         r['D']=={'真':T,'假':F,'弃答':U}[answer]]
            counts=Counter(r['C'] for r in selection)
            self.assertEqual(int(n),len(selection))
            self.assertEqual(list(map(int,rest)),[counts[k] for k in (T,F,U)])
        kinds = {'真判假':(T,F),'真例弃答':(T,U),'假判真':(F,T)}
        found = set()
        for panel,m,kind,n,s,i,r,a,skipped,qty in table('DEFAULT','新闻组 | 判断器 | 失分'):
            people,readings = frame[panel]
            selection = [readings[v['case']] for v in people if (v['truth'],v[m])==kinds[kind]]
            rel,focus = (Counter(item[j] for item in selection) for j in range(2))
            self.assertEqual(list(map(int,(n,s,i,r,a,skipped))),
                             [len(selection)]+[rel[k] for k in ('S','I','R','A',None)])
            self.assertEqual(list(map(int,qty.split(' / '))),[focus[k] for k in 'NUY'])
            found.add((panel,m,kind))
        self.assertEqual(found,{(p,m,k) for p in frame for m in 'DC' for k in kinds})

    def test_denominators(self):
        all_news=[r for r in rows('news_cases') if r['panel']=='main']
        quality = {r['case']:r['before'] for r in rows('reading_cases')}
        lines=table('RATES','原标签 | 原材料')
        self.assertEqual(len(lines),6)
        for label,material,n,d,c,d_rate,c_rate in lines:
            truth = {'真':T,'假':F}[label]
            k = {'支持':'S','不足':'I','反驳':'R','歧义':'A'}[material]
            group=[r for r in all_news if r['truth']==truth and quality[r['case']]==k]
            self.assertEqual(int(n),len(group))
            for m,counts,rate in zip('DC',[d,c],[d_rate,c_rate]):
                actual = Counter(r['results'][m] for r in group)
                self.assertEqual(list(map(int,counts.split(' / '))),[actual[p] for p in (T,F,U)])
                self.assertAlmostEqual(float(rate[:-1]),100*actual[F if truth==T else T]/len(group),delta=.00501)
        rates=rows('rates_metrics')
        for line in table('RATES','原标签 | 按什么分层'):
            g='true' if line[0]=='真' else 'false'
            k='site' if line[1]=='核查网站' else 'site_focus'
            for m in 'DC':
                x=rates[g][m]['wrong'][k]
                self.assertEqual(line[2:],[str(x['sites']),str(x['cells']),
                                           f"{x['insufficient_n']} / {x['aligned_n']}",str(x['weight'])])
        for row in table('RATES','原标签与风险 | 方法 | 原始差值 | 同网站'):
            desc,m,raw,site,srange,both,brange=row
            g='true' if desc.startswith('真') else 'false'
            k='wrong' if desc in ('真判假','假判真') else 'lost'
            result=rates[g][m][k]
            for mode,point,limits in (('site',site,srange),('site_focus',both,brange)):
                self.assertAlmostEqual(float(point),100*result[mode]['gap'],delta=.00501)
                for z,v in zip(limits.split(' 至 '),result[mode]['leave_site_out'],strict=True):
                    self.assertAlmostEqual(float(z),100*v,delta=.00501)

    def test_disjoint_guard_report(self):
        data=rows('caution_cases')
        self.assertEqual(Counter(r['panel'] for r in data),dict(year=330,number=612,context=200,missing=200))
        self.assertEqual(len({r['event'] for r in data}),671)
        self.assertEqual(rows('caution_design')['prior_pages'],856)
        self.assertFalse(any(r['veto'] and not r['original'] for r in data))
        conditions=[(m,k) for m in ('C','D') for k in (None,'original','veto')]
        selected=[r for r in data if r['panel'] in ('year','number')]
        for row,(m,k) in zip(table('CAUTION','判断器 | 整对答对 / 471'),conditions,strict=True):
            def pred(r):
                return F if k and r[k] and r[m]==T else r[m]
            s=score(selected,pred)
            mistakes={r['event'] for r in selected if pred(r)!=r['truth']}
            changed=Counter(r['truth'] for r in selected if pred(r)!=r[m])
            self.assertEqual(int(row[1]),471-len(mistakes))
            self.assertEqual(list(map(int,row[2:7])),[s[x] for x in ('correct','strict','missed','fp','abstain')])
            self.assertEqual(int(row[7]),sum(pred(r) is None for r in selected))
            self.assertEqual(row[8],f'{changed[F]} / {changed[T]}')

    def test_main_report(self):
        data=rows('news_cases')
        for line,method in zip(table('REPORT','方法 | 正确 / 400'),'DCPMLA',strict=True):
            main=score([x for x in data if x['panel']=='main'],lambda x:x['results'][method])
            extra=score([x for x in data if x['panel']=='extra'],lambda x:x['results'][method])
            self.assertEqual(line[0][0],method)
            self.assertEqual([int(line[k]) for k in (1,3,4,5)],[main[k] for k in ('correct','strict','missed','fp')])
            self.assertEqual(float(line[2].removesuffix('%')),main['correct']/4)
            self.assertEqual(list(map(int,line[-1].split(' / '))),[extra['strict'],extra['missed']])

    def test_extra_guard_panels(self):
        data=rows('caution_cases')
        groups=['main','year','number','context','missing']
        news=[x for x in rows('revision_cases') if x['panel'] in ('history','extra','news')]
        self.assertEqual(len(news),1794)
        self.assertFalse(any(x['veto'] for x in news))
        for panel,line in zip(groups,table('CAUTION','分组 | 输入数 | K 拦真'),strict=True):
            sub=[r for r in data if r['panel'] in (('year','number') if panel=='main' else (panel,))]
            self.assertEqual(int(line[1]),len(sub))
            for condition,field in zip(('original','veto'),line[2:4],strict=True):
                self.assertEqual(list(map(int,field.split(' / '))),
                                 [sum(r[condition] and r['truth']==k for r in sub) for k in (T,F,U)])
            self.assertEqual(int(line[4]),sum(r['reason']=='review' for r in sub))
        def measure(group,model,key,missing):
            sub = [r for r in data if r['panel']==group]
            def pred(r):
                return F if key and r[key] and r[model]==T else r[model]
            s=score(sub,pred)
            both=len(sub)//2-len({r['event'] for r in sub if pred(r)!=r['truth']})
            if missing:
                split=Counter(pred(r) for r in sub if r['truth']==U)
                return [both,s['correct'],split[T],split[F],split[U],s['fp']]
            return [both,s['correct'],s['strict'],s['missed'],s['fp']]
        for missing in (False,True):
            order=['missing'] if missing else ['year','number','context']
            columns=table('CAUTION','支持与不足 | 整对答对' if missing else '分组 | 对数 | 判别')
            for line,(g,m) in zip(columns,[(g,m) for g in order for m in 'CD'],strict=True):
                values=[measure(g,m,k,missing) for k in (None,'original','veto')]
                self.assertEqual(list(zip(*values)),[tuple(map(int,f.split(' → '))) for f in line[1 if missing else 3:]])

    def test_guard_comparison(self):
        data=[r for r in rows('caution_cases') if r['panel'] in ('year','number')]
        def correct(m,k):
            pairs=defaultdict(int)
            for r in data:
                p=F if k and r[m]==T and r[k] else r[m]
                pairs[r['event']]+=int(p==r['truth'])
            return pairs
        order=[(m,a,b) for m in 'CD' for a,b in [(None,'original'),(None,'veto'),('original','veto')]]
        for (m,a,b),line in zip(order,table('CAUTION','比较 | 改对 / 改错'),strict=True):
            before,after=correct(m,a),correct(m,b)
            gain=sum(v==2 and before[k]!=2 for k,v in after.items())
            loss=sum(v==2 and after[k]!=2 for k,v in before.items())
            self.assertEqual([gain,loss],list(map(int,line[1].split(' / '))))
            self.assertAlmostEqual(float(line[2]),100*(gain-loss)/471,delta=.00501)
            self.assertAlmostEqual(float(line[4]),100*(sum(after.values())-sum(before.values()))/942,delta=.00501)
            n=gain+loss
            p=min(1.0,sum(math.comb(n,k) for k in range(min(gain,loss)+1))*2/(2**n))
            if line[-1]=='<0.0001':
                self.assertLess(p,.0001)
            else:
                self.assertAlmostEqual(p,float(line[-1]),delta=.000051)

    def test_notation_table_and_cost(self):
        result=rows('notation_metrics')
        cohort=rows('caution_cases')
        flags = {r['case'] for r in result['records']}
        examples = [r for r in cohort if r['case'] in flags]
        self.assertEqual(len(examples),2)
        self.assertEqual(len({r['event'] for r in examples}),1)
        self.assertEqual({r['truth'] for r in examples},{T,F})
        for r in examples:
            self.assertTrue(r['original'] and r['veto'] and r['C']==T and r['D']==T)
        for line,k in zip(table('NOTATION','材料 | 输入数 | 版本'),
                          ['news','development','first','second','second'],strict=True):
            actual=result['summary'][k]
            model=actual['methods'][line[2]]
            self.assertEqual(int(line[1].replace(',','')),actual['n'])
            self.assertEqual([int(line[3]),int(line[4])],[model['proposals'],model['held']])
            for entry,m in zip(line[5:],'DC',strict=True):
                self.assertEqual(list(map(int,entry.split(' / '))),
                                 [model[m]['restore_true'],model[m]['miss_again']])


if __name__=='__main__':
    unittest.main()
