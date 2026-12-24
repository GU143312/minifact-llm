"""No network, GPU, private material, notification or hosted model required."""
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import numpy as np
from record_study import census,heads,inputs,metrics
from repair_study import census as allrows,complete,census_check,reserve,reserve_stats,gaps,integrity,receipts,reference,reference_stats,dashboard
from repair_study import (binding,blind,boundary,boundary_check,continuation,crosscheck,effects,evidence,features,focus,kernel,large,ledger,
         links,material,merge,numbers,numeric,outcome,paged,rank,routing,salience,sample,
         response,review,swap,switchback,streaming,support,threshold,train,views,withdraw)


class Isolation(unittest.TestCase):
    def test_workspace_restores_paths(self):
        path=inputs.PACK
        with self.assertRaisesRegex(RuntimeError,'test'):
            with routing.workspace():
                self.assertNotEqual(inputs.PACK,path)
                with self.assertRaisesRegex(ValueError,'nest'):
                    with routing.workspace():
                        pass
                raise RuntimeError('test')
        self.assertEqual(inputs.PACK,path)

    def test_skip_prior_and_catch_duplicate(self):
        history=sample.Events()
        history.accept('体育馆周六开放邀市民训练',True)
        self.assertFalse(history.accept('体育馆周六开放邀市民训练。'))
        self.assertTrue(history.accept('湖畔一座桥梁需要加固'))

    def test_shingle_lengths(self):
        self.assertEqual(list(sample.shingles('a'*39)),[])
        self.assertEqual([len(v) for v in sample.shingles('b'*55)],[40,40])

    def test_packet_ignores_label(self):
        p=inputs.packet('测试题目',['测试材料'])
        self.assertEqual(set(p),{'id','text','passages'})
        self.assertNotIn('truth',views.route('late','A'))

    def test_private_indices(self):
        self.assertEqual(views.route('late','a'),('probe_only_late','single'))
        self.assertEqual(views.route('late','c'),('probe_expanded_late','updated'))
        self.assertEqual(views.route('numeric','J'),('probe_numeric',None))
        self.assertRaises(ValueError,features.prefix,'fit','c')

    def test_counterfactuals_only_from_same_claim(self):
        p=inputs.packet('甲',['一','二'])
        q=inputs.packet('甲',['二','三'])
        j=inputs.packet('甲',['一','二','三'])
        features.check_panels({1:p},{1:q},{1:j})
        self.assertRaises(ValueError,features.check_panels,{1:p},{1:q},{1:p})
        self.assertRaises(ValueError,features.check_panels,{1:p},{1:q},{1:dict(j,text='乙')})

    def test_store_and_detect_drift(self):
        with TemporaryDirectory() as d:
            p=Path(d)
            with patch.object(features,'code',return_value={}),patch.object(
                    features.merge,'DESIGN',Path(__file__)):
                features.store(p,dict(signals=[[1,2]]),[dict(id='x')],{},(),True)
                x,records,_=features.fetch(p)
                self.assertEqual(x['signals'].shape,(1,2))
                self.assertEqual(records,[dict(id='x')])
                (p/'signals.npy').write_bytes(b'oops')
                self.assertRaisesRegex(ValueError,'mismatch',features.fetch,p)

    def test_reject_invalid_vectors(self):
        with TemporaryDirectory() as d:
            self.assertRaises(ValueError,features.store,Path(d),dict(a=[[np.inf]]),
                              [dict(id='a')],{},(),True)


class Snippets(unittest.TestCase):
    def test_union_and_no_repeated_votes(self):
        self.assertEqual(merge.merge(['乙','甲乙','甲乙','丙']),['甲乙','丙'])
        self.assertEqual(merge.merge(['丙','甲','丁','乙']),['丙','甲','丁','乙'])

    def test_union_inputs(self):
        for invalid in [[],['a',' '],['a']*5]:
            self.assertRaises(ValueError,merge.merge,invalid)

    def test_offsets(self):
        src='  测试。\n'
        r=material.quote(src,0,len(src))
        self.assertEqual(r,dict(start=2,end=5,text='测试。'))
        self.assertRaises(ValueError,material.quote,src,0,2)

    def test_date_lead(self):
        src='时间 2023年7月18日 发布\n'+'甲'*700+'。'
        row=dict(doc=7,start=350,end=650,text=src[350:650])
        v=material.widen(src,row)
        self.assertIsNotNone(v['lead'])
        self.assertEqual(evidence.raw([v]),[row])
        self.assertLessEqual(len(v['body']['text']),408)
        kinds=evidence.split([v])
        self.assertEqual(len(kinds),2)
        for r in kinds:
            self.assertEqual(r['text'],src[r['start']:r['end']])

    def test_head_not_faked(self):
        self.assertIsNone(material.date_line('2022年2月30日',12))
        self.assertIsNone(material.date_line('2021年6月1日',3))

    def test_keep_year_in_body(self):
        src='消息 2023年7月18日\n'+'甲'*340+'2023年7月18日'+'乙'*400
        v=material.widen(src,dict(doc=7,start=321,end=621,text=src[321:621]))
        self.assertIsNone(v['lead'])

    def test_fail_on_moved_text(self):
        self.assertRaises(ValueError,material.widen,'12345',dict(doc=3,start=1,end=4,text='123'))

    def test_no_extra_coordinates(self):
        self.assertRaises(ValueError,evidence.split,[dict(doc=1,lead=None,
            body=dict(start=0,end=10,text='a'*10),base=[0,10],text='b'*10)])

    def test_no_double_counting_at_overlap(self):
        ref=dict(start=0,end=100,doc=7)
        a=dict(start=0,end=28,doc=7)
        b=dict(start=40,end=65,doc=7)
        self.assertFalse(census.hit([a,a],ref)['thirty'])
        self.assertTrue(census.hit([a,b],ref)['majority'])
        self.assertFalse(census.hit([dict(a,doc=8)],ref)['document'])

    def test_generic_retrieval(self):
        self.assertEqual(links.search_features({'topic':[[1,2.]],'literal':[[2,3.]]},1)[:5],
                         [1,1,2.,1.,0.])
        self.assertEqual(links.search_features({'topic':[[1,2.]],'literal':[[2,3.]]},1)[5],41)

    def test_local_anchor_excludes_distractor(self):
        s='甲'*400+'民航旅客吞吐总量大幅增加'+'乙'*180
        i,j=links.local('民航旅客吞吐总量增加',s)
        self.assertLessEqual(j-i,142)
        self.assertIn('民航旅客吞吐总量',s[i:j])

    def test_numeric_hints_do_not_decide(self):
        a=links.evidence('2025年客流2万人',['2025年客流20000人'])
        self.assertEqual(len(a),158)
        self.assertTrue(np.isfinite(a).all())
        self.assertRaises(ValueError,links.evidence,'句子',[])

    def test_direction_and_unit(self):
        self.assertEqual(links.direction('同比下降'),-1)
        self.assertEqual(links.direction('同比增长'),1)
        self.assertNotEqual(next(links.values('3人次'))[0],next(links.values('3人'))[0])

    def test_same_pair_in_rank_fold(self):
        q=[dict(id='a',passages=[dict(doc=2),dict(doc=1)]),dict(id='b',passages=[dict(doc=3)])]
        truth=[dict(id='a',doc=1,pair=4),dict(id='b',doc=4,pair=4)]
        folds,labels=rank.label_folds(q,truth)
        self.assertEqual(len(set(folds)),1)
        np.testing.assert_array_equal(labels,[0,1,0])
        a,b=rank.label_folds(q,[dict(r,truth='S') for r in truth])
        np.testing.assert_array_equal(a,folds)
        np.testing.assert_array_equal(b,labels)

    def test_invalid_rank_scores(self):
        self.assertRaises(ValueError,rank.choices,dict(passages=[dict(doc=1),dict(doc=2)]),[3,np.nan])


class TokenScoring(unittest.TestCase):
    def test_first_is_predicted_before_seen(self):
        self.assertEqual(continuation.tail([7,8],[10]),[7,8])
        self.assertEqual(continuation.tail([7,8],[10,11,12]),[7,8,10,11])
        self.assertRaises(ValueError,continuation.tail,[],[1])
        self.assertRaises(ValueError,continuation.tail,[1]*8192,[1])

    def test_positions(self):
        continuation.positions('中 国',[(0,1),(0,1),(2,3)])
        self.assertRaises(ValueError,continuation.positions,'中国',[(0,1)])
        self.assertRaises(ValueError,continuation.positions,'中',[(0,2)])

    def test_projection_is_vocabulary_normalized(self):
        import torch
        z=torch.tensor([[[0.,0.,0.],[3.,2.,1.]]])
        a,b=continuation.take(torch,z,[2,1])
        self.assertAlmostEqual(a,-np.log(3),places=6)
        self.assertAlmostEqual(b,2.-np.log(np.exp([3.,2.,1.]).sum()),places=6)
        self.assertRaises(ValueError,continuation.take,torch,z,[0])

    def test_overlapping_tokens(self):
        data=salience.masks('2025年超过3万元',['超过3万元'],[(0,5),(5,8),(7,10)])
        self.assertTrue(data['date'][0])
        self.assertTrue(data['quantity'][1])
        self.assertTrue(data['qualification'][1])
        self.assertTrue(data['number'][2])

    def test_log_summaries(self):
        q=dict(id=7,text='消息',passages=['消息。'])
        x=dict(id=7,given=[-1.,-5.],empty=[-4.,-4.],offsets=[(0,1),(1,2)])
        a,row=salience.token_features(q,x)
        self.assertEqual(len(a),332)
        self.assertTrue(np.isfinite(a).all())
        self.assertEqual(row['difference'],1.)
        self.assertEqual(row['critical'],0)
        self.assertRaises(ValueError,salience.token_features,q,dict(x,id=1))

    def test_time_budget_applies_per_prompt(self):
        self.assertEqual(large.permitted(1.25),('direct','match'))
        self.assertEqual(large.permitted(1.251),('match',))
        self.assertEqual(large.permitted(2.51),())
        self.assertRaises(ValueError,large.permitted,float('nan'))

    def test_weight_names(self):
        d=streaming.mapping(['model.language_model.layers.3.mlp.up.weight','mtp.layers.2.weight',
                             'model.visual.blocks.3.weight','lm_head.weight'])
        self.assertEqual(set(d),{3})
        self.assertEqual(list(d[3]),['mlp.up.weight'])

    def test_token_equivalence(self):
        row=dict(id=1,match=dict(n=20,prompt='a'))
        large.match({1:row},{1:row},('match',))
        self.assertRaises(ValueError,large.match,{1:row},{1:dict(row,match=dict(n=20,prompt='b'))},('match',))

    def test_blocks_keep_order(self):
        xs=[dict(text=str(i),passages=['a'*1500]) for i in range(70)]
        parts=list(large.blocks(xs,('direct','match')))
        self.assertEqual([z for _,group in parts for z in group],xs)
        self.assertTrue(all(all(xs[i+j]==r for j,r in enumerate(group)) for i,group in parts))
        self.assertLessEqual(max(len(g) for _,g in parts),16)


class Numbers(unittest.TestCase):
    def setUp(self):
        self.head='统计年度2025年，增减均按同比。'
        self.q=self.head+'3月份，餐饮收入120亿元，同比下降2.3%。'
        self.prefix='表\n报告期 | 指标 | 金额（亿元） | 同比变化（%）\n'
        self.row='2025年3月当月 | 餐饮收入 | 120 | -2.3'
        self.page=self.prefix+self.row

    def verdict(self,q=None,r=None):
        return binding.check(q or self.q,[self.page if r is None else self.prefix+r])['verdict']

    def test_full_match(self):
        self.assertEqual(self.verdict(),'S')

    def test_scale_direction(self):
        for label in ('1200000万元','0.012万亿元','12000000000元'):
            self.assertEqual(self.verdict(self.q.replace('120亿元',label)),'S')
        self.assertEqual(self.verdict(self.q.replace('亿元','万元')),'R')
        self.assertEqual(self.verdict(self.q.replace('下降','增长')),'R')
        self.assertEqual(numeric.money(120,True),'0.012万亿元')

    def test_different_scope(self):
        for r in ['2024年3月当月','2025年1至3月累计','2025年3月累计','2025年13月当月']:
            self.assertEqual(self.verdict(r=self.row.replace('2025年3月当月',r)),'U')

    def test_unsupported_phrase_or_unit(self):
        for q in [self.q.replace('亿元','美元'),'正文',self.q.replace('下降','约下降')]:
            self.assertEqual(self.verdict(q),'U')
            self.assertFalse(binding.check(q,[self.page])['parsed'])

    def test_ambiguous_rows(self):
        self.assertEqual(self.verdict(r=self.row+'\n'+self.row),'S')
        self.assertEqual(self.verdict(r=self.row+'\n'+self.row.replace('120','121')),'U')

    def test_other_subject(self):
        self.assertEqual(self.verdict(r=self.row.replace('餐饮收入','商品零售额')),'U')

    def test_cumulative(self):
        t=self.q.replace('3月份','1—3月份')
        self.assertEqual(self.verdict(t),'U')
        self.assertEqual(self.verdict(t,self.row.replace('3月当月','1至3月累计')),'S')

    def test_missing_second_measure(self):
        t=self.q+'乡村消费品零售额130亿元，增长3%。'
        self.assertEqual(self.verdict(t),'U')
        self.assertEqual(self.verdict(t.replace('120','125')),'R')

    def test_structured_truth_respects_missing(self):
        row=dict(amount=12,metric='a',change='-2')
        obs=dict(year=2025,period='month',fields=[row])
        self.assertEqual(numeric.expected(obs,[]),'U')
        self.assertEqual(numeric.expected(obs,[(2024,'month',row)]),'U')
        self.assertEqual(numeric.expected(obs,[(2025,'month',row)]),'S')
        self.assertEqual(numeric.expected(obs,[(2025,'month',dict(row,change='2'))]),'R')
        self.assertRaises(ValueError,numeric.expected,obs,[(2025,'month',row)]*2)

    def test_withdrawn_and_equivalent_not_independent(self):
        def example(ok):
            return dict(cases={s:dict(truth='S',pred={'Y':('S' if s in ok else 'U')}) for s in numeric.KINDS})
        m=numbers.counts([example(['convert']),example(['original','convert','delete_true'])],'Y')
        self.assertEqual(m['stable'],1)
        self.assertEqual(m['all'],0)
        self.assertEqual(m['conditions']['convert']['correct'],2)
        self.assertEqual(m['conditions']['convert']['both'],1)


class Holdout(unittest.TestCase):
    def test_all_mixtures(self):
        self.assertEqual(len(kernel.grid(True)),1872)
        self.assertEqual(len(kernel.grid(False)),936)
        for big in (False,True):
            for title in kernel.titles(big):
                arms=kernel.runs(title,big)
                self.assertNotIn('tail',arms['no_tail'])
                self.assertNotIn('links',arms['no_links'])
                self.assertNotIn('N_lp',arms['no_joint'])
                self.assertNotIn('J_hidden',arms['no_joint'])
                for w in arms.values():
                    self.assertAlmostEqual(sum(w.values()),1.)

    def test_four_rejects_larger(self):
        self.assertRaises(ValueError,kernel.runs,'combined',False)

    def test_frozen_scaling(self):
        b={'x':np.array([[1.,2.],[2.,1.],[2.,0.]])}
        a={'x':np.array([[0.,2.],[1000.,-25.]])}
        v=kernel.parts(a,b)['x']
        z=heads.similarities(a,b,('x',))['x']
        np.testing.assert_allclose(v,z,atol=1.e-12)
        a['x'][1,1]=1.e8
        np.testing.assert_allclose(v[0],kernel.parts(a,b)['x'][0],atol=1.e-12)
        self.assertRaises(ValueError,kernel.parts,a,b,True)

    def test_positive_gram(self):
        rng=np.random.default_rng(4)
        g={k:rng.normal(size=(20,5)) for k in ('a','b')}
        a=kernel.combine(kernel.parts(g,g,True),dict(a=.4,b=.6))
        np.testing.assert_allclose(a,a.T)
        self.assertGreaterEqual(np.linalg.eigvalsh(a).min(),-1.e-10)

    def test_weighted_direction_and_unknown_mean(self):
        mat=np.eye(4)
        c=kernel.ridge(mat,['S','R','R','U'],1.)
        self.assertEqual(c['intercept'],[0.,.25])
        self.assertEqual(c['coefficients'][-1][0],0.)
        p=kernel.score(mat,c)/kernel.TICK
        self.assertAlmostEqual(p[0,0],.6)
        self.assertAlmostEqual(p[1,0],-3/7,places=6)
        self.assertAlmostEqual(p[-1,1],.625)
        self.assertRaises(ValueError,kernel.ridge,mat,['S','R','R','R'],1.)

    def test_boundary_is_open(self):
        r=dict(gap=3,center=6,neutral=45)
        a=np.array([[i*100000,u*100000] for i,u in [(3,20),(4,20),(9,0),(20,45),(15,0)]])
        self.assertEqual(kernel.predict(a,[1,1,1,1,0],r).tolist(),list('RUSUU'))
        r['gap']=0
        self.assertEqual(kernel.predict(np.array([[600000,0]]),[1],r)[0],'S')

    def test_wrong_units_rejected(self):
        self.assertRaises(ValueError,kernel.predict,np.array([[.5,0]]),[True],kernel.grid(False)[0])
        self.assertRaises(ValueError,kernel.without,dict(J=1.),'J')

    def test_relative_targets(self):
        b=dict(strict=40,missed=80,fp=26,extra_strict=50,extra_missed=90,correct=201)
        x=dict(strict=16,missed=23,fp=38,extra_strict=13,extra_missed=21,correct=332)
        cap=threshold.limits(200,b,b,x)
        self.assertEqual(cap['required']['fp'],26)
        self.assertEqual(cap['required']['missed'],23)
        self.assertEqual(cap['required']['correct'],333)
        self.assertEqual(cap['baseline']['strict'],20)

    def test_one_excess_does_not_average_away(self):
        ok=dict(strict=10,missed=12,fp=24,extra_strict=11,extra_missed=17,correct=345,unknown_kept=12)
        prior=dict(ok,correct=330,fp=33,strict=16,missed=21)
        baseline=dict(prior,correct=210)
        cap=threshold.limits(200,baseline,baseline,prior)
        p=dict(a=dict(limits=cap,reference=dict(X=prior)))
        a=threshold.rank(dict(a=ok),p,5)
        b=threshold.rank(dict(a=dict(ok,extra_strict=12,correct=373)),p,1)
        self.assertLess(a,b)
        self.assertEqual(a[:4],[0]*4)
        self.assertEqual(threshold.bp(1,200),50)

    def test_accuracy_floor_includes_both_controls(self):
        d=dict(strict=10,missed=12,fp=24,extra_strict=11,extra_missed=17,correct=330)
        cfg=threshold.limits(200,d,dict(d,correct=340),dict(d,correct=335))
        self.assertEqual(cfg['required']['correct'],360)

    def test_unknown_denominator(self):
        self.assertRaises(ValueError,threshold.bp,1,0)

    def test_hold_out_whole_sample(self):
        with self.assertRaises(ValueError):
            train.oof({},np.ones(4,dtype=bool),np.array(['S','U','R','R']),False)


class BlindAssessment(unittest.TestCase):
    def partitions(self):
        return [dict(id=i,pair=i//2,part='balanced') for i in range(400)]+[
            dict(id=i,pair=i,part='risk' if i<600 else 'unknown') for i in range(400,720)]

    def test_balanced_sampling_without_model_or_truth(self):
        rows=self.partitions()
        lookup={r['id']:r for r in rows}
        selected=blind.draw(rows,'late')
        self.assertEqual(len(selected),200)
        self.assertEqual(Counter(lookup[i]['part'] for i in selected),
                         dict(balanced=160,risk=20,unknown=20))
        self.assertEqual(len({i//2 for i in selected if i<400}),80)
        self.assertEqual(selected,blind.draw([dict(t,truth='U',score=.12) for t in rows],'late'))

    def test_reversed_and_mixed_views(self):
        ids=list(range(200))
        first=dict(blind.order('late','one',ids))
        second=dict(blind.order('late','two',ids))
        self.assertTrue(all({first[i],second[i]}==set('AC') for i in ids))
        both=list(blind.order('late','all',ids))
        self.assertEqual(len(both),220)
        self.assertEqual(sum(k=='J' for _,k in both),200)

    def test_quote_occurrences(self):
        page=dict(id=6,text='测试测试情况',passages=[])
        obs=blind.encode(page,'ask','6|?|.2:测试|检查第二次出现的位置')
        self.assertEqual(obs['citations'][0]['start'],2)
        self.assertRaises(ValueError,blind.encode,page,'ask','6|?|.3:测试|检查不存在的第三次')

    def test_citation_needed_for_date_only_gap(self):
        p=dict(id=1,text='2022年开始',passages=['开始了。'])
        for tag in 'SRTD':
            self.assertRaises(ValueError,blind.encode,p,'one',f'1|{tag}|-|无引文的意见')
        v=blind.encode(p,'one','1|T|1:开始|只缺具体年份')
        self.assertEqual(v['verdict'],'U')
        self.assertEqual(v['assume'],'S')
        self.assertRaises(ValueError,blind.encode,p,'one','1|S|1:结束|引文无法对齐')

    def test_multiple_citations_must_revalidate(self):
        p=dict(id=1,text='活动已开始',passages=['活动安排。','正式开始。'])
        row=blind.encode(p,'one','1|S|1:活动~2:开始|两处共同支持')
        quotes=row['citations']
        self.assertEqual(ledger.trace(quotes,p['passages'],p['passages']),2)
        self.assertRaises(ValueError,ledger.trace,quotes,['别的报道。','宣布结束。'],p['passages'])

    def test_keep_diagnostic_separate(self):
        expected=dict(S='S',R='R',T='U',D='U',A='U')
        rows=[dict(id=j,truth='S',pred=dict(joint={'Y':'R'}),
                   read=dict(J=dict(answer=v,tag=k))) for j,(k,v) in enumerate(expected.items())]
        stats=support.why(rows,'joint.Y','J')
        self.assertEqual(stats['refuted_with_basis'],1)
        self.assertEqual(stats['refuted_without_basis'],4)
        self.assertEqual(stats['unknown_alarm'],3)


class Endpoints(unittest.TestCase):
    def rows(self):
        rows=[]
        for part,y,n in [('balanced','S',200),('balanced','R',200),('risk','R',200),('unknown','U',120)]:
            for i in range(n):
                baseline='U' if i<60 else 'R' if i<110 else 'S'
                final=y if i>19 else 'S' if i<10 else 'U'
                rows.append(dict(id=len(rows)+1,pair=i+1 if part=='balanced' else 0,part=part,
                                 truth=y,pred=dict(literal=dict(D=baseline),aligned=dict(D=baseline,X=baseline),
                                                   joint=dict(Y=final))))
        return rows

    def test_false_support_is_subset_of_misses(self):
        rows=self.rows()
        v=metrics.metrics(rows,outcome.Y)
        self.assertEqual(v['strict'],10)
        self.assertEqual(v['missed'],20)
        self.assertEqual(v['extra_strict'],10)
        self.assertEqual(v['extra_missed'],20)
        self.assertEqual(v['correct'],370)
        self.assertEqual(v['n'],400)
        self.assertEqual(v['fp'],0)

    def test_paired_gain_counter(self):
        rows=self.rows()
        stats=outcome.compare(rows,outcome.X,outcome.Y)
        self.assertEqual(stats['delta']['delta'],stats['changes']['net'])
        self.assertEqual(stats['risks']['missed']['after'],20)
        self.assertTrue(stats['checks']['gain'])
        self.assertEqual(stats['risks']['strict']['added'],10)
        self.assertEqual(stats['risks']['strict']['removed'],90)

    def test_equal_counts_are_not_proof(self):
        rows=self.rows()
        v=outcome.compare(rows,outcome.Y,outcome.Y)
        self.assertTrue(v['checks']['nonincrease'])
        self.assertFalse(v['confidence']['nonincrease'])
        self.assertFalse(v['passed'])

    def test_duplicate_id_or_missing_risk_not_accepted(self):
        rows=self.rows()
        self.assertRaises(ValueError,metrics.acceptance,rows[:-1],outcome.Y)
        rows[-1]['id']=rows[0]['id']
        self.assertRaises(ValueError,metrics.acceptance,rows,outcome.Y)

    def test_empty_logprob_and_weighting(self):
        self.assertEqual(outcome.continuation([]),dict(items=0))
        test=[dict(qa=dict(n=n,given=z,empty=-2.,difference=z+2.,critical=0))
              for n,z in [(10,-2.),(30,-4.)]]
        stats=outcome.continuation(test)
        self.assertEqual(stats['given']['by_statement'],-3.)
        self.assertEqual(stats['given']['by_token'],-3.5)

    def test_trace_moves_count_losses(self):
        xs=[dict(id=i,a=i<2,b=i>0) for i in range(4)]
        self.assertEqual(outcome.changed(xs,lambda r:r['a'],lambda r:r['b']),
                        dict(n=4,before=2,after=3,gained=2,lost=1,net=1))


class Interventions(unittest.TestCase):
    def setUp(self):
        self.src='去年的展会接待了一万名来宾，此次略有增加。志愿者为活动做了长期准备。实验区已经完成消防验收。'
        record=material.widen(self.src,dict(doc=4,start=0,end=len(self.src),text=self.src))
        self.row={'A':[dict(text='另一个展会')],'C':[record]}
        self.doc=dict(passages=['另一个展会',self.src])
        self.item=dict(citations=[dict(section=1,start=8,end=12,quote=self.src[8:12])])

    def test_sham_excludes_the_same_quote(self):
        pool=withdraw.options(self.row,self.doc,self.item,{4:self.src})
        pair,tag=withdraw.choose(pool)
        self.assertEqual(tag,'paired')
        self.assertEqual(pair['keyed']['part'],pair['placebo']['part'])
        q=self.item['citations'][0]['quote']
        target=withdraw.cut([self.src],pair['keyed'])[0]
        other=withdraw.cut([self.src],pair['placebo'])[0]
        self.assertNotIn(q,target)
        self.assertIn(q,other)
        self.assertIn(withdraw.MARK,target)
        self.assertIn(withdraw.MARK,other)
        self.assertRaises(ValueError,withdraw.cut,['替换正文'+self.src],pair['keyed'])

    def test_repeated_fact_not_treated_as_new(self):
        self.row['A'][0]['text']=self.src
        opts=withdraw.options(self.row,self.doc,self.item,{4:self.src})
        self.assertEqual(withdraw.choose(opts),(None,'no_keyed_sentence'))

    def test_unmatched_lengths(self):
        pair=[dict(target=True,size=30),dict(target=False,size=12)]
        self.assertEqual(withdraw.choose(pair),(None,'no_comparable_sentence'))

    def test_clipped_initial_span_is_skipped(self):
        cuts=list(withdraw.sentences(self.src,2,len(self.src)))
        self.assertTrue(cuts and all(a>2 for a,b in cuts))

    def test_response_requires_original_agreement(self):
        a=dict(direction='U',prediction='U')
        b=dict(direction='S',prediction='S')
        row=dict(judgment='S',estimate='S',same=True,sizes=[13,14],keyed=a,placebo=b)
        out=response.summarize([row,dict(row,estimate='R'),dict(row,placebo=a)])
        self.assertEqual(out['n'],3)
        self.assertEqual(out['changed'],2)
        self.assertEqual(out['agreed'],1)
        self.assertEqual(out['both'],1)

    def test_opposite_is_not_pausing(self):
        a=dict(direction='U',prediction='R')
        b=dict(direction='S',prediction='S')
        r=dict(judgment='S',estimate='S',same=False,sizes=[17,14],keyed=a,placebo=b)
        out=response.summarize([r])
        self.assertEqual(out['both'],0)
        self.assertEqual(out['keyed']['within']['opposite'],1)

    def test_different_forms_blocks(self):
        items={i:dict(text='演示',sources=['这是一份演示材料。']) for i in range(12)}
        a,_=review.questionnaire(items,'A',0)
        b,_=review.questionnaire(items,'B',0)
        other,_=review.questionnaire(items,'A',1)
        self.assertEqual(len({a['form'],b['form'],other['form']}),3)
        result=dict(form=a['form'],schema=a['schema'],role=a['role'],process='solo',answers=[
            dict(card=row['card'],reason='没有足够资料',quote=None,verdict='U') for row in a['items']])
        self.assertEqual(len(review.validate(a,result)),12)
        self.assertRaises(ValueError,review.validate,b,result)
        self.assertRaises(ValueError,review.validate,other,result)

    def test_private_columns_forbidden(self):
        bad={1:dict(text='问题',sources=['测试'],truth='S')}
        self.assertRaises(ValueError,review.questionnaire,bad,'A',0)


class WeightTransport(unittest.TestCase):
    @staticmethod
    def shard(values,payload):
        from io import BytesIO
        import json
        head=json.dumps(values).encode()
        return BytesIO(len(head).to_bytes(8,'little')+head+payload)

    def test_offset_and_numeric_types(self):
        fp=self.shard(dict(a=dict(shape=[2,3],data_offsets=[0,12],dtype='BF16'),
                      b=dict(shape=[1],data_offsets=[12,16],dtype='F32')),bytes(range(16)))
        table=paged.header(fp)
        self.assertEqual(table['a'][2:],((2,3),'BF16'))
        self.assertEqual(table['b'][1]-table['a'][1],12)
        fp.seek(table['b'][1])
        self.assertEqual(fp.read(),bytes(range(12,16)))

    def test_shard_refuses_gap_short_tail_and_extra_bytes(self):
        for a,b,n in [(2,6,6),(0,4,3),(0,4,5),(0,5,5)]:
            with self.subTest((a,b,n)),self.assertRaises(ValueError):
                paged.header(self.shard(dict(a=dict(shape=[2],data_offsets=[a,b],dtype='BF16')),bytes(n)))

    def test_detect_zero_size_and_unbounded_headers(self):
        from io import BytesIO
        for v in (0,100000000):
            with self.assertRaises(ValueError):
                paged.header(BytesIO(v.to_bytes(8,'little')+b'{}'))


class AnonymousReplay(unittest.TestCase):
    def test_signed_threshold_including_exact_endpoints(self):
        rule=dict(neutral=45,center=-3,gap=3)
        v=np.array([[-600000,0],[-599999,0],[-1,0],[0,0],[0,4500000],[0,4499999],[10000,0]])
        active=[True]*6+[False]
        a=crosscheck.mask(active,v,**rule)
        self.assertEqual(a.tolist(),list('RUUSUSU'))
        self.assertEqual(a.tolist(),kernel.predict(v,active,rule).tolist())
        rule['gap']=0
        v[1,0]=-300000
        self.assertEqual(crosscheck.mask(active,v,**rule)[1],'S')

    def test_recompute_three_reference_sets(self):
        rng=np.random.default_rng(42)
        ref={}
        rows={}
        for name,n in crosscheck.SPLITS.items():
            tags=np.array(['S','R','extra']*n+['U']*100)
            samples=[crosscheck.counts(tags,rng.choice(list('SRUI'),len(tags))) for _ in range(4)]
            parent=dict(zip('ALX',samples[:3]))
            limit=crosscheck.bounds(n,parent)
            self.assertEqual(limit,threshold.limits(n,*samples[:3]))
            ref[name]=dict(limits=limit,reference=parent)
            rows[name]=samples[3]
        self.assertEqual(threshold.rank(rows,ref,7),crosscheck.loss(rows,ref,7))

    def test_direct_sums_and_replay_damage(self):
        rows=Endpoints().rows()
        result=metrics.acceptance(rows,outcome.Y)
        self.assertTrue(crosscheck.gate(rows,outcome.Y,result))
        result['comparators']['aligned.D']['risks']['missed']['added']+=1
        self.assertRaisesRegex(ValueError,'risk counts',crosscheck.gate,rows,outcome.Y,result)

    def test_strong_requirement_includes_bounds(self):
        rows=Endpoints().rows()
        report=outcome.compare(rows,outcome.X,outcome.Y)
        self.assertTrue(crosscheck.compare(rows,outcome.X,outcome.Y,report,True))
        unchanged=outcome.compare(rows,outcome.Y,outcome.Y)
        self.assertFalse(crosscheck.compare(rows,outcome.Y,outcome.Y,unchanged,True))

    def test_no_writer_actions_in_verification(self):
        from repair_study.verify import private
        todo=sum(private().values(),[])
        self.assertEqual(len(todo),len(set(todo)))
        for op in todo:
            self.assertFalse({'create','score','fetch','close_write','large'} & set(op.split()[1:]))
            self.assertTrue(set(op.split()[1:]) & {'check','verify','private'})


class FocusPositions(unittest.TestCase):
    def test_marked_by_overlapping_phrases(self):
        q='某校于2026年上课'
        points=[dict(quote=q[i:j],section=0,start=i,end=j) for i,j in ((0,2),(1,3),(3,8))]
        ix,t=focus.locations(q,points,[(i,i+1) for i in range(len(q))])
        self.assertEqual((ix,t['chars'],t['manual'],t['anchors']),(set(range(8)),8,8,3))
        self.assertGreaterEqual(t['complete'],1)
        self.assertGreaterEqual(t['missed'],1)
        points[0]['start']=1
        self.assertRaisesRegex(ValueError,'key point',focus.locations,q,points,[(0,1)])

    def test_exact_never_splices_across_sources(self):
        phrases=[{'quote':'首月'},{'quote':'前两个月'}]
        self.assertEqual(focus.exact(phrases,['首','月及前两个月']),{1})

    def contrast(self):
        def vec(last,v,visible):
            return dict(tokens=[12,34,last],offsets=[[0,1],[1,2],[2,3]],contexts=[0,visible],
                        given=[-.5,-.4,v],empty=[-.3,-.5,-1.])
        return dict(original=vec(5,-.1,1),magnitude=vec(6,-3.,1),delete_true=vec(5,-1.,2),
                    delete_false=vec(6,-1.5,2))

    def test_change_of_preference(self):
        s=focus.contrast(self.contrast())
        self.assertEqual(s['empty']['point'],0.)
        self.assertEqual(s['full']['point'],2.9)
        self.assertEqual(s['effect'],dict(point=2.4,total=2.4))
        self.assertEqual(s['full']['drift'],0.)

    def test_corrupted_intervention_rejected(self):
        v=self.contrast()
        v['delete_true']['tokens'][-1]=3
        self.assertRaisesRegex(ValueError,'claim',focus.contrast,v)
        v=self.contrast()
        v['delete_false']['contexts'][1]=3
        self.assertRaisesRegex(ValueError,'materials',focus.contrast,v)

    def test_four_cells_stricter_than_first_pair(self):
        items=[dict(cases={k:dict(pred=dict(Y=y)) for k,y in zip(focus.CELLS,m)})
               for m in ('SRUU','SRUR','RSSU','SSUU')]
        hold=focus.quadruples(items)['Y']
        self.assertEqual([hold[k] for k in ('full','removed','both')],[2,2,1])

    def test_month_level_not_independent_rows(self):
        values=[]
        for j in range(19):
            for i in range(6):
                x=self.contrast()
                x['original']['given'][2]=-5. if i>0 else -.1
                values.append(dict(release=j,**focus.contrast(x)))
        z=focus.pattern(values)['logprob']['effect']['point']
        self.assertEqual([z['months']['down'],z['clauses']['down']],[19,95])


class CompleteReview(unittest.TestCase):
    def new_rows(self):
        data=Endpoints().rows()
        for t in data:
            if not t['pair']:
                t['pair']=t['id']
        return data

    def test_main_complement_with_pair_level_assignment(self):
        for name in ('early','late'):
            data=self.new_rows()
            p=complete.select(data,name,'first')
            q=complete.select(data,name,'second')
            self.assertEqual((len(p),len(q)),(240,264))
            seen=blind.draw(data,name)
            a={i:s for i,s,_ in p}
            b={i:s for i,s,t in q if not t}
            self.assertEqual(a.keys(),b.keys())
            self.assertTrue(set(a).isdisjoint(seen))
            self.assertEqual(Counter(a.values()),dict(A=120,J=120))
            self.assertTrue(all(a[i]!=b[i] and a[i]==a[i+200] for i in a if i<=200))
            self.assertEqual(Counter(s for i,s,t in q if t and s==a[i]),dict(A=12,J=12))
            self.assertEqual(p,complete.select([dict(r,truth='R',pred={}) for r in data],name,'first'))

    @staticmethod
    def note(tag,s,step):
        v=tag if tag in 'SR' else 'U'
        return dict(side=s,round=step,answer=v,tag=tag,assumed={'T':'S','D':'R'}.get(tag,v),
                    quotes=int(tag in 'SRTD'),masked=False)

    def simulate(self):
        src=self.new_rows()
        by={r['id']:r for r in src}
        more={}
        for step in complete.STEPS:
            for i,s,duplicate in complete.select(src,'late',step):
                notes=more.setdefault(i,{})
                tag='SRATDENVPC'[(i+int(s=='A')+int(duplicate))%10]
                notes['repeat' if duplicate else s]=self.note(tag,s,step)
        for i,r in by.items():
            r['pred']['original']=dict(Y='SRUI'[i%4])
            r['read']=None if i in more else dict(A=self.note('D','A','two'),J=self.note('R','J','all'))
        additional=[dict(id=i,read=obs) for i,obs in more.items()]
        old,new=allrows.merge(src,additional)
        report=dict(additional=additional,original=allrows.compare(old),supplement=allrows.compare(new),
            full=allrows.compare(new+old),order=allrows.order(new),
            observations=dict(n=504,citations=sum(v['quotes'] for m in more.values() for v in m.values()),
                              masked=0))
        return src,report

    def test_recount_and_reject_forged_score(self):
        rows,report=self.simulate()
        self.assertEqual(census_check.verify(rows,report),400)
        table=report['full']['models']['joint.Y']
        self.assertEqual(sum(r['correct'] for r in table['basis'].values()),370)
        self.assertEqual(sum(table['mistakes']['missed'].values()),20)
        table['basis']['grounded']['missed']+=1
        self.assertRaises(ValueError,census_check.verify,rows,report)

    def test_different_supplements_cannot_revise_original(self):
        rows,report=self.simulate()
        inserted=report['additional']
        inserted[0]['id']=next(r['id'] for r in rows if r['read'] and r['part']=='balanced')
        self.assertRaises(ValueError,allrows.merge,rows,inserted)
        self.assertRaises(ValueError,census_check.verify,rows,report)

    def test_repeated_readings_are_not_votes(self):
        rows,report=self.simulate()
        old,new=allrows.merge(rows,report['additional'])
        self.assertEqual(len(old)+len(new),400)
        self.assertEqual(report['full']['pairs'],200)
        row=next(r for r in new if 'repeat' in r['read'])
        row['read']['repeat']['answer']='I'
        self.assertEqual(allrows.compare(old+new),report['full'])
        self.assertRaises(ValueError,census_check.verify,rows,report)

    def test_unsupported_refutations_and_supports_have_different_costs(self):
        group=[dict(truth=y,pred=dict(joint=dict(Y=p)),read=dict(J=self.note(t,'J','all')))
               for y,p,t in [('R','R','N'),('S','R','N'),('S','S','E'),('R','S','E'),('R','R','R')]]
        v=allrows.decompose(group,'joint.Y','J')
        self.assertEqual([v['pauses'][s]['correct'] for s in ['R','S','SR']],[2,2,1])
        self.assertEqual([v['pauses'][s]['missed'] for s in ['R','S','SR']],[2,1,2])
        self.assertEqual([v['pauses'][s]['strict'] for s in ['R','S','SR']],[1,0,0])
        self.assertEqual([v['pauses'][s]['fp'] for s in ['R','S','SR']],[0,1,0])

    def test_only_missing_time_is_relaxed(self):
        rows=[dict(truth='R',read={'J':self.note(k,'J','first')}) for k in 'R'*160+'D'*15+'E'*25]
        a=allrows.scenario(rows,'J')
        self.assertEqual(a['answer']['required'],170)
        self.assertEqual(a['answer']['unsupported_to_recover'],10)
        self.assertEqual(a['assumed']['remaining_allowance'],5)
        self.assertEqual(a['assumed']['missed'],25)

    def test_counts_do_not_erase_offsetting_errors(self):
        data=[]
        for a,b in zip('RSUR','RRRS'):
            data.append(dict(truth='R',pred=dict(aligned=dict(X=a),joint=dict(Y=b)),
                             read=dict(A=self.note('N','A','one'),J=self.note('R','J','all'))))
        tab=allrows.paired(data,'aligned.X')['R']['cells']['gained']
        self.assertEqual([tab[k] for k in ['n','fixed','already_correct','broken','still_wrong']],[4,2,1,1,0])


class ReserveAudit(unittest.TestCase):
    def simulate(self):
        rows,report=CompleteReview().simulate()
        note=CompleteReview.note
        src={r['id']:r for r in rows}
        more={}
        controls=[]
        for step in ('left','right'):
            for i,s,dupe in reserve.select(rows,'late',step):
                r=src[i]
                tag='SRATDENVPC'[(i+int(s=='J'))%10]
                rec=note(tag,s,step)
                if dupe:
                    controls.append(dict(id=i,note=rec))
                else:
                    more.setdefault(i,{})[s]=rec
                    r['read']=None
        for r in rows:
            r['pred']['joint']['D']='RSUI'[r['id']%4]
        _,base=allrows.merge(rows,report['additional'])
        extra=[dict(id=i,read=v) for i,v in more.items()]
        out=reserve_stats.summarize(rows,extra,controls,base)
        return rows,report,out

    def test_blind_schedule_balanced_and_repeat_disjoint(self):
        rows=CompleteReview().new_rows()
        for n in ('late','early'):
            orig=set(blind.draw(rows,n))
            a,b=(reserve.select(rows,n,k) for k in reserve.STEPS)
            self.assertTrue(orig.isdisjoint(i for i,s,t in a+b))
            self.assertEqual([len(a),len(b)],[312]*2)
            self.assertEqual(len({i for i,s,t in a+b if t}),64)
            self.assertEqual(len({i for i,s,t in a+b if not t}),280)
            self.assertEqual(a,reserve.select([dict(r,truth='U',pred={}) for r in rows],n,'left'))
            self.assertEqual({i:s for i,s,t in a if not t},
                             {i:('J' if s=='A' else 'A') for i,s,t in b if not t})

    def test_independent_recount(self):
        rows,main,out=self.simulate()
        self.assertEqual(census_check.verify_reserve(rows,main,out),320)
        self.assertEqual(out['risk']['full']['scenarios']['J']['answer']['required'],170)
        self.assertEqual(out['unknown']['full']['n'],120)
        self.assertEqual(out['observations']['n'],624)
        a=out['risk']['full']['changes']['aligned.X']['total']
        self.assertEqual(a['missed']['retained']+a['missed']['added'],20)
        self.assertEqual(a['strict']['retained']+a['strict']['added'],10)

    def test_repeat_cannot_change_primary_result(self):
        rows,main,out=self.simulate()
        self.assertEqual(sum(r['note']['side']=='J' for r in out['controls']),32)
        r=out['controls'][0]
        r['id']=out['additional'][1]['id']
        self.assertRaises(ValueError,census_check.verify_reserve,rows,main,out)
        self.assertRaises(ValueError,reserve_stats.repeats,allrows.merge(rows,main['additional'])[1],out['controls'])

    def test_reserve_never_mixed_into_main(self):
        rows,main,out=self.simulate()
        t=out['additional'][9]
        t['id']=main['additional'][0]['id']
        self.assertRaises(ValueError,census_check.verify_reserve,rows,main,out)
        self.assertRaises(ValueError,reserve_stats.summarize,rows,out['additional'],out['controls'],[])

    def test_risk_churn_not_collapsed(self):
        rows,main,out=self.simulate()
        d=out['risk']['full']['changes']['original.Y']['total']['missed']
        d['added']+=1
        d['removed']+=1
        self.assertRaises(ValueError,census_check.verify_reserve,rows,main,out)

    def test_invalid_unknown_does_not_count_as_abstention(self):
        rows,main,out=self.simulate()
        unknown=out['unknown']['full']['predictions']['joint.D']
        self.assertEqual(unknown['all']['I'],30)
        self.assertEqual(unknown['all']['U'],30)
        self.assertEqual(unknown['direction_when_unclear']+unknown['contrary_direction']+
                         unknown['supported_direction'],60)
        unknown['unclear_kept']+=1
        self.assertRaises(ValueError,census_check.verify_reserve,rows,main,out)

    def test_paired_refutation_movements(self):
        recs=[]
        for a,b,x,y in [('A','R','R','R'),('E','R','S','R'),('D','R','R','U'),('R','E','U','S')]:
            recs.append(dict(truth='R',part='risk',read=dict(A=CompleteReview.note(a,'A','left'),
                        J=CompleteReview.note(b,'J','right')),pred=dict(aligned=dict(X=x),joint=dict(Y=y),
                        original=dict(Y=x))))
        v=reserve_stats.risk(recs)['changes']['aligned.X']
        self.assertEqual(v['total']['missed'],dict(retained=1,removed=1,added=1,neither=1))
        self.assertEqual(v['total']['strict'],dict(retained=0,removed=1,added=1,neither=2))
        self.assertEqual([v['against']['gained'][k] for k in ['n','already_correct','fixed','broken']],[3,1,1,1])


class NumericSwap(unittest.TestCase):
    def sample(self):
        q='3月份，社会消费品零售总额67亿元，同比下降9.8%。其中，除汽车以外的消费品零售额59亿元，增长3.5%。'
        r=dict(quote=q,values=[dict(amount=67,change='-9.8',metric='total'),
            dict(amount=59,change='3.5',metric='excluding')],section=0,period='month',
            ranges=dict(first=[q.index('67'),q.index('67')+2],g1=[q.index('9.8'),q.index('9.8')+3]))
        page=dict(year=2026,month=3)
        texts=[]
        for y in (2026,2025):
            data=[]
            for scope in ('total','month'):
                for i,s in enumerate(('total','excluding')):
                    data.append(swap.rowkey(y,3,scope,s)+('67 | -9.8' if not i else '59 | 3.5'))
            texts.append('表格\n报告期 | 指标 | 金额（亿元） | 同比变化（%）\n'+'\n'.join(data))
        return r,page,texts

    def test_scale_crosses_digit_boundary(self):
        r,page,docs=self.sample()
        qs,values=swap.question(r,page)
        self.assertEqual(values,['-9.8','-10.2'])
        self.assertTrue(qs[1].endswith('下降10.2%。'))
        self.assertTrue(all('其中' not in v and '67亿元' in v for v in qs))

    def test_same_digits_require_different_results(self):
        r,page,docs=self.sample()
        qs,values=swap.question(r,page)
        locations=swap.positions(docs,2026,3,r)
        for axis in swap.AXES:
            items,precede=swap.arm(qs,docs,locations,axis,values)
            self.assertEqual(precede,axis!='period')
            a,b,c,d=list(items.values())
            self.assertEqual(a['passages'],b['passages'])
            self.assertEqual(a['text'],c['text'])
            self.assertEqual(Counter(''.join(a['passages'])),Counter(''.join(d['passages'])))
            self.assertEqual(''.join(binding.check(p['text'],p['passages'])['verdict']
                                     for p in items.values()),'SRRS')

    def test_no_change_to_heading_or_single_cell(self):
        r,page,docs=self.sample()
        self.assertRaises(ValueError,swap.exchange,docs,(0,1),(0,4),['1','2'])
        self.assertRaises(ValueError,swap.exchange,docs,(0,4),(0,4),['1','2'])
        self.assertRaises(ValueError,swap.exchange,docs,(0,4),(1,4),['1','1'])
        self.assertRaises(ValueError,swap.positions,[docs[0]]*2,2026,3,r)

    def test_four_way_test_excludes_one_sided_success(self):
        rows=[dict(pred=dict(Y=x)) for x in ('SRRS','SRUU','SSRR','RSSR','SRII','SRRS','SRSR')]
        t=switchback.report(rows,'Y')
        self.assertEqual([t[k] for k in ('all','first','second','invalid','paused')],[2,5,2,2,2])
        self.assertEqual(t['original'],dict(right=3,wrong=1,other=2,same=1))
        self.assertEqual(t['changed'],dict(right=2,wrong=2,other=2,same=1))

    def test_neutral_logprob_is_not_correct(self):
        v=switchback.probability([dict(log=s,drift=0.) for s in [(0.,-.5),(1.,0.),(1.,-1.)]])
        self.assertEqual(v['both'],1)
        self.assertEqual(v['difference']['up'],3)
        self.assertEqual(v['second']['down'],2)

    def test_missing_month_or_duplicate_month(self):
        entries=[dict(release='2026-01',axes=dict(year={})) for _ in range(114)]
        self.assertRaises(ValueError,switchback.summarize,entries,'year')


class SimulatedLedger(unittest.TestCase):
    def test_replay_preserves_paired_denominator(self):
        cases=[]
        vals=[]
        for i in range(114):
            index=dict(id=i+1,release='synthetic-'+str(i//6),period='month',section=i%3)
            cases.append(index)
            axis={}
            for j,name in enumerate(swap.AXES):
                state=('SRRS','SRUU','RRSS','SRSR','RRSR','SSSS')[(i+j)%6]
                axis[name]=dict(log=[-1.2+i/8,1+j/3],before=bool((i+j)%2),drift=0.,
                    pred={k:state for k in ('D','X','Y','table','four_direct','four_match')})
            vals.append(dict(**index,axes=axis))
        data=dict(items=vals,summary={k:switchback.summarize(vals,k) for k in swap.AXES})
        crosscheck.check_swaps(cases,data)
        data['summary']['entity']['before']['methods']['Y']['all']+=1
        with self.assertRaises((AssertionError,ValueError)):
            crosscheck.check_swaps(cases,data)


class CorrectionBounds(unittest.TestCase):
    def test_merged_cost_does_not_add_strict_to_all_misses(self):
        e=dict(fp=4,strict=5,missed=3,extra_strict=2,extra_missed=7,correct=2)
        self.assertEqual(gaps.minima(e),dict(main=9,main_false=5,extra_false=7))
        self.assertEqual(gaps.minima(dict(e,correct=11))['main'],11)

    def test_minima_match_bruteforce_when_possible(self):
        from itertools import product
        actions=[dict(fp=a,strict=b,missed=b+c,correct=a+b+c+d)
                 for a,b,c,d in product(range(3),repeat=4)]
        for t,f,m,n in product(range(3),range(3),range(5),range(9)):
            e=dict(fp=t,strict=f,missed=m,extra_strict=0,extra_missed=0,correct=n)
            cost=min(r['correct'] for r in actions if all(r[k]>=e[k] for k in r))
            self.assertEqual(cost,gaps.minima(e)['main'])

    def test_relative_threshold_can_be_impossible(self):
        ref=dict(fp=30,strict=20,missed=28,extra_strict=15,extra_missed=21,correct=306)
        controls={outcome.D:ref,outcome.L:ref}
        self.assertEqual(gaps.target(controls)['correct'],326)
        controls[outcome.X]=dict(ref,correct=349,fp=0,strict=4)
        t=gaps.target(controls)
        self.assertEqual([t[k] for k in ('correct','fp','strict')],[350,-1,4])

    def test_grounded_and_retained_credit_separate(self):
        r=dict(part='risk',truth='R',pred=dict(joint=dict(Y='R')),read={
            'A':CompleteReview.note('V','A','one'),'J':CompleteReview.note('D','J','two')})
        self.assertEqual(gaps.endpoints(r,'readable'),('R','R'))
        self.assertEqual(gaps.endpoints(r,'evidence_J'),('U','R'))
        self.assertEqual(gaps.endpoints(r,'assume_J'),('R','R'))
        r['pred']['joint']['Y']='S'
        self.assertEqual(gaps.endpoints(r,'gained'),('S','S'))
        self.assertEqual(gaps.endpoints(r,'relaxed'),('S','R'))

    def test_distinct_discordant_pairs(self):
        self.assertIsNone(crosscheck.min_risk(set(),set(range(8))))
        self.assertEqual(crosscheck.min_risk(set(),set(range(9))),0)
        for a,b in [(range(5,29),range(14)),(range(10),range(25)),(range(4),range(7))]:
            self.assertEqual(crosscheck.min_risk(set(a),set(b)),metrics.minimum(200,set(b),set(a)))

    def test_release_excludes_raw_text_and_unexpected_urls(self):
        integrity.public_strings(dict(domain='科学',pred={'X':'R'},title='balanced'),'foo')
        for doc in [dict(quote='x'),dict(title='https://invalid.invalid'),dict(meta='私有引文'),
                    dict(hidden_f32='ABC'),dict(mask='test@invalid.invalid'),dict(val=float('nan'))]:
            self.assertRaises(ValueError,integrity.public_strings,doc,'bar')
        self.assertRaises(ValueError,integrity.loads,'{"first":0,"first":1}')

    def test_wrong_chronology(self):
        x={'time':'2026-12-23T08:30:00+00:00'}
        y={'time':'2026-12-23T09:30:00+00:00'}
        receipts.before(x,y)
        self.assertRaises(ValueError,receipts.before,y,x)


class DesignatedExcerpt(unittest.TestCase):
    def cases(self):
        rows,c,r=ReserveAudit().simulate()
        joined=gaps.join(rows,c,r)
        entries=[]
        for row,x in zip(rows,joined,strict=True):
            j=x['id']
            k='SRANTDEVPC'[j%10]
            x['hits']=row['hits']=dict(J=dict(document=j%3==0,all=j%6==0))
            v=CompleteReview.note(k,'A','one')
            plain={f:v[f] for f in ['tag','answer','assumed','quotes','masked']}
            entry=dict(id=j,literal=j%6==0,H=plain)
            if j%20==0:
                entry['repeat']=plain.copy()
            entries.append(entry)
        return rows,joined,c,r,entries

    def test_repeats_are_balanced_and_cannot_vote(self):
        p={g:[g+str(i) for i in range(720)] for g in ('early','late')}
        v=reference.schedule(p)
        self.assertEqual(Counter(x['group'] for x in v if x['repeat']),{'early':36,'late':36})
        self.assertEqual(len({x['uid'] for x in v if not x['repeat']}),1440)
        self.assertEqual(v,reference.schedule({g:list(reversed(x)) for g,x in p.items()}))
        self.assertRaises(ValueError,reference.schedule,dict(early=p['early'],late=p['early']))

    def test_coverage_ledger_and_excerpt_conflicts(self):
        rows,joined,c,r,entries=self.cases()
        output=reference_stats.audit(joined,entries)
        self.assertEqual(census_check.verify_specified(rows,c,r,output),720)
        self.assertEqual(output['repeat']['n'],36)
        self.assertEqual(output['ceiling']['answer']['main'],sum(
              x['truth'] in (x['read']['J']['answer'],entries[x['id']-1]['H']['answer']) for x in joined if x['part']=='balanced'))
        bad=next(z for z in entries if z['literal'])
        bad['literal']=False
        self.assertRaises(ValueError,reference_stats.audit,joined,entries)
        self.assertRaises(ValueError,census_check.verify_specified,rows,c,r,output)

    def test_only_initial_samples_have_independent_c_readings(self):
        rows,joined,c,r,entries=self.cases()
        result=dashboard.add_readings(rows,c['additional'],r['additional'],entries)
        self.assertEqual(len(result),720)
        self.assertTrue(all('H' in t['read'] and 'A' in t['read'] and 'J' in t['read'] for t in result))
        self.assertRaises(ValueError,dashboard.add_readings,rows,c['additional']+c['additional'],r['additional'],entries)

    def test_seal_before_reference_processing(self):
        with patch.object(reference.predict,'barrier',side_effect=ValueError('not sealed')):
            with self.assertRaisesRegex(ValueError,'not sealed'):
                reference.plan(True)


class PublicReportFixture(unittest.TestCase):
    def sample(self):
        rows=Endpoints().rows()
        for v in rows:
            if not v['pair']:
                v['pair']=v['id']
        draw=blind.draw(rows,'late')
        for r in rows:
            i=r['id']
            if r['part']!='balanced':
                r['pair']=0
            a=r['pred']
            a['expanded']=dict(X='R',D='U')
            a['original']=dict(Y='R')
            a['supplement']=dict(Y='S')
            a['nine']=dict(direct='S',match='R')
            a['joint'].update(D='S',direct='R',match='S')
            for label in kernel.runs('combined',True):
                a['joint'].setdefault(label,'SRU'[i%3])
            r['read']=None
            if i in draw:
                t=r['read']={'Q':dict(anchors=1,masked=False)}
                for j,s in enumerate('ACJ'):
                    t[s]=CompleteReview.note('STARTDEVPC'[(i+j)%10],s,('one','two','all')[j])
                if i in draw[:20]:
                    t['repeat']=dict(t['A'],round='all')
                a['evidence']={k:t[k]['answer'] for k in 'ACJ'}
            r.update(domain='社会',year=2023,availability=True,
                 tags={k:bool(i%2) for k in ledger.TAGS},
                 flags={k:False for k in ('reference_reused','overlap','same_two','added_date','identical_c','known_page')},
                 rank=dict(candidate=True,wide=True,learned=i%3),
                 hits={k:dict(document=bool(i%2),thirty=False,majority=False,all=False)
                       for k in ('A','C','L','selected','J')},
                 surface={k:dict(length=200,hint=False,copy=False,many_dates=False,converted=False,state='na')
                          for k in 'ACJ'},reuse={k:dict(train_span=False) for k in 'ACJ'},
                 qa=dict(n=2,critical=1,empty=-2.0,given=-1.4,difference=.6))
        return rows

    def test_full_blind_summary_and_paired_controls(self):
        records=self.sample()
        d=outcome.report(records)
        audit=support.audit(records)
        self.assertIn('Y 完整版',effects.method_table(d))
        self.assertIn('X 原材料 → Y 完整版',effects.paired_table(d))
        self.assertIn('合读未见整句照录',effects.slice_table(d))
        integrity.public_strings(records,'demo')
        integrity.public_strings(d,'demo')
        integrity.public_strings(audit,'demo')
        crosscheck.statistics(records,d)
        self.assertEqual(crosscheck.readings(records,audit),200)
        d['joint_control']['missed']['added']+=1
        self.assertRaises(ValueError,crosscheck.statistics,records,d)

    def test_bound_replay(self):
        rows,m,r=ReserveAudit().simulate()
        result=gaps.study(rows,m,r)
        crosscheck.verify_gaps(rows,m,r,result)
        result['gained']['both']['short']['fp']+=1
        self.assertRaises(ValueError,crosscheck.verify_gaps,rows,m,r,result)


class LabelPositions(unittest.TestCase):
    def test_forced_candidate_and_unconstrained_agreement(self):
        ids=dict(TRUE=1,FALSE=2,UNKNOWN=3)
        raw=dict(lp=dict(TRUE=-3.,FALSE=-4.,UNKNOWN=-1.),top_id=3,top_lp=-1.)
        status,tie,mass=receipts.top_state(raw,ids,'U')
        self.assertEqual((status,tie),('identical',False))
        self.assertTrue(0<mass<1)
        self.assertEqual(receipts.top_state(dict(raw,top_id=5,top_lp=-.8),ids,'U')[0],'outside')
        self.assertRaises(ValueError,receipts.top_state,raw,ids,'S')
        self.assertRaises(ValueError,receipts.top_state,dict(raw,top_id=1),ids,'U')

    def test_equal_choices_still_use_first(self):
        ids=dict(TRUE=1,FALSE=2,UNKNOWN=3)
        raw=dict(lp=dict(TRUE=-1.,FALSE=-2.,UNKNOWN=-1.),top_id=3,top_lp=-1.)
        self.assertEqual(receipts.top_state(raw,ids,'S')[:2],('tied',True))



class ThresholdEnvelope(unittest.TestCase):
    @staticmethod
    def sample(n=3,seed=123,perfect=False):
        rng=np.random.default_rng(seed)
        rows=[]
        for k in 'SR'*n+'E'*n+'U'*n:
            value={'S':3,'R':-4,'E':-5,'U':1}[k] if perfect else int(rng.integers(-2,3))
            refs=('S','S','S') if perfect else tuple(rng.choice(list('SRU'),3))
            if perfect and k=='S':
                refs=('R',)*3
            rows.append(dict(s=value,u=2 if perfect else int(rng.integers(0,4)),label=k,
                             enabled=perfect or bool(rng.random()>.15),refs=refs))
        rule=dict(base=dict(strict=n//2,missed=n-1,extra_strict=n//2,extra_missed=n-1,
                           correct=n,fp=n//2),
                  both=dict(strict=n//3,missed=n//2,extra_strict=n//3,extra_missed=n//2,
                            correct=n+1,fp=n//3),keep=dict(none=0,one=1,all=n))
        return rows,rule

    @staticmethod
    def direct(data,policy,gate,level,bounds=False):
        allrows=[r for rows in data for r in rows]
        result=boundary.fresh(policy[0],bounds)
        def candidate(r,z,a,b):
            return ('U' if not r['enabled'] or r['u']>=z else 'R' if r['s']<a else
                    'S' if r['s']>=b else 'U')
        xs=sorted({r['s'] for r in allrows})
        xs.append(xs[-1]+1)
        us=sorted({r['u'] for r in allrows})
        us=us+[us[-1]+1] if gate is None else [gate]
        for z in us:
            for a in xs:
                for b in xs:
                    if b<a:
                        continue
                    over=[]; margin=[]; retained=[]
                    for rows,rule in zip(data,policy,strict=True):
                        goal=rule[level]
                        current=[candidate(r,z,a,b) for r in rows]
                        safe=True
                        for lab,head in [('R',''),('E','extra_')]:
                            group=[i for i,r in enumerate(rows) if r['label']==lab]
                            for name,test in [('strict',lambda y:y=='S'),('missed',lambda y:y!='R')]:
                                now={i for i in group if test(current[i])}
                                safe &= len(now)<=goal[head+name]
                                if bounds:
                                    for j in range(2+(level=='both')):
                                        old={i for i in group if test(rows[i]['refs'][j])}
                                        safe &= metrics.upper(len(now-old),len(old-now),len(group))<=0
                        if not safe:
                            break
                        counts=Counter((r['label'],p) for r,p in zip(rows,current,strict=True))
                        over.append(counts['S','R']-goal['fp'])
                        margin.append(counts['S','S']+counts['R','R']-goal['correct'])
                        retained.append(counts['U','U'])
                    if len(over)!=len(data):
                        continue
                    excess=max(over)
                    if result['fp_overrun'] is None or excess<result['fp_overrun']:
                        result['fp_overrun']=excess
                    if excess>0:
                        continue
                    for k in result['room']:
                        if all(keep>=q['keep'][k] for keep,q in zip(retained,policy,strict=True)):
                            result['room'][k]=max(min(margin),result['room'][k] if result['room'][k] is not None else -1000)
                    if min(margin)>=0:
                        result['retained']=max(min(retained),result['retained'] or 0)
        result.pop('all_tests')
        return result

    def test_shared_bounds_match_full_enumeration(self):
        for seed in (1,5,42,99):
            x,d=self.sample(4,seed)
            y,e=self.sample(4,seed+7)
            for data,policy in [([x],[d]),([x,y],[d,e])]:
                for gate in (None,3):
                    test=boundary.sweep(data,policy,gate)
                    for key in ('base','both'):
                        counts=test['tests'][key]['counts'].copy()
                        self.assertIsNone(counts.pop('all_tests'))
                        self.assertEqual(counts,self.direct(data,policy,gate,key))

    def test_confidence_and_ties(self):
        x,d=self.sample(30,perfect=True)
        y,e=self.sample(30,perfect=True)
        for j in range(4):
            y[2*j+1].update(s=3)
        self.assertEqual(boundary.direction(y),dict(higher=26,tie=4,lower=0,blocked=0))
        actual=boundary.sweep([x,y],[d,e])['tests']['both']['bounded']
        self.assertTrue(actual.pop('all_tests'))
        self.assertEqual(actual,self.direct([x,y],[d,e],None,'both',True))
        self.assertEqual(actual['room']['none'],56-31)

    def test_zero_reference_errors_prohibit_claim_of_improvement(self):
        x,d=self.sample(35,perfect=True)
        for r in x:
            r['refs']=('S','S','R')
        vals=boundary.sweep([x],[d])['tests']
        self.assertTrue(vals['base']['bounded']['all_tests'])
        self.assertFalse(vals['both']['bounded']['all_tests'])
        self.assertIsNone(vals['both']['bounded']['fp_overrun'])
        self.assertIsNotNone(vals['both']['counts']['fp_overrun'])

    def test_separate_batches_can_be_possible_when_shared_is_not(self):
        x,d=self.sample(16,perfect=True)
        y,e=self.sample(16,perfect=True)
        for r in y:
            r['s']+=12
        def possible(s,p):
            return boundary.sweep(s,p)['tests']['both']['counts']['retained'] is not None
        self.assertTrue(possible([x],[d]))
        self.assertTrue(possible([y],[e]))
        self.assertFalse(possible([x,y],[d,e]))

    def test_empty_eligible_input(self):
        x,d=self.sample()
        for r in x:
            r['enabled']=False
        self.assertEqual(boundary.direction(x)['blocked'],3)
        result=boundary.sweep([x],[d])
        self.assertEqual(result['positions'],1)
        self.assertIsNone(result['tests']['base']['counts']['fp_overrun'])

    def test_fast_bootstrap_matches_official_resampling_order(self):
        n=20
        x,_=self.sample(n,77)
        paired=x[:2*n]
        check=boundary.bootstrap_check(x)
        rng=np.random.default_rng(42)
        verdicts=[]
        for pct in (.1,.35,.45,.51,.6,.72,.8,.99):
            ok=rng.random(2*n)<pct
            rows=[]
            for j,r in enumerate(paired):
                pred={k:{'v':v} for k,v in zip('abc',r['refs'],strict=True)}
                pred['probe']={'v':r['label'] if ok[j] else 'U'}
                rows.append(dict(pair=j//2+1,truth=r['label'],part='balanced',pred=pred))
            vals=[metrics.bootstrap(rows,k+'.v','probe.v') for k in 'abc']
            for count in (2,3):
                answer=all(min(z['stratified'][0],z['pairs'][0])>0 for z in vals[:count])
                bits=np.concatenate((ok[::2],ok[1::2])).tobytes()
                self.assertEqual(check(count,bits),answer)
                verdicts.append(answer)
        self.assertEqual(set(verdicts),{False,True})



class BoundaryReplay(unittest.TestCase):
    def fixtures(self,code):
        rng=np.random.default_rng(code)
        rows=[]
        score=[]
        for i,k in enumerate('SR'*200+'E'*200+'U'*120,1):
            main=k in 'SR'
            label='R' if k=='E' else k
            opened=(i%39!=0)
            def baseline(p):
                return label if rng.random()<p else 'SRU'[rng.integers(3)]
            prediction=dict(literal=dict(D=baseline(.3)),aligned=dict(D=baseline(.4),X=baseline(.7)))
            rows.append(dict(id=i,pair=(i+1)//2 if main else 0,truth=label,pred=prediction,
                             part='balanced' if main else 'risk' if k=='E' else 'unknown',availability=opened))
            x={'S':4,'R':-4,'U':0}[label]+int(rng.integers(-4,5))
            if code==2:
                x+=1
            unknown=(int(label=='U')*2+int(rng.integers(4)))*1500000
            score.append(dict(id=i,a=False,c=opened,values=dict(Y=[x,unknown])))
        return rows,score[::-1]

    def test_opposite_order_search_and_corrupted_shared_result(self):
        panels,scores={},{}
        for i,k in enumerate(('late','early'),1):
            panels[k],scores[k]=self.fixtures(i)
        rule=dict(neutral=45)
        actual=boundary.calculate(panels,scores,rule)
        verify=boundary_check.verify
        self.assertEqual(verify(crosscheck.prior,panels,scores,rule,actual),24)
        for k in ('early','late'):
            self.assertEqual(sum(actual['order'][k].values()),200)
        v=actual['limits']['shared']['free']['tests']['both']['counts']
        with patch.dict(v,retained=999):
            self.assertRaises(ValueError,verify,crosscheck.prior,panels,scores,rule,actual)

    def test_crossed_identifiers_and_eligibility(self):
        p,s=self.fixtures(1)
        self.assertRaises(ValueError,boundary.rows,p,s[:-1])
        self.assertRaises(ValueError,boundary.rows,p,s+[s[0]])
        s[0]['c']=not s[0]['c']
        self.assertRaises(ValueError,boundary.rows,p,s)



class AnonymousTables(unittest.TestCase):
    def test_same_coverage_without_repeating_readings(self):
        rows,joined,c,r,items=DesignatedExcerpt().cases()
        merged=effects.merge_readings(rows,c,r,dict(items=items))
        text=effects.basis(dict(late=merged,early=merged))
        self.assertEqual(text.count('###'),10)
        self.assertIn('相对 X 新增',text)
        self.assertNotIn('None',text)
        bad=dict(items=items[:-1]+items[:1])
        self.assertRaises(ValueError,effects.merge_readings,rows,c,r,bad)

    def test_no_credit_for_repeated_source(self):
        self.assertEqual(effects.level(dict(truth='S',read=dict(J=dict(answer='U'))),'J'),'undecided')
        self.assertRaises(ValueError,effects.level,dict(truth='S',read=dict(J=dict(answer='I'))),'J')
        self.assertRaises(ValueError,effects.grid,['列一','列二'],[['多列',2,3]])


class AdditionalPages(unittest.TestCase):
    def setUp(self):
        from repair_study import further,further_model,further_read
        self.f=further
        self.m=further_model
        self.s=further_read

    def test_exclude_seen_pages_and_text(self):
        options={j:dict(doc=j,text=t) for j,t in enumerate(['果园普通游客年龄提高',
                '果园普通游客年龄提高。','文化广场剪彩仪式','另有相关报道','2023年登记7名参加者'])}
        self.assertEqual(self.f.choose('2023年有9人参加活动',[options[0]],options,list(options)),[2,4])
        self.assertEqual(self.f.choose('2023年有9人参加活动',[options[0]],options,[0,1]),[])

    def test_do_not_fill_from_deep_ranks(self):
        options={j:dict(doc=j,text='这段文字不足以证明原句') for j in range(20)}
        options[20]=dict(doc=20,text='更准确的记录')
        self.assertFalse(self.f.choose('这段话与目的有关吗',[options[0]],options,list(options)))

    def test_question_packet_keeps_every_original(self):
        a=inputs.packet('某城出行人数增加',['有相关数据显示'])
        self.assertEqual(self.f.packet(a['text'],a['passages']),a)
        b=self.f.packet(a['text'],list('一二三四五六'))
        info={'q':dict(J=inputs.packet(a['text'],list('一二三四'))['id'],W=b['id'],n=4,added=[{},{}])}
        self.assertEqual(self.s.content('q',info,{b['id']:b})['J']['passages'],list('一二三四'))
        info['q']['n']=3
        self.assertRaises(ValueError,self.s.content,'q',info,{b['id']:b})
        self.assertRaises(ValueError,self.f.packet,a['text'],list('一二三四五六七'))

    def test_scoped_execution(self):
        m=self.m
        def state():
            return (m.reader.OUTPUT,m.reader.panel,inputs.panel,large.DIAGNOSTICS,large.AREA,m.reader.PROMPTS)
        initial=state()
        for scale in m.SCALES:
            with self.assertRaises(RuntimeError):
                with m.additional(scale):
                    self.assertNotEqual(initial,state())
                    if scale=='nine':
                        self.assertEqual(m.reader.panel,initial[1])
                        self.assertEqual(m.reader.PROMPTS,initial[-1])
                    else:
                        self.assertEqual(large.AREA,initial[-2])
                    raise RuntimeError('stop')
            self.assertEqual(initial,state())

    def test_require_full_bridge(self):
        p={i:dict(control=True,group='g',J=i) for i in range(12)}
        r={i:dict(features=i) for i in range(12)}
        self.assertEqual(self.m.require_bridge(r,r,p,'g'),12)
        self.assertRaises(ValueError,self.m.require_bridge,r,dict(r)|{0:None},p,'g')
        p[4]['control']=False
        self.assertRaises(ValueError,self.m.require_bridge,r,r,p,'g')

    def test_dispute_does_not_require_a_label(self):
        r=dict(pred=dict(aligned=dict(X='U'),joint=dict(Y='S')))
        self.assertEqual(self.s.define(r),'dispute')
        r.update(part='balanced',truth='R')
        r['pred']['aligned']['X']='S'
        self.assertEqual(self.s.define(r),'shared')
        r.update(part='unknown',truth='U')
        self.assertEqual(self.s.define(r),'check')

    def test_citation_requires_visible_sixth_source(self):
        lines=['数据暂未披露']*5+['两百人报名。']
        p=dict(id=1,passages=lines)
        rec=complete.encode(p,'1|S|6:两百人|报名人数相符','tag')
        self.assertEqual(rec['observation']['citations'][0]['section'],5)
        self.assertRaises(ValueError,complete.encode,p,'1|S|5:两百人|报名人数相符','tag')

class Adjudication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from repair_study import review_limits,followup
        cls.a=review_limits
        cls.b=followup

    def test_cp_limits_replicate_primary_only_one_is_needed_at_boundary(self):
        for n in (40,200):
            for a,b in ((0,0),(0,8),(0,9),(2,11),(4,15),(n,0),(0,n)):
                self.assertAlmostEqual(self.a.upper(a,b,n),metrics.upper(a,b,n),places=8)
        self.assertGreater(self.a.upper(0,8,200),0)
        self.assertLess(self.a.upper(0,9,200),0)
        self.assertRaises(ValueError,self.a.upper,2,199,200)

    def test_exhaustive_individual_corrections(self):
        # Small literal search over arbitrary examples, independent of cell arithmetic.
        from itertools import product
        for seed in range(9):
            bad=list(self.a.CELLS)+[('S','S'),('R','S'),('R','U')]
            z=seed+5
            data=bad+[('S','R')]*z+[('U','R')]*(seed%3)+[('R','R')]*(40-len(bad)-z-seed%3)
            old=[a for a,b in data]
            new=[b for a,b in data]
            enabled=[i for i in range(len(bad)) if (i+2*seed)%7]
            counts=tuple(bad.count(a) for a in self.a.CELLS)
            can=tuple(sum(data[i]==a for i in enabled) for a in self.a.CELLS)
            result,witness,_=self.a.requirements((40,old.count('S'),40-old.count('R')),counts,can)
            best=dict(strict=None,missed=None,both=None)
            for mask in product((0,1),repeat=len(enabled)):
                repaired=new.copy()
                for index,change in zip(enabled,mask,strict=True):
                    if change:
                        repaired[index]='R'
                outcomes=[]
                for flags in ('S','SU'):
                    first={i for i,v in enumerate(old) if v in flags}
                    last={i for i,v in enumerate(repaired) if v in flags}
                    outcomes.append(metrics.upper(len(last-first),len(first-last),40)<=0)
                for k,ok in zip(best,(*outcomes,all(outcomes)),strict=True):
                    if ok and (best[k] is None or sum(mask)<best[k]):
                        best[k]=sum(mask)
            self.assertEqual(result,best)
            self.assertEqual(sum(witness) if witness is not None else None,best['both'])

    def test_impossible_cell_margin(self):
        self.assertRaises(ValueError,self.a.requirements,(200,0,2),(1,0,0,0,0,0),(1,0,0,0,0,0))
        self.assertRaises(ValueError,self.a.requirements,(200,1,1),(1,0,0,0,0,0),(2,0,0,0,0,0))

    def test_extra_alert_never_requires_reference(self):
        q={'pred':{'aligned':{'X':'S'},'joint':{'Y':'S'},'nine':{'match':'R'}},
           'extra':{'choices':{'nine':{'match':'S'}}}}
        self.assertTrue(self.b.broader(q,'J'))
        self.assertFalse(self.b.broader(q,'W'))
        q['pred']['joint']['Y']='R'
        self.assertTrue(self.a.dispute(q))
        self.assertFalse(self.b.broader(q,'J'))

    def test_bad_additional_citation(self):
        side=dict(tag='S',answer='S',cites=1,added=0,fresh=0)
        v=dict(first='J',layer='dispute',J=dict(side),W=dict(side,added=1,fresh=1))
        self.b.validate_read(v,1)
        self.assertRaises(ValueError,self.b.validate_read,v,0)
        v['J']['added']=1
        self.assertRaises(ValueError,self.b.validate_read,v,2)
        v['J']=dict(side,tag='T')
        self.assertRaises(ValueError,self.b.validate_read,v,2)

    def test_gain_not_necessarily_attributable_to_fresh_quote(self):
        def example(j,w,fresh):
            a={'answer':j,'tag':j if j!='U' else 'P'}
            b={'answer':w,'tag':w if w!='U' else 'N','fresh':fresh,'added':int(w=='R')}
            methods={'direct':'R','match':'U'}
            return dict(truth='R',prev=a,extra=dict(reader=dict(J=a,W=b,first='W'),
                choices=dict(four=methods,nine=methods)),pred=dict(nine=methods,joint=methods))
        result=self.b.basis([example('S','R',0),example('U','R',1),example('R','U',0)])
        self.assertEqual((result['j'],result['w'],result['gained'],result['lost']),(1,2,2,1))
        self.assertEqual((result['added'],result['fresh']),(2,1))
        self.assertEqual(result['delta_on_fresh']['nine.match'],{'UU':1})


class VerbatimScan(unittest.TestCase):
    def test_omit_only_whitespace_windows(self):
        for text in (' '*34,'\n'+' '*33,'\t\r\n'*14):
            self.assertFalse(integrity.searchable(text,34))
        self.assertTrue(integrity.searchable('\n'+' '*32+'甲',34))
        self.assertTrue(integrity.searchable('＊'*34,34))
        self.assertTrue(integrity.searchable('乙',1))
        self.assertFalse(integrity.searchable(None,1))
        self.assertFalse(integrity.searchable('丙'*33,34))

class ReportInterventions(unittest.TestCase):
    def test_conversion_and_wrong_unit_are_opposite_tests(self):
        from repair_study import detail_report as d
        rows=[{'cases':{'convert':dict(truth='S',pred={'X':a}),'unit':dict(truth='R',pred={'X':b})}}
              for a,b in ('SR','RR','UU','SS','SR')]
        self.assertEqual(d.paircheck(rows,'X','convert','unit'),[2,1,1,1])
        rows[0]['cases']['unit']['truth']='S'
        with self.assertRaises(ValueError):
            d.paircheck(rows,'X','convert','unit')

    def test_continuation_comparisons_do_not_mix_risk_with_main(self):
        from repair_study import detail_report as d
        items=[dict(truth=k,pair=44,part='balanced',qa=dict(empty=e,given=g,difference=g-e))
               for k,e,g in [('S',-3,-1),('R',-1,-1)]]
        self.assertEqual(d.relative(items+[dict(part='risk',truth='R')]),[[0,0,1],[0,1,0],[1,0,0]])
        for bad in ([],items[1:],items+[items[0]]):
            with self.assertRaises(ValueError):
                d.relative(bad)


class EvidenceReasons(unittest.TestCase):
    def setUp(self):
        from repair_study import reasons,arguments,argument_data,reason_page
        self.mod=reasons
        self.report=arguments
        self.take=argument_data.take
        self.page=reason_page
        self.v=dict(id=1,text='展馆今年开门',passages=['星湖展馆已经在今年开门。','根据公告，开门时间是今年。这一判断成立。'])

    def test_cites_required_in_named_sections(self):
        r=self.mod.parse(self.v,'1|S|K|T|1:在今年开门~2:时间是今年|资料给出相同时间')
        a=self.take('control',self.v,r)
        self.report.check_audit(a)
        self.assertEqual(a['counts'],[1,1,0])
        r['citations'][0]['start']+=1
        with self.assertRaises(ValueError):
            self.take('control',self.v,r)

    def test_direct_conflict_can_point_to_changed_claim(self):
        r=self.mod.parse(self.v,'1|S|B|A|3:展馆~2:公告|此为虚构测试记录')
        self.assertEqual(self.take('error',self.v,r)['counts'],[0,1,1])

    def test_reject_nonliteral_or_incomplete_case(self):
        for line in ('1|R|K|A|2:公告|没引到正文','1|R|F|N|2:公告|缺对应位置',
              '1|U|E|N|2:公告|方向和分类矛盾','1|S|G|V|1:星湖展馆|没有解释引用',
              '1|S|G|T|2:明年|引用内容不匹配','2|X|Q|O|-|提交顺序不对',
              '1|X|Q|O|-|少','1|S|B|T|2:开门~2:今年|两段都引解释'):
            with self.subTest(line=line),self.assertRaises(ValueError):
                self.mod.parse(self.v,line)
        u=self.mod.parse(self.v,'1|X|Q|O|-|没有可辨明的结论')
        self.report.check_audit(self.take('other',self.v,u))

    def test_control_choice_is_reproducible_and_disjoint(self):
        rows=[]
        i=0
        for y,part,n in [('S','balanced',35),('R','balanced',21),('R','risk',23),('U','unknown',12)]:
            for j in range(n):
                i+=1
                p=('R' if y=='S' else 'S') if j<3 else y
                rows.append(dict(id=i,part=part,truth=y,pred={'joint':{'Y':p}}))
        end={r['id']:{'wide':'-'} for r in rows}
        orig=self.mod.choose(rows,end,'late')
        self.assertEqual(Counter(orig.values()),{'error':9,'control':40})
        other=next(r for r in rows if r['id'] not in orig and r['truth']=='R')
        end[other['id']]['wide']='S'
        end[1]['wide']='R'
        end[i]['wide']='R'
        selected=self.mod.choose(rows[::-1],end,'late')
        self.assertEqual(selected,{**orig,other['id']:'other'})
        self.assertNotIn(i,selected)

    def test_sensitivity_joint_reference_against_exhaustive_counting(self):
        from itertools import product
        a=self.report
        rows=[]
        for i,(y,dl,da,x,p) in enumerate(['RRRSS','SRUSU','RRISR','SSURS','RSRUS','SUSSR']):
            alt='R' if y=='S' else 'S'
            rows.append(dict(id=i,part='balanced',truth=y,end={'strict':alt if i<2 else '-','wide':alt},
                             pred=dict(literal=dict(D=dl),aligned=dict(D=da,X=x),joint=dict(Y=p))))
        for mode,n in [('strict',2),('wide',6)]:
            z=a.limits(rows,mode)
            self.assertEqual(z['ids'],list(range(n)))
            vs=[]
            for bits in product((0,1),repeat=n):
                data={k:Counter() for k in a.SYSTEMS}
                true=0
                for i,r in enumerate(rows):
                    target=r['end'][mode] if i<n and bits[i] else r['truth']
                    true+=target=='S'
                    for k in a.SYSTEMS:
                        out=a.decision(r,k)
                        if out==target:
                            data[k]['correct']+=1
                        if target=='R':
                            if out=='S':data[k]['strict']+=1
                            if out!='R':data[k]['missed']+=1
                        elif out=='R':
                            data[k]['fp']+=1
                t={'positives':true,'negatives':len(rows)-true}
                for k in a.SYSTEMS:
                    for key in a.METRICS:
                        t[k+'/'+key]=data[k][key]
                        if k!=a.Y:
                            t['relative/'+k+'/'+key]=data[a.Y][key]-data[k][key]
                vs.append(t)
            self.assertEqual(z['counts'],{k:[vs[0][k],min(t[k] for t in vs),max(t[k] for t in vs)]
                                         for k in vs[0]})
        rows[0]['part']='risk'
        with self.assertRaises(ValueError):
            a.limits(rows,'strict')

    def test_shared_evidence_cannot_be_inferred_from_page_presence(self):
        def record(i,h,w,target,category):
            note=dict(answer=w)
            return dict(id=i,part='risk',truth='R',pred=dict(aligned=dict(X='S'),joint=dict(Y='S')),
               H=h,in_J=False,in_W=True,prev=dict(answer='U'),extra=dict(reader=dict(J=note,W=note)),
               audit=dict(target=target,topic='N',category=category))
        cases=[record(3,'U','S','R','G'),record(4,'R','U','R','K'),record(5,'S','R','S','K')]
        z=self.report.joint(cases)
        self.assertEqual((z['n'],z['literal']['in_W'],z['nowhere'],z['opposite'],z['ok'],z['both']),
                         (3,3,1,1,1,1))
        self.assertEqual(z['with_rebuttal']['seen_without_rebuttal'],1)
        self.assertEqual(self.report.joint([])['counter']['H'],0)

    def test_notes_do_not_undo_masking(self):
        self.assertEqual(self.page.merge_masks('甲＊丙','甲乙＊'),'甲＊＊')
        self.assertEqual(self.page.merge_masks('甲📓','甲📓'),'甲📓')
        for texts in [('甲乙','甲丙'),('甲','甲乙')]:
            with self.assertRaises(ValueError):
                self.page.merge_masks(*texts)
        self.page.validate(['📓乙'],dict(quotes=[[0,1,2]]))
        with self.assertRaises(ValueError):
            self.page.validate(['📓乙'],dict(quotes=[[0,1,3]]))

    def test_inline_payload_cannot_create_markup(self):
        import json,re
        obj=[dict(value='</script><img src="x"> & 𠮷')]
        html=self.page.document(obj).decode()
        self.assertNotIn('<img',html)
        self.assertNotIn('innerHTML',html)
        self.assertIn("connect-src 'none'",html)
        self.assertEqual(json.loads(re.search(r'id="rows">(.*?)</script>',html,re.S)[1]),obj)
        self.assertIn('Array.from(s)',html)



class ExtraInferenceChecks(unittest.TestCase):
    def test_conditional_p_value_is_direction_invariant(self):
        from repair_study.constraints import equality
        self.assertEqual(equality(0,0),1)
        self.assertEqual(equality(1,0),1)
        self.assertEqual(equality(5,0),.0625)
        self.assertEqual(equality(4,6),equality(6,4))
        self.assertAlmostEqual(equality(1,6),.125)
        with self.assertRaises(ValueError):
            equality(-1,3)

    def test_deletion_exception_is_local_and_read_only(self):
        from repair_study.constraints import sensitivity
        r=dict(group='early',id=405,judgment='S',estimate='S',keyed=dict(direction='R',prediction='S'),
               placebo=dict(direction='S',prediction='S'))
        a=[r,dict(r,group='late'),dict(r,id=404),dict(r,id=407,keyed=dict(direction='U',prediction='U'))]
        self.assertEqual(sensitivity(a,True),(2,2,1))
        self.assertEqual(sensitivity(a),(1,1,1))
        self.assertEqual(r['keyed']['direction'],'R')


class SourceReuse(unittest.TestCase):
    def setUp(self):
        from repair_study import dependence_input,dependence
        self.raw=dependence_input
        self.d=dependence

    def test_chain_and_cross_cohort_contacts_are_distinct(self):
        a,b,c,d,e=[('late',1),('late',2),('early',1),('early',2),('early',3)]
        edges={a:{10},b:{10,20},c:{20},d:{30},e:set()}
        cuts=self.raw.graph(edges)
        self.assertEqual(cuts[a]['component'],cuts[c]['component'])
        self.assertFalse(cuts[a]['cross'])
        self.assertTrue(cuts[b]['cross'] and cuts[c]['cross'])
        self.assertFalse(cuts[d]['linked'] or cuts[e]['linked'])
        self.assertEqual(cuts,self.raw.graph(dict(reversed(list(edges.items())))))
        with self.assertRaises(ValueError):
            self.raw.graph({a:{-1}})

    def test_pair_union_excludes_extra_and_restarts_each_period(self):
        a,b,c,d,e,f,g=[('late',1),('late',2),('early',1),('early',2),('late',3),('late',4),('late',5)]
        groups={a:{10},b:{20},c:{20},d:{30},e:{40},f:{50},g:{10,40}}
        targets={a:11,b:40,c:21,d:31,e:41,f:51,g:60}
        pairs={a:1,b:1,c:1,d:1,e:2,f:2}
        v=self.raw.derive(groups,targets,pairs)
        self.assertTrue(v[b]['retrieved']['cross'])
        self.assertTrue(v[e]['inclusive']['linked'])
        self.assertIsNone(v[g]['inclusive']['block'])
        self.assertEqual(v[a]['retrieved']['component'],v[e]['retrieved']['component'])
        self.assertNotEqual(v[a]['retrieved']['block'],v[e]['retrieved']['block'])
        self.assertEqual(v[a]['inclusive']['block'],v[e]['inclusive']['block'])
        self.assertEqual(v[c]['retrieved']['block'],v[d]['retrieved']['block'])
        with self.assertRaises(ValueError):
            self.raw.graph({a:set()},{a:1})

    def example(self,truth,pair,i):
        return dict(id=i,pair=pair,part='balanced',truth=truth,
              flags=dict(reference_reused=False,overlap=False),reuse={'J':dict(old_page=False)},
              surface={'J':dict(hint=False,copy=False)},cluster={'inclusive':dict(linked=False,block=1)},
              pred=dict(aligned={'X':'S'},joint={'Y':truth}),read=dict(A=dict(answer='R'),J=dict(answer=truth)),
              probe={'query':0.})

    def test_balanced_removal_and_independent_extras(self):
        a,b,c,d=[self.example(k,i//2,i) for i,k in enumerate('SRSR')]
        e=dict(self.example('R',None,5),part='risk')
        f=dict(self.example('R',None,6),part='risk')
        a['surface']['J']['copy']=True
        c['cluster']['inclusive']['linked']=True
        e['flags']['overlap']=True
        items=[a,b,c,d,e,f]
        for step,want in enumerate([items,[a,b,c,d,f],[c,d,f],[f]]):
            self.assertEqual(self.d.retained(items,step),want)
        v=self.d.evaluate(self.d.retained(items,2))
        self.assertEqual(v['wins'],1)
        self.assertEqual(v['risks']['missed']['n'],1)
        self.assertEqual(v['methods'][self.d.Y]['supported'],2)
        self.assertEqual(v['risks']['extra_strict']['after'],0)

    def test_grouped_resampling_uses_indivisible_blocks(self):
        rows=[self.example(k,i//2,i) for i,k in enumerate('SRSR')]
        rows[1]['pred']['joint']['Y']='U'
        joined=self.d.resample(rows,'inclusive')
        unjoined=self.d.resample(rows,'pairs')
        self.assertEqual((joined['blocks'],joined['largest'],joined['interval']),(1,4,[.25,.25]))
        self.assertEqual(unjoined['interval'],[0.,.5])
        self.assertEqual(self.d.one_sided(rows,'query')['order'],[0,2,0])
        with self.assertRaises(ValueError):
            self.d.resample(rows[:3],'pairs')

    def test_probes_only_see_preselected_inputs(self):
        keys=('query','A','J','A_cut','J_cut')
        text=[dict.fromkeys(keys,t) for t in ('白云','白云','白云','蓝天','蓝天','蓝天')]
        train=np.array([1.,1.,1.,-1.,-1.,-1.])
        q=dict.fromkeys(keys,'白云')
        s,w=self.raw.fit(text,[q],train)
        self.assertEqual(set(s[0]),set(self.d.PROBES))
        self.assertEqual(set(w),set(keys))
        self.assertTrue(all(v>0 for v in s[0].values()))
        s2,w2=self.raw.fit(text,[q,dict.fromkeys(keys,'未见过的符号')],train)
        self.assertEqual(s[0],s2[0])
        self.assertEqual(w,w2)


class RestrictRelease(unittest.TestCase):
    def digest_tree(self):
        def branch():
            return dict(sample='a'*64,material='b'*64,passages={'A':'c'*64,'J':'d'*64})
        return dict(sources={'late':branch(),'early':branch()})

    def test_signed_passage_metadata_exception_is_limited(self):
        obj=self.digest_tree()
        integrity.public_strings(obj,'dependence.json')
        with self.assertRaises(ValueError):
            integrity.public_strings(obj,'another.json')
        obj['elsewhere']=self.digest_tree()['sources']['early']
        with self.assertRaises(ValueError):
            integrity.public_strings(obj,'dependence.json')
        for bad in ('0'*63,'0'*65,'藏起来的原文',{'obfuscated':'a'*64},['e'*64],None):
            y=self.digest_tree()
            y['sources']['early']['passages']['A']=bad
            with self.assertRaises(ValueError):
                integrity.public_strings(y,'dependence.json')
        x=self.digest_tree()
        x['sources']['early']['passages']['B']='e'*64
        with self.assertRaises(ValueError):
            integrity.public_strings(x,'dependence.json')


class SampleAvailability(unittest.TestCase):
    def test_extra_negative_supply_cannot_cross_periods(self):
        a=dict(late=dict(S=20,R=10,U=5),early=dict(S=11,R=40,U=8))
        q=dict(late=dict(S=10,R=10,U=4),early=dict(S=10,R=10,U=4))
        z=integrity.reserve_limits(a,q)
        self.assertEqual(z['late']['R'],(0,10))
        self.assertEqual(z['early']['R'],(30,0))
        self.assertEqual(z['late']['U'],(1,3))
        self.assertEqual(z['early']['S'],(1,9))
        a['early']['U']=3
        with self.assertRaises(ValueError):
            integrity.reserve_limits(a,q)


class JointEvidenceCheck(unittest.TestCase):
    @staticmethod
    def audit(kind='K',direction='R'):
        return dict(layer='error',target=direction,category=kind)

    def test_excludes_disagreement_and_unknowns(self):
        self.assertEqual(integrity.common_errors([
            ('S','R','R',None,None,None,None,None),
            ('S','S','U',None,None,None,None,None),
            ('U','U','R',None,None,None,None,None),
            ('S','S','S',None,None,None,None,None)]),{})

    def test_first_read_and_reference_only(self):
        c=integrity.common_errors([('S','S','R',*r,self.audit('G')) for r in ['RSUU','URSU']])
        self.assertEqual((c['n'],c['none'],c['unresolved'],c['J'],c['W']),(2,0,0,0,0))

    def test_gain_and_loss_are_both_visible(self):
        c=integrity.common_errors([('S','S','R',*r,self.audit()) for r in ['UUUR','UUSR','UURU','UURR']])
        self.assertEqual((c['J'],c['W'],c['gain'],c['loss']),(2,3,2,1))

    def test_requires_grounded_rebuttal(self):
        c=integrity.common_errors([('S','S','R',*'USSU',a) for a in
            [self.audit('G'),self.audit('K','S'),self.audit()]])
        self.assertEqual((c['none'],c['unresolved']),(3,2))

    def test_missing_opinion_does_not_count_as_uncertain(self):
        for readings,audit in [('UUIU',self.audit()),('SSSU',None),('USUS',dict(layer='control'))]:
            with self.subTest(readings=readings), self.assertRaises(ValueError):
                integrity.common_errors([('S','S','R',*readings,audit)])

if __name__=='__main__':
    unittest.main()
