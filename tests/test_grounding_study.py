
"""Self-contained invariants for MiniFact's evidence and scope study. No network/GPU."""
import copy
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np

from grounding_study import assessment as a, controlled as gen, proof
from grounding_study import candidate as x
from grounding_study.core import Panel, keyed, packet, save
from grounding_study.rank import probability, choices
from grounding_study.signals import contrast, nli
from grounding_study.views import foil


class EvidencePackets(unittest.TestCase):
    def test_content_addressing(self):
        p=Panel('check')
        p.add('A statement',{'a':['Text A'],'b':['Text A']},id='k',truth='R')
        self.assertEqual(len(p.packets),1)
        doc=next(iter(p.packets.values()))
        self.assertEqual(set(doc),{'id','text','context','evidence'})
        self.assertNotEqual(doc['id'],packet('A statement',['Text A'],{'speaker':'Someone'})['id'])
        self.assertNotEqual(packet('A',['one','two'])['id'],packet('A',['two','one'])['id'])

    def test_incomplete_inputs(self):
        with self.assertRaises(ValueError):
            packet('This',[])
        with self.assertRaises(ValueError):
            keyed([{'id':'x'},{'id':'x'}])

    def test_immutable(self):
        with TemporaryDirectory() as folder:
            file=Path(folder)/'seal.json'
            self.assertEqual(save(file,{'id':1},True),save(file,{'id':1},False))
            with self.assertRaises(ValueError):
                save(file,{'id':2},True)

    def test_deferred_does_not_suggest_truth(self):
        self.assertEqual(probability(dict(tokens=513,status='deferred_input_too_long',logits=None)),
                         [0.,0.,1.])
        with self.assertRaises(ValueError):
            probability(dict(tokens=512,status='deferred_input_too_long',logits=None))

    def test_joint_signal(self):
        for pair,y in [((0.,0.),'U'),((.5,.5),'U'),((.7,.1),'S'),((.05,.8),'R')]:
            self.assertEqual(nli([0]*4+list(pair)),y)

    def test_lexical_baseline(self):
        candidates=['Blue vehicles are reported.', 'Red vehicles have arrived.', 'A restocking notice.']
        prs=[[.1,.1,.8],[.9,.05,.05],[.05,.05,.9]]
        test=choices('Blue vehicles have arrived.',candidates,prs)
        self.assertEqual(len(set(test['focus'])),2)
        self.assertGreaterEqual(test['focus_score'],test['lex_score'])
        self.assertEqual(test['lex'],choices('Blue vehicles have arrived.',candidates,prs[::-1])['lex'])
        with self.assertRaises(ValueError):
            choices('x',candidates,prs[:2])
        with self.assertRaises(ValueError):
            choices('x',candidates,[[1,1,1]]*3)

    def test_swaps_are_one_to_one(self):
        cases=[dict(id=str(i),text=k,passages=[k,k+' second'])
               for i,k in enumerate(['harbor','passenger','beacon','river'])]
        ranks={r['id']:{'focus':[0,1]} for r in cases}
        jump=foil(cases,ranks)
        self.assertEqual(set(jump),set(jump.values()))
        self.assertTrue(all(i!=v for i,v in jump.items()))
        self.assertEqual(jump,foil(cases[::-1],ranks))


class Risks(unittest.TestCase):
    def test_unknown_and_invalid_count_as_missed(self):
        d=a.totals(list('RRRRSSUU'),list('SURXRSUS'))
        self.assertEqual((d['strict'],d['missed'],d['fp'],d['correct']),(1,3,1,3))
        self.assertEqual((d['abstain'],d['invalid'],d['decided']),(2,1,5))
        self.assertEqual(sum(d['confusion'].values()),8)

    def test_same_rate_can_hide_new_positives(self):
        c=a.differences('RRS','SRS','RSS')
        self.assertEqual(c['strict'],dict(n=2,new=1,removed=1,diff=0))
        self.assertEqual(c['missed'],c['strict'])
        self.assertEqual(c['correct']['diff'],0)

    def test_incompatible_pairs(self):
        with self.assertRaises(ValueError):
            a.differences('RU','RS','RS')
        with self.assertRaises(ValueError):
            a.totals('RSS','RR')
        with self.assertRaises(ValueError):
            a.caps([a.totals('SS','RR'),a.totals('RS','SR')])

    def test_optimistic_floor_does_not_double_count(self):
        refs=[a.totals('R'*200+'S'*200,'S'*200+'R'*200)]
        bad=a.totals('R'*200+'S'*200,'S'*60+'U'*6+'R'*134+'R'*62+'S'*138)
        gap=a.shortfall(bad,refs)
        self.assertEqual(gap['over'],dict(strict=40,missed=36,fp=12))
        self.assertEqual(gap['minimum'],52)
        self.assertEqual(gap['target'],321)
        self.assertEqual(a.caps([a.totals('R'*48,'U'*48)]),{'strict':0,'missed':7})

    def test_strict_accuracy_threshold(self):
        y=list('SR'*200)
        v=['S']*400
        candidate=list('SR'*160+'RS'*40)
        g=a.gate(y,v,candidate,[i//2 for i in range(400)],None)
        self.assertFalse(g['checks']['accuracy'])
        self.assertFalse(g['passed_numerical'])
        self.assertEqual(g['actual']['correct'],320)

    def test_risk_panel_is_not_accuracy(self):
        g=a.gate(['R']*200,['S']*200,['R']*200,list(range(200)),None)
        self.assertNotIn('accuracy',g['checks'])
        self.assertTrue(g['passed_numerical'])
        self.assertLess(g['changes']['missed']['upper'],0)
        self.assertGreater(a.bound(0,0,200),0)


class SyntheticControls(unittest.TestCase):
    def test_recalculate_english(self):
        for name,fill,n in [('numeric',gen.numeric,960),('speech',gen.hearing,576)]:
            p=Panel(name)
            fill(p)
            info=proof.verify(name,p.packets,p.index)
            self.assertEqual(info['verified'],n)
            self.assertEqual(info['groups'],12)
            self.assertEqual(info['totals']['S'],info['totals']['R'])
            bad=copy.deepcopy(p.index)
            first=next(iter(bad[0]['truth']))
            bad[0]['truth'][first]='X'
            with self.assertRaises(ValueError):
                proof.verify(name,p.packets,bad)

    def test_equality_and_scale(self):
        case=gen.situation(0)
        for axis in gen.AXES:
            for above in (False,True):
                stmt=gen.assertion(case,axis,above)
                self.assertEqual(proof.numeric(stmt,[gen.record(case,axis,True,True)]),
                                 'S' if above else 'R')
                self.assertEqual(proof.numeric(stmt,[gen.record(case,axis,True,False)]),'U')

    def test_two_years_order(self):
        v=gen.situation(7)
        materials=[gen.record(v,'relative',False,False),gen.record(v,'relative',True,True)]
        for source in [materials,materials[::-1]]:
            self.assertEqual(proof.numeric(gen.assertion(v,'relative',True),source),'S')

    def test_opposite_targets(self):
        panel=Panel('speech')
        gen.hearing(panel)
        r,s=panel.index[0],panel.index[2]
        data=panel.packets[r['cases']['oc']]
        other=panel.packets[s['cases']['oc']]
        self.assertEqual(data['evidence'],other['evidence'])
        self.assertEqual((r['truth']['oc'],s['truth']['oc']),('S','R'))
        self.assertEqual((r['truth']['was_open'],s['truth']['say_open']),('U','U'))


class Direction(unittest.TestCase):
    def test_label_free_signal(self):
        full={'k':np.array([[1.,2.]])}
        keep={'k':np.array([[3.,0.]])}
        rest={'k':np.array([[-1.,4.]])}
        np.testing.assert_array_equal(contrast(full,keep,rest)['k'],np.zeros((1,2)))
        with self.assertRaises(ValueError):
            contrast(full,keep,{'k':np.array([[1.]])})

    def test_boundaries(self):
        self.assertEqual([x.decide_z(z,False,0.,.06) for z in (-.06,0,.06,.07)],
                         ['R','U','U','S'])
        self.assertEqual(x.decide_z(.99,True,0.,0.),'U')
        self.assertEqual(x.decide_z(0.,False,0.,0.),'R')

    def test_all_variants_and_guard(self):
        signal=dict(edits=1,article=1,delta=1,passage=1,statement=1,c=1,a=1,lack=.2,neutral=.8)
        r=dict(linked=True,signal=signal,reference=dict(D='U',C='R',A='S',N='U'))
        choices=dict(cut=0,band=.06,gate='joint')
        ans=x.variants(r,choices)
        self.assertEqual(tuple(ans),x.READERS+x.TRIALS)
        self.assertEqual((ans['X'],ans['no_gate']),('U','S'))
        self.assertEqual(x.choose(r,choices),ans['X'])
        self.assertEqual(x.choose(r,dict(choices,gate='off')),'S')
        r['linked']=False
        self.assertEqual(x.choose(r,dict(choices,gate='off')),'U')


class RelationshipMeasurement(unittest.TestCase):
    def test_perfect_quartet_and_constant_guess(self):
        from grounding_study.relation_eval import quartets
        ref=[{'a':'S','b':'R'},{'a':'R','b':'S'}]
        rows=[dict(group='one',i=i,truth=y,
                    votes={k:{'correct':v,'constant':'S'} for k,v in y.items()})
              for i,y in enumerate(ref)]
        good=quartets(rows,'correct')
        self.assertEqual((good['perfect'],good['evidence_changed']['both'],
                          good['claim_changed']['both']),(1,2,2))
        poor=quartets(rows,'constant')
        self.assertEqual((poor['perfect'],poor['summary']['correct']),(0,2))
        with self.assertRaises(ValueError):
            quartets(rows[:1],'correct')

    def test_direction_change_alone_is_not_enough(self):
        from grounding_study.relation_eval import pair_stats
        a=pair_stats([(('S','R'),('R','S'))])
        self.assertEqual((a['changed'],a['both_reversed'],a['both']),(1,1,0))

    def test_perfect_conditions(self):
        from grounding_study.relation_eval import combine, METHODS, numeric, speech
        for study,build,fn in [('numeric',gen.numeric,numeric),('speech',gen.hearing,speech)]:
            p=Panel(study)
            build(p)
            outcome={pid:dict(answer=dict.fromkeys(METHODS,r['truth'][k]))
                     for r in p.index for k,pid in r['cases'].items()}
            stats=fn(combine(p.index,outcome),'X')
            if study=='speech':
                self.assertEqual(stats['chronological']['both'],48)
                self.assertEqual(stats['quote']['wrong']['correct'],48)
            else:
                self.assertEqual(stats['all']['last']['together']['both'],120)
                self.assertEqual(stats['unit']['joint_perfect'],12)


class ReadingIntegrity(unittest.TestCase):
    def test_quote_and_input_order(self):
        from grounding_study.witness import interpret, format_pair
        src=dict(code='W007',text='Did a car arrive at the river port?',
                 passages=['A car was not seen at the river port.',
                           'Only the blue van arrived, according to all records.',
                           'Not a matter of timing.'])
        fields=['W007',2,1,'RRRU','Only the blue van','conflict','The listed car was absent.']
        v=interpret(src,fields)
        t=v['span']
        self.assertEqual(src['passages'][v['a']][t['start']:t['end']],t['text'])
        views=format_pair(src,v)
        self.assertEqual(views['pair'][::-1],views['reverse'])
        self.assertEqual(views['anchor'],[src['passages'][1]])
        self.assertEqual(views['other'],[src['passages'][0]])
        self.assertEqual(v['verdict'],{'pool':'R','pair':'R','anchor':'R','other':'U'})
        for i,bad in [(0,'W102'),(1,0),(2,2),(3,'RR'),(3,'RRSZ'),(4,'The blue van'),(5,'gold')]:
            field=fields.copy()
            field[i]=bad
            with self.subTest(i=i),self.assertRaises(ValueError):
                interpret(src,field)

    def test_first_reading_kept_separate(self):
        from grounding_study.readthrough import statistics,shift
        def item(y,a,b,d,e):
            return dict(truth=y,views={key:dict(whole=value,content='-',reason='context',votes={'M':ans})
                        for key,value,ans in [('one',a,d),('two',b,e)]})
        rows=[item('R','U','R','S','R'), item('S','S','U','S','R'),
              item('R','A','S','U','S'), item('R','R','U','S','U')]
        old=statistics(rows,'one',['M'])
        self.assertEqual(old['decisive'],2)
        self.assertEqual(old['m']['M']['agent']['n'],3)
        self.assertEqual(old['m']['M']['against_source']['n'],4)
        self.assertEqual(old['m']['M']['retention']['n'],1)
        gain=shift(rows,'one','two',['M'])
        self.assertEqual(gain['readers']['M']['unclear_match']['fixed'],1)
        self.assertEqual(gain['readers']['M']['match_unclear']['lost'],1)

    def test_removed_anchor(self):
        from grounding_study.guided import effect,MODELS
        records=[]
        for goal,at,rest in [('S','S','U'),('S','S','R'),('R','S','S')]:
            v={k:dict(whole=goal,votes=dict.fromkeys(MODELS,at))
               for k in ('pair','reverse','focus','lex','anchor')}
            v['other']=dict(whole='U',votes=dict.fromkeys(MODELS,rest))
            records.append(dict(truth=goal,views=v))
        e=effect(records)['X']
        self.assertEqual(e['remove_anchor'],dict(n=3,pair_right=2,after={'U':1,'reversed':1}))
        self.assertEqual(e['reversal_changed'],0)

    def test_undetermined_is_not_evidence(self):
        from grounding_study.lineage import family
        for label in ('unproven!', ' Investigation Pending! ', 'Unverified'):
            self.assertEqual(family(label),'undetermined')
        self.assertEqual(family('False'),'explicit_r')
        self.assertEqual(family('mostly false'),'qualified')
        self.assertEqual(family('not yet rated'),'other')

    def test_no_new_material(self):
        from grounding_study.repair import expansion,versions
        note=expansion(('B01','none','plain','U','-','No further records.',[],'','','','-','','',''))
        views=versions(dict(evidence=['Unchanged']),note)
        self.assertEqual(len(views),6)
        self.assertTrue(all(s==['Unchanged'] for s in views.values()))

    def test_inclusion_and_contribution(self):
        from grounding_study.attribution import subsets,decomposition,utility,analyse
        views=subsets(dict(context='Time.',other='Name.',key='Number.'))
        self.assertEqual(views['5'],['Time. Number.'])
        self.assertEqual(views['7'],['Time. Name. Number.'])
        self.assertEqual(decomposition([0]*7+[1]),dict(A=2,B=2,C=2))
        self.assertEqual(decomposition([-1]*4+[1]*4),dict(A=0,B=0,C=12))
        self.assertEqual(utility('R','X'),0)
        with self.assertRaises(ValueError):
            decomposition([2]*8)
        r=dict(label='R',votes={str(i):{'X':'R' if i>=4 else 'U'} for i in range(8)})
        self.assertEqual(analyse(r,'X')['remove'],dict(A='RR',B='RR',C='RU'))


class ThresholdCeilings(unittest.TestCase):
    def test_small_pools_match_brute_force(self):
        from grounding_study.ceilings import criteria,levels,scan
        from itertools import product
        y='SSRRRR'
        for scores in ([-1.,0.,0.,-2.,1.,1.],[1.,1.,-1.,-1.,-1.,-1.],[0.]*6):
            rows=[dict(panel='risk' if j>=4 else 'balanced',truth=t,score=z,
                    keep=['free','joint'] if j!=3 else ['free'],d=['R','S'])
                    for j,(t,z) in enumerate(zip(y,scores,strict=True))]
            for policy in ('free','joint','off'):
                lim=criteria(rows,False)
                report=scan(levels(rows,policy),lim)
                points=sorted({r['score'] for r in rows if policy in r['keep']})
                options=[-10.,*points]
                possible=[]
                for left,right in product(options,repeat=2):
                    if left>right:
                        continue
                    votes=''.join('U' if policy not in r['keep'] else
                        'R' if r['score']<=left else 'S' if r['score']>right else 'U' for r in rows)
                    possible.append(votes)
                self.assertEqual(len(possible),report['threshold_pairs'])
                self.assertEqual(report['unrestricted'],max(
                      sum(t==v for t,v in zip(y[:4],row[:4],strict=True)) for row in possible))
                # With two records of each class all absolute allowances round down to zero.
                distance=min(sum(v!=t for v,t in zip(row,y,strict=True)) for row in possible)
                self.assertEqual(report['min_corrections_joint'],distance)
                self.assertEqual(bool(report['perfect_points_joint']),distance==0)

    def test_nonzero_caps_and_gaps(self):
        from grounding_study.ceilings import scan,levels
        limits={'balanced':dict(r=10,s=10,strict=1,missed=2,fp=1,target=17),
                'risk':dict(r=10,s=0,strict=1,missed=2)}
        # Ties force the classifier to trade missed negatives against true positives.
        rows=[(0,0,0),(6,1,9),(10,3,10),(10,10,10)]
        out=scan(rows,limits)
        self.assertEqual(out['detected_at_fp'],6)
        self.assertEqual(out['min_fp_for_detection'],3)
        self.assertIsNone(out['correct_at_both_caps'])
        self.assertEqual(out['min_corrections_joint'],2)
        self.assertEqual(out['unrestricted'],17)
        with self.assertRaises(ValueError):
            levels([dict(keep=['free'],score=float('nan'))],'free')

    def test_all_blocked(self):
        from grounding_study.ceilings import scan
        limits={'balanced':dict(r=200,s=200,strict=20,missed=30,fp=50,target=321),
                'risk':dict(r=200,s=0,strict=20,missed=30)}
        report=scan([(0,0,0)],limits)
        self.assertEqual(report['threshold_pairs'],1)
        self.assertEqual(report['min_corrections_main'],321)
        self.assertEqual(report['min_corrections_joint'],491)
        self.assertIsNone(report['min_fp_for_both'])


class SamplingBounds(unittest.TestCase):
    def test_census_and_empty(self):
        from grounding_study.budget import lower,sensitivity,upper_tail
        self.assertEqual(upper_tail(10,4,5,3),(55,210))
        for k in (0,1,79,200):
            self.assertEqual(lower(200,200,k,160),k)
        self.assertEqual(lower(200,0,0,160),0)
        self.assertEqual(sensitivity(200,200,31,30,160)['flips_to_inconclusive'],1)
        with self.assertRaises(ValueError):
            lower(100,40,41,160)

    def test_exact_integer_coverage(self):
        from grounding_study.budget import lower
        from math import comb
        for n,m,den in [(18,7,20),(200,31,160),(200,60,160)]:
            limits=[lower(n,m,k,den) for k in range(m+1)]
            self.assertEqual(limits,sorted(limits))
            for population in range(n+1):
                excluded=sum(comb(population,obs)*comb(n-population,m-obs)
                             for obs,bound in enumerate(limits) if bound>population)
                self.assertLessEqual(excluded*den,comb(n,m))

    def test_bound_respects_subgroup(self):
        from grounding_study.budget import analyse
        labels=dict(D='S',C='U',N='R',A='S',X='U')
        v={k:dict(votes=labels,whole='U') for k in ('pair','lex','focus')}
        one=dict(group='article',panel='balanced',truth='R',pool='R',views=v)
        rows=[one,dict(one,group='search'),dict(one,panel='risk'),dict(one,truth='S')]
        report=analyse(rows,'balanced','article')
        self.assertEqual(report['focus']['n'],1)
        self.assertEqual(report['focus']['when_unknown']['C'],{'U':1})
        self.assertNotIn('interval',report['lex'])
        self.assertEqual(report['pool']['interval']['unknown'],0)


class LocalReport(unittest.TestCase):
    def test_private_fields_and_raw_text_never_pass(self):
        from grounding_study.export import safe,SCHEME
        safe(dict(schema=SCHEME,name='article',id='A001',votes={'focus':'SRUUS'}))
        for bad in ({'author':'name'},{'url':'source'},{'note':'brief'},{'text':'a'},
                    {'x':'hello world'},{'x':'f'*20},{'x':'person@example.org'},
                    {'x':r'C:\data\example'},{'x':'英文原句'}):
            with self.subTest(bad=tuple(bad)),self.assertRaises(ValueError):
                safe(bad)

    def test_deleting_sources_preserves_class_denominators(self):
        from grounding_study.paired_reference import omit_one
        votes=[('S','S','R','a'),('R','S','U','a'),
               ('R','U','R','b'),('S','R','S','b')]
        self.assertEqual(omit_one(votes,'correct'),(4,1,[-.5,1.]))
        self.assertEqual(omit_one(votes,'strict'),(2,-1,[-1.,0.]))
        self.assertEqual(omit_one(votes,'missed'),(2,-1,[-1.,0.]))
        self.assertEqual(omit_one(votes,'fp'),(2,0,[-1.,1.]))
        with self.assertRaises(ValueError):
            omit_one(votes[:2],'correct')

    def test_ledger_receipt_keeps_hashes_and_order(self):
        from grounding_study.ledger_receipt import as_array
        versions=('one','two')
        self.assertEqual(as_array(versions,['one','two']),['one','two'])
        for changed in [('two','one'),('one','three'),('one',),('one',2)]:
            with self.assertRaises(ValueError):
                as_array(changed,['one','two'])

    def test_report_tables_use_the_counts_and_denominators(self):
        from grounding_study.report_tables import compare
        source='| Label | Result | Delta |\n| --- | --- | --- |\n| 3B | **6/12** | −1.25% |'
        self.assertEqual(compare(source,[[[6,12],-1.25]],'demo'),3)
        for expected in ([[[6,11],-1.25]],[[[6,12],1.25]],[],[[6,-1.25]]):
            with self.assertRaises(ValueError):
                compare(source,expected,'demo')

    def test_removed_critical_sentence_conditioned_on_both_correct(self):
        from grounding_study.viewer import stops_on_removal
        def entry(full,partial):
            return dict(tests={k:dict(label=y,votes=dict(full=a,partial=b))
                       for k,y,a,b in zip(('probe','opposite'),'SR',full,partial)})
        data=[{},entry('SR','UR'),entry('SR','UU'),entry('RR','UU'),
              entry('SR','RR'),entry('SR','RS')]
        self.assertEqual(stops_on_removal(data,0),[2,1,1])

    def test_shared_cut_sweep_and_touching_bounds(self):
        from grounding_study.direction_limits import shared
        a=('SRRS',[2,1,1,2])
        b=('RSSR',[2,4,3,2])
        c=('SRRS',[3,0,1,3])
        d=('SRRS',[2,2,1,2])
        self.assertEqual(shared([a,b,c,d]),dict(local=3,shared=2))
        self.assertEqual(shared([d]),dict(local=0,shared=0))
        self.assertEqual(shared([a,b]),dict(local=2,shared=1))

    def test_direction_counts_are_not_evidence_text(self):
        from grounding_study.export import safe
        from grounding_study.ordering import grid
        table=grid('SRRS','2112')
        safe({'scores':{'X':table}})
        for bad in ({'evidence':'text'},{'evidence':1},dict(table,evidence='hidden'),
                    dict(table,evidence=True),dict(table,evidence=-1),dict(table,groups=2),
                    dict(table,claim=3),dict(table,claim='secret'),dict(table,more=1)):
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                safe(bad)

    def test_private_display_escapes_script_closure(self):
        from grounding_study.viewer import render
        import json
        data=dict(example='</script><script>let p = 5</script>\u2028&')
        html=render({},data).decode('utf8')
        self.assertEqual(html.count('</script>'),2)
        inside=html.split('id="payload">')[1].split('</script>')[0]
        self.assertEqual(json.loads(inside)['private'],data)
        self.assertIsNone(json.loads(render({}).decode().split(
            'id="payload">')[1].split('</script>')[0])['private'])

    def test_synthetic_ballot_replay(self):
        from unittest.mock import patch
        from grounding_study import export,replay,relation_eval
        for name,populate in [('numeric',gen.numeric),('speech',gen.hearing)]:
            p=Panel(name)
            populate(p)
            pred={u:dict(answer=dict.fromkeys(export.FULL,r['truth'][k]))
                  for r in p.index for k,u in r['cases'].items()}
            rows=relation_eval.combine(p.index,pred)
            names=export.codebook([v['id'] for v in rows],'N')
            with patch.object(export,'result',return_value=dict(rows=rows)),patch.object(
                        export,'serial',return_value=names):
                block=export.payload(name)
            with patch.object(replay,'read',return_value=block):
                table=replay.rebuild(name)
            if name=='numeric':
                self.assertEqual(table['N']['all']['wrong_scope']['correct'],240)
            else:
                self.assertEqual(table['X']['chronological']['both'],48)

    def test_corrupt_ballots_stop(self):
        from grounding_study.replay import unpack,READERS
        for change in ('SS','SRUUU','ABCD','SRUY'):
            with self.assertRaises(ValueError):
                unpack(change,READERS)

    def test_independent_risk_arithmetic(self):
        from grounding_study.crosscheck import count,above
        from accuracy_study.statistics import binomial_upper
        import itertools
        for z in itertools.product('SRUX',repeat=3):
            self.assertEqual(count('SRU',z),a.totals('SRU',z))
        for k in (0,1,23,73,160,199,200):
            self.assertAlmostEqual(above(k,200),binomial_upper(k,200,.025),places=11)


class AdditionalReview(unittest.TestCase):
    def test_uncertain_label_specificity(self):
        from grounding_study.feedback import agreement
        stats=agreement(['SS','SR','RR','RU','UU','US'])
        self.assertEqual(stats['n'],6)
        self.assertEqual(stats['same'],3)
        self.assertEqual(stats['unknown_agreement'],.5)
        self.assertEqual(stats['opposite'],1)
        self.assertIsNone(agreement(['RR'])['unknown_agreement'])

    def test_bound_uses_one_shared_answer(self):
        from grounding_study.feedback import ambiguity_band
        cases=[dict(post='SR',votes=dict(X='S',D='S')),
               dict(post='SR',votes=dict(X='S',D='R')),
               dict(post='US',votes=dict(X='U',D='S')),
               dict(post='RR',votes=dict(X='R',D='S'))]
        self.assertEqual(ambiguity_band(cases,'X'),dict(n=4,min=-1,max=3))

    def test_repeated_substring_is_not_unique(self):
        from grounding_study.feedback import focus_quality
        text='same and same'
        cue=dict(start_idx=9,end_idx=13,quote='same')
        item=dict(usable=True,quote='same',positions=[(0,4),(9,13)])
        data=dict(facts=[item],rows=[item])
        self.assertEqual(focus_quality(text,cue,data),
            dict(quoted=1,located=1,unique=False,covers=True))
        with self.assertRaises(ValueError):
            focus_quality(text,dict(cue,end_idx=12),data)

    def test_all_subsets_keep_the_original_question(self):
        from grounding_study.answer_removal import subsets
        doc=dict(text='Test',context={'speaker':'Speaker'},evidence=[
            {'question':'a','answer':'b'},{'question':'c','answer':'d'},{'question':'e','answer':'f'}])
        out=subsets(doc)
        self.assertEqual(len(out),7)
        self.assertEqual(out['except2']['evidence'],doc['evidence'][::2])
        self.assertEqual(out['only3']['evidence'],doc['evidence'][2:])
        self.assertTrue(all(z['context']==doc['context'] for z in out.values()))
        with self.assertRaises(ValueError):
            subsets(dict(doc,evidence=doc['evidence'][:1]))

    def test_leave_one_out_average_weights_cases_equally(self):
        from grounding_study.answer_removal import compare
        def row(answers):
            votes={'all':{'D':'R'}}
            for j,answer in enumerate(answers,1):
                votes['except'+str(j)]={'D':answer}
                votes['only'+str(j)]={'D':'R'}
            return dict(both=[1],neither=list(range(2,len(answers)+1)),votes=votes)
        obj=compare([row('URRRR'),row('RS')],'D','neither')
        self.assertEqual(obj['diff']['change'],0)
        self.assertEqual(obj['diff']['flips'],-.5)
        self.assertEqual(obj['diff']['stops'],.5)
        self.assertEqual((obj['greater'],obj['same'],obj['lower']),(1,0,1))
        self.assertIsNone(compare([],'D','neither'))


class ReportRelease(unittest.TestCase):
    def test_no_local_paths_or_original_document(self):
        from grounding_study.release import no_local_data
        no_local_data('Method conditions, publisher links and paper citations.')
        for private in ['xwechat_'+'files','C:'+'/U'+'sers/example/file',
                        'docs.'+'google.com/document/d/'+'example','access_'+'token=value']:
            with self.assertRaises(ValueError):
                no_local_data(private)

    def test_no_private_view_in_release(self):
        from grounding_study.viewer import render
        from grounding_study.release import page_check
        data=dict(data={k:dict(cases=[dict(i=n,manual='SRRUS') if n<100 else dict(i=n)
                                      for n in range(600)]) for k in ['search','article']})
        self.assertIsNone(page_check(render(data).decode())['private'])
        with self.assertRaises(ValueError):
            page_check(render(data,dict(x=1)).decode())
        with self.assertRaises(ValueError):
            page_check(render(data).decode()+'<script src="online.js"></script>')

    def test_lineage_requires_complete_balanced_pairs(self):
        from grounding_study.lineage import subset
        pairs=[dict(id=str(i),group=i//2,panel='balanced',truth=g,category=kind)
               for i,(g,kind) in enumerate(zip('SRSR',
               ['explicit_s','explicit_r','explicit_s','undetermined'],strict=True))]
        d=subset(pairs,{'D':dict(zip(['0','1','2','3'],'SRSU',strict=True))})
        self.assertEqual(d['all']['D']['n'],4)
        self.assertEqual(d['explicit']['D']['n'],3)
        self.assertEqual(d['explicit_pairs']['D']['n'],2)
        self.assertEqual(d['pending']['D']['missed'],1)


    def test_ranking_equivalence_under_ties_and_swaps(self):
        from itertools import product
        from grounding_study.ordering import grid, dense
        for labels in ('SRRS','RSSR'):
            for seq in product(range(4),repeat=4):
                counts=grid(labels,dense(seq))
                possible=any(''.join('R' if v<=i else 'S' for v in seq)==labels
                             for i in range(-1,4))
                self.assertEqual(counts['separable'],int(possible))
                self.assertEqual(1,sum(counts[k] for k in ('separable','inverted','border')))
            self.assertEqual(grid(labels,'0000')['tie_claim'],2)
            self.assertEqual(grid(labels,'1111')['tie_evidence'],2)
        with self.assertRaises(ValueError):
            dense([2,3,float('nan'),1])
        with self.assertRaises(ValueError):
            grid('SRSR','3021')

    def test_ranking_failure_causes(self):
        from grounding_study.ordering import account
        y='SRRS'
        self.assertEqual(account(y,'3002',y,y),'perfect')
        self.assertEqual(account(y,'3002','UUUU',y),'stop')
        self.assertEqual(account(y,'3002','RRRR','RRRR'),'threshold')
        self.assertEqual(account(y,'0000','RRRR','RRRR'),'order')
        with self.assertRaises(ValueError):
            account(y,'0000',y,y)


class EvidenceForFacts(unittest.TestCase):
    def test_incomplete_joint_verdict(self):
        from grounding_study.atom_eval import combine
        self.assertEqual(combine('SSSS'),'S')
        self.assertEqual(combine('UUUUS'),'U')
        self.assertEqual(combine('ASUR'),'R')
        self.assertEqual(combine('SAXU'),'A')
        self.assertEqual(combine('X'),'U')
        for bad in ('','SSs','0y'):
            with self.assertRaises(ValueError):
                combine(bad)

    def test_text_offsets_and_references(self):
        from grounding_study.atom_input import batch
        body=[dict(code='F001',text='💡 The cat was there, the cat was there.',evidence=[{},{}])]
        good=['F001','The cat','S','support','12','这个位置还有图标。']
        data=batch(1,[good],body)
        self.assertEqual((data[0]['start'],data[0]['end']),(2,9))
        for idx,wrong in [(1,'was'),(1,'The cat '),(4,'-'),(4,'3'),(4,'21'),(4,'11'),(0,'J001')]:
            bad=good.copy()
            bad[idx]=wrong
            with self.assertRaises(ValueError):
                batch(1,[bad],body)

    def test_propositions_have_no_implicit_source_verdict(self):
        from grounding_study.atom_eval import panel
        def v(a,p):
            return dict(agent=a,labels=p*5)
        rows=[dict(truth='R',main=[v('U','S')],extracted=[v('A','U')],
                   reviewed=[v('S','S'),v('U','R')])]
        x=panel(rows,'X')
        self.assertEqual(x['source']['reviewed']['correct'],1)
        self.assertIsNone(x['whole']['reviewed']['decision'])
        self.assertEqual(x['whole']['reviewed']['unsupported_refute'],1)
        self.assertEqual(x['substitution']['missed']['removed'],1)
        self.assertEqual(panel(rows,'read')['whole']['extracted'],{'UA':1})
        self.assertEqual(panel(rows,'read')['whole']['reviewed'],{'UU':1})

    def test_ambiguous_is_not_missing(self):
        from grounding_study.atom_eval import evidence
        scores=evidence([('A','U'),('U','R'),('U','U'),('R','U'),('S','S')])
        self.assertEqual(scores['retained'],1)
        self.assertEqual(scores['agent']['U'],2)
        self.assertEqual(scores['decision']['missed'],1)
        self.assertEqual(scores['decision']['n'],2)


class FiscalControl(unittest.TestCase):
    def test_year_direction_and_exact_amounts(self):
        from grounding_study import ledger as q
        counts=Counter()
        for j in range(12):
            for n in (0,1):
                values=q.make(j,n)
                self.assertEqual(len(values),8)
                for record,y in values.values():
                    self.assertEqual(q.parse(record),y)
                    counts[y]+=1
        self.assertEqual(counts,{'S':48,'R':96,'U':48})

    def test_wrong_unit_and_unrelated_year(self):
        from grounding_study import ledger as q
        cases=q.make(0,0)
        raw=cases['plain0'][0]
        self.assertEqual(q.parse(raw),'S')
        self.assertEqual(q.parse(cases['integer0'][0]),'S')
        self.assertEqual(q.parse(cases['scaled0'][0]),'R')
        self.assertEqual(q.parse(cases['outside0'][0]),'U')
        with self.assertRaises(ValueError):
            q.parse(dict(raw,text=raw['text'].replace('increased','decreased')))
        with self.assertRaises(ValueError):
            q.parse(dict(raw,evidence=raw['evidence']*2))

    def test_grouped_denominators_with_full_recovery(self):
        from grounding_study import ledger as q
        samples=[]
        for j in range(12):
            for i in range(2):
                y={k:v for k,(_,v) in q.make(j,i).items()}
                samples.append(dict(group=j,index=i,truth=y,votes=y))
        r=q.analyse(samples,0)
        self.assertEqual(r['transitions'],dict(eligible=24,integer_S=24,scaled_R=24,
                         outside_U=24,format_changed=0))
        self.assertTrue(all(v['full']==12 and v['both']==24 for v in r['scores'].values()))


class ExtraPackageInvariants(unittest.TestCase):
    def test_public_label_keys_allow_only_defined_categories(self):
        from grounding_study.export import safe
        safe({'balanced':{'R|undetermined':3,'S|explicit_s':6}})
        for leak in [{'R|unpublished':3},{'S|other':'private|text'},{'source_text':'item'}]:
            with self.assertRaises(ValueError):
                safe(leak)

    def test_first_seal_allows_manifest_reference_only(self):
        from grounding_study import release
        notes=release.OUT/'REPRODUCE.md'
        self.assertEqual(release.links(notes,'[Index](manifest.json)'),1)
        with self.assertRaises(ValueError):
            release.links(notes,'[Missing](manifest.not-an-artifact)')

    def test_finite_cell_header_stays_bound(self):
        from grounding_study import release
        from grounding_study.viewer import render
        cases=[dict(i=j,**(dict(manual='RRUUR') if j<100 else {})) for j in range(600)]
        row=dict(truth='R',intact='1',main=[],extracted=[],reviewed=[],note='private')
        data=dict(data={k:dict(cases=cases) for k in ['article','search']},
                  atomic=dict(rows=[row]*60,units={}))
        with self.assertRaises(ValueError):
            release.page_check(render(data).decode())



class RiskProfileTests(unittest.TestCase):
    def test_blocked_by_old_event_count(self):
        from grounding_study.risk_profile import minimum,upper
        from direct_study.metrics import bound
        self.assertIsNone(minimum(200,set(range(8)),set()))
        self.assertEqual(minimum(200,set(range(9)),set()),0)
        self.assertEqual(minimum(200,set(range(9)),set(range(2))),2)
        for i,j in [(0,8),(0,9),(1,1),(9,26),(162,38),(0,200)]:
            self.assertAlmostEqual(upper(i,j,200),bound(i,j,200),places=12)

    def test_fix_new_or_correct_shared_risk(self):
        from grounding_study.risk_profile import minimum
        from direct_study.metrics import bound
        from itertools import combinations
        from functools import lru_cache
        upper=lru_cache(None)(bound)
        for old in [set(range(4)),set(range(10)),set(range(1,16))]:
            for now in [set(range(8)),{0,3,5,7,11,14,19},{10,12,15}]:
                possible=[take for take in range(len(now)+1) for ids in combinations(now,take)
                    if upper(len((now-set(ids))-old),len(old-(now-set(ids))),20)<=0]
                self.assertEqual(minimum(20,old,now),min(possible,default=None))

    def test_count_larger_than_population(self):
        from grounding_study.risk_profile import minimum
        with self.assertRaises(ValueError):
            minimum(1,{'first'},{'second'})


class BlindReview(unittest.TestCase):
    @staticmethod
    def fixture():
        from grounding_study import review_pair as pilot
        raw=[]
        sets=[]
        for i in range(200):
            key='sample'+str(i)
            raw.append(dict(code=key,context={},text='A test only '+str(i)+' </script><b>excluded</b>',
                            evidence=['\U0001f9ed Signal is present. More words here.','Part B for synthetic review.']))
            sets.append(dict(item=key,cases={'focus':key},group='search' if i<100 else 'article'))
        return pilot.arrange(sets,raw)

    @staticmethod
    def form(books,k,n=10):
        from grounding_study import review_pair as pilot
        book=books[k]['form']
        answers=[dict(id=r['id'],whole='S',speech='no',inside='',evidence=['E1'],quote='Signal',
            origin='E1',span=dict(start=2,end=8,text='Signal'),reason='Synthetic testing') for r in book['cases'][:n]]
        return dict(schema=pilot.SCHEMA,role=k,packet=book['packet'],method='blind',at=0,
                    completed=n,kind='first' if n==10 else 'complete',answers=answers)

    def test_aligned_prefix_no_solutions_in_book(self):
        from grounding_study import review_pair as pilot
        docs=self.fixture()
        for part in (0,10):
            aa,bb=[docs[k]['private'][part:part+10] for k in pilot.ROLES]
            self.assertEqual({r['item'] for r in aa},{r['item'] for r in bb})
            self.assertTrue(all(a['item']!=b['item'] for a,b in zip(aa,bb,strict=True)))
            self.assertEqual(Counter(r['group'] for r in aa),dict(article=5,search=5))
        import io
        import zipfile
        for book in docs.values():
            f=book['form']
            self.assertEqual(set(f),{'role','packet','cases'})
            self.assertTrue(all(set(z)=={'id','text','excerpts'} for z in f['cases']))
            html=pilot.build_page(f,pilot.TEMPLATE.read_text('utf8'))
            self.assertNotIn(b'</script><b>excluded',html)
            content=pilot.archive('pilot.html',html)
            with zipfile.ZipFile(io.BytesIO(content)) as arc:
                self.assertEqual(arc.namelist(),['pilot.html'])
                self.assertEqual(arc.read('pilot.html'),html)

    def test_paired_partial_and_whole(self):
        from grounding_study import review_pair as pilot
        books=self.fixture()
        forms=[self.form(books,'B',20),self.form(books,'A')]
        forms[0]['answers'][0]['whole']='R'
        forms[0]['answers'][1].update(speech='yes',inside='U')
        result=pilot.compare(forms,books)
        self.assertEqual(result['n'],10)
        self.assertEqual(result['summary']['whole']['same'],9)
        self.assertEqual(len(result['review']),2)
        self.assertEqual(result['summary']['opposing'],1)
        self.assertEqual(result['summary']['inside']['n'],0)
        self.assertEqual(result['received'],{'A':10,'B':20})
        self.assertNotIn('Synthetic testing',str(result))
        self.assertEqual(pilot.compare([self.form(books,k,20) for k in 'AB'],books)['n'],20)

    def test_reject_foreign_or_unfinished(self):
        from grounding_study import review_pair as pilot
        books=self.fixture()
        orig=self.form(books,'A')
        for fields in (dict(kind='draft'),dict(method=''),dict(answers=[]),dict(packet='not this sample')):
            with self.assertRaises(ValueError):
                pilot.parse(dict(orig,**fields),books)
        with self.assertRaises(ValueError):
            pilot.compare([orig,orig],books)
        with self.assertRaises(ValueError):
            pilot.distinct([('method',1),('method',2)])

    def test_validate_coordinates_and_target(self):
        from grounding_study import review_pair as pilot
        books=self.fixture()
        for fields in (dict(quote='wrong'),dict(origin='E2'),dict(evidence=['none']),
                       dict(reason='  '),dict(speech='yes'),dict(inside='S'),
                       dict(quote='',origin='',span=None),dict(span=dict(start=3,end=9,text='Signal'))):
            corrupted=self.form(books,'B')
            corrupted['answers'][0].update(fields)
            with self.assertRaises(ValueError):
                pilot.parse(corrupted,books)


class DirectionAndRecord(unittest.TestCase):
    @staticmethod
    def example(prev,after):
        return dict(truth='R',views={'focus':dict(whole=prev[0],votes=prev[1]*5),
                                    'pair':dict(whole=after[0],votes=after[1]*5)})

    def test_both_right_reader_direction_changes(self):
        from grounding_study.backing import effects
        rows=[self.example('UR','RR'),self.example('RR','SR'),self.example('AR','RR')]
        v=effects(rows,'focus','D','pair','X')
        self.assertEqual((v['old'],v['new'],v['change']),(3,3,1))
        self.assertEqual((v['kept_gain'],v['kept_loss']),(2,1))
        self.assertEqual(sum(v['fixed'])+sum(v['lost']),0)

    def test_counts_use_the_relevant_material(self):
        from grounding_study.backing import effects
        rows=[self.example(*p) for p in [('US','RR'),('US','UR'),('UU','SR'),('RR','SU'),('AR','RS')]]
        v=effects(rows,'focus','X','pair','X')
        self.assertEqual(v['fixed'],[1,1,1,0])
        self.assertEqual(v['lost'],[1,0,0,1])
        self.assertEqual((v['old'],v['new'],v['change']),(2,3,0))

    def test_reject_invalid_target(self):
        from grounding_study.backing import state
        with self.assertRaises(ValueError):
            state('U',dict(whole='R',votes='RRRRR'),'X')


class LayerScheduling(unittest.TestCase):
    def test_we_always_release_layers(self):
        from types import SimpleNamespace
        from grounding_study.layerwise import stay
        calls=[]
        mod=SimpleNamespace()
        mod._hf_hook=SimpleNamespace(offload=True,io_same_device=False,
            pre_forward=lambda m:calls.append(('load',m._hf_hook.offload)),
            post_forward=lambda m,_:calls.append(('release',m._hf_hook.offload)))
        block=SimpleNamespace(modules=lambda:[mod,object()])
        with self.assertRaises(RuntimeError):
            with stay(block) as n:
                self.assertEqual(n,1)
                self.assertFalse(mod._hf_hook.offload)
                raise RuntimeError('synthetic')
        self.assertTrue(mod._hf_hook.offload)
        self.assertEqual(calls,[('load',True),('release',True)])

    def test_every_quantity_is_exact(self):
        from grounding_study.layerwise import exact
        fixed=dict(lp={'R':-0.4},top_id=1,top_lp=-0.3,hidden_f32='x')
        self.assertTrue(exact(dict(fixed,seconds=88.5),fixed))
        for alt in (dict(lp={'R':-0.400000001}),dict(top_id=2),
                    dict(top_lp=-0.300000001),dict(hidden_f32='y')):
            self.assertFalse(exact(fixed,dict(fixed,**alt)))

    def test_strict_serial_spots(self):
        from grounding_study.layerwise import examples
        docs=[dict(id=i,text='text',evidence=[{'answer':'fact'}])for i in range(420)]
        docs[372]['evidence'][0]['answer']='longer fact'
        spots=examples(docs)
        self.assertTrue(set((0,1,372,419))<=set(spots))
        for first,end in [(2,202),(202,402),(402,419)]:
            self.assertTrue(any(first<=k<end for k in spots))
        self.assertEqual(spots,sorted(set(spots)))

    def test_mismatched_group_is_rejected(self):
        from grounding_study import layerwise as run
        docs=[dict(id=i,text='a',evidence=[{'answer':'b'}])for i in range(5)]
        data=dict(request='a',inputs=run.object_sha(docs),values=[{'id':r['id'],'Q4':{},'R4':{}} for r in docs],
           tokens=[20]*10,index=0,spot={str(k):0.9 for k in run.examples(docs)},utc='current',
           duration=10.0,peak=99,observed='0'*64)
        with TemporaryDirectory() as tmp:
            base=Path(tmp)
            path=base/'chunks'/'000000.json'
            save(path,data,True)
            rec,stats=run.check_groups(docs,base,'a')
            self.assertEqual([v['seconds'] for v in rec],[2]*5)
            self.assertEqual(stats['rows'],5)
            with self.assertRaises(ValueError):
                run.check_groups(docs,base,'b')
            with self.assertRaises(ValueError):
                run.check_groups(docs[::-1],base,'a')



class TransferScheduleTests(unittest.TestCase):
    def test_placement_scoped_and_restored(self):
        from types import SimpleNamespace
        from grounding_study.transport import in_stream
        calls=[]
        def original(module,tensor_name,device,*a,**kw):
            calls.append((device,kw))
            return module
        hooks=SimpleNamespace(set_module_tensor_to_device=original)
        with self.assertRaisesRegex(RuntimeError,'abort'):
            with in_stream(hooks) as n:
                fn=hooks.set_module_tensor_to_device
                for d in (0,'cuda:0','meta','cpu'):
                    self.assertEqual(fn(12,'weight',d,value=1),12)
                fn(10,'a',0)
                self.assertEqual(n[0],2)
                raise RuntimeError('abort')
        self.assertIs(hooks.set_module_tensor_to_device,original)
        self.assertEqual([kw for _,kw in calls],
            [dict(value=1,non_blocking=True,clear_cache=False)]*2+[dict(value=1)]*2+[{}])

    def test_schedule_cannot_override_an_explicit_kwarg(self):
        from types import SimpleNamespace
        from grounding_study.transport import in_stream
        hooks=SimpleNamespace(set_module_tensor_to_device=lambda *a,**kw: None)
        with in_stream(hooks):
            with self.assertRaises(ValueError):
                hooks.set_module_tensor_to_device(None,'weight',0,value=1,non_blocking=False)

    def test_admission_speed_ignores_first_pair_not_other_records(self):
        from grounding_study.transport import qualifies
        g=[dict(moves=4,original=10,fast=9.5,observed='1'*64) for i in range(3)]
        g[0]['fast']=300.
        self.assertTrue(qualifies(g))
        g[2]['fast']+=.01
        self.assertFalse(qualifies(g))
        g[0]['moves']=0
        with self.assertRaises(ValueError):
            qualifies(g)

    def test_paired_output_binding(self):
        from grounding_study.transport import valid_d,ELIGIBLE,D,Q,object_sha
        row=dict(id='one')
        rec=dict(request='a',input=object_sha(row),value=dict(id='one'),moves=3,
                 seconds=1.,reference=0.,trace='6'*64,utc='z')
        self.assertEqual(valid_d(rec,'a',row)['value'],rec['value'])
        for key,x in [('request','b'),('moves',0),('trace',''),('value',dict(id='b'))]:
            with self.assertRaises(ValueError):
                valid_d(dict(rec,**{key:x}),'a',row)
        self.assertFalse(set(ELIGIBLE[D])&{'search','article','matched'})
        self.assertEqual(set(ELIGIBLE[Q])-set(ELIGIBLE[D]),{'search'})



class DescriptiveTransitionsTests(unittest.TestCase):
    def test_shuffle_matches_brute_force(self):
        from itertools import combinations
        from grounding_study.shifts import distribution
        for n in range(9):
            for s in range(n+1):
                for p in range(n+1):
                    counts=Counter(sum((i<s)==(i in yes) for i in range(n))
                                   for yes in combinations(range(n),p))
                    self.assertEqual(distribution(n,s,p),dict(counts))

    def test_shuffle_does_not_move_between_sites(self):
        from grounding_study.shifts import neutral
        self.assertEqual(neutral([(3,3,1),(2,0,2)]),dict(expected=1,low=1,high=1,varying=0))
        self.assertEqual(neutral([(2,1,1)]*2),dict(expected=2,low=0,high=4,varying=4))
        self.assertEqual(neutral([]),dict(expected=0,low=0,high=0,varying=0))
        with self.assertRaises(ValueError):
            neutral([(3,4,1)])

    def test_coverage_is_not_net_accuracy(self):
        from grounding_study.shifts import decomposition
        v=decomposition([('g',*r) for r in ['SUS','RXS','SSU','RUR','SRS','RRU','RSU','RRR']])
        self.assertEqual((v['issued'],v['same'],v['net']),(3,2,1))
        self.assertEqual((v['revoked'],v['lost']),(3,2))
        self.assertEqual(v['table'],{'SS':1,'RS':1,'RR':1})
        self.assertEqual(v['flips'],{'gain':1})
        with self.assertRaises(ValueError):
            decomposition([('group','S','S','')])

    def test_ranking_ties_and_pairs(self):
        from grounding_study.shifts import ordering
        v=[dict(group=i,cluster=i,truth=y,rank=k,x=x)
           for i,y,k,x in [(0,'S',0,'S'),(0,'R',0,'S'),(1,'R',1,'U'),(1,'S',2,'S')]]
        pairs,all_pairs=ordering(v)
        self.assertEqual(pairs,{('same',1):1,('higher',1):1})
        self.assertEqual(all_pairs[True,'score'],3)
        self.assertEqual(all_pairs[False,'score'],2)
        self.assertEqual(all_pairs[True,'n']+all_pairs[False,'n'],8)
        with self.assertRaises(ValueError):
            ordering(v[1:])
        with self.assertRaises(ValueError):
            ordering(v+[v[0]])
        with self.assertRaises(ValueError):
            ordering(v[:-1]+[dict(v[-1],cluster=0)])



class TransferReceiptsTests(unittest.TestCase):
    def test_ordered_checks(self):
        from grounding_study.receipts import series_digest,sha,object_sha
        with TemporaryDirectory() as temp:
            paths=[Path(temp)/f'{i}.bin' for i in (77,9,12,8,55)]
            for i,p in enumerate(paths):
                p.write_bytes(bytes([i])*(i+1))
            self.assertEqual(series_digest(paths),object_sha([sha(p) for p in paths]))
            self.assertNotEqual(series_digest(paths),series_digest(paths[::-1]))
            with self.assertRaises(FileNotFoundError):
                series_digest(paths+[Path(temp)/'missing'])



class WorkerSchedulingTests(unittest.TestCase):
    class Device:
        def __init__(self,ac=1,saver=0,prior=0,enabled=1):
            self.ac,self.saver,self.prior,self.enabled=ac,saver,prior,enabled
            self.calls=[]

        def GetSystemPowerStatus(self,data):
            data[0],data[3]=self.ac,self.saver
            return 1

        def GetThreadInformation(self,h,k,data,n):
            data[1]=self.prior
            return 1

        def SetThreadInformation(self,h,k,data,n):
            self.calls.append((h,k,tuple(data)))
            return self.enabled

    def test_default_and_explicit_thread_settings(self):
        from grounding_study.worker import scheduling
        for dev in [self.Device(ac=0),self.Device(ac=255),self.Device(saver=1),self.Device(prior=1)]:
            with scheduling(dev,20) as active:
                self.assertFalse(active)
            self.assertEqual(dev.calls,[])
        dev=self.Device(enabled=0)
        with scheduling(dev,21) as active:
            self.assertFalse(active)
        self.assertEqual(len(dev.calls),1)

    def test_restores_even_on_failure(self):
        from grounding_study.worker import scheduling,launch
        dev=self.Device()
        with self.assertRaisesRegex(ValueError,'failed'):
            with scheduling(dev,50) as active:
                self.assertTrue(active)
                raise ValueError('failed')
        self.assertEqual(dev.calls,[(50,3,(1,1,0)),(50,3,(1,0,0))])
        with self.assertRaises(ValueError):
            launch(['candidate','select'])



class LocalArticleLinksTests(unittest.TestCase):
    def test_cross_document_section(self):
        from unittest.mock import patch
        from grounding_study import release
        with TemporaryDirectory() as d:
            folder=Path(d)
            here=folder/'summary.md'
            (folder/'cases.md').write_text('### B16\n',encoding='utf8')
            with patch.object(release,'ROOT',folder):
                self.assertEqual(release.links(here,'[See](cases.md#b16)'),1)
                with self.assertRaises(ValueError):
                    release.links(here,'[Incorrect](cases.md#b17)')
                with self.assertRaises(ValueError):
                    release.links(here,'[Invalid](../cases.md#b16)')



class SimultaneousRiskTests(unittest.TestCase):
    def test_small_sets_match_enumeration(self):
        from itertools import combinations
        from grounding_study.distance import joint,upper
        def brute(base,v,cap):
            for n in range(len(v),-1,-1):
                for keep in combinations(v,n):
                    a=set(keep)
                    if len(a)<=cap and all(len(a)<=len(b) and
                            upper(len(a-b),len(b-a),200)<=0 for b in base):
                        return len(v)-len(a)
            return None
        pool=set(range(9))
        for n in [1,2,7,10,15,19]:
            for cap in (0,4,7,20):
                old=[set(range(n)),set(range(3,n+5))]
                self.assertEqual(joint(200,old,pool,cap),brute(old,pool,cap))

    def test_individual_risk_minima_can_disagree(self):
        from grounding_study.distance import joint
        from grounding_study.risk_profile import minimum
        base=[set(range(11)),set(range(11,22))]
        now=set(range(5))|set(range(11,16))
        result=joint(200,base,now,20)
        self.assertIsNotNone(result)
        self.assertGreater(result,max(minimum(200,b,now) for b in base))
        self.assertIsNone(joint(200,[set(),set()],set(),20))



class DistinctCornerTests(unittest.TestCase):
    def test_corner_orientation(self):
        from grounding_study.crosscheck import METHODS,neighborhood
        def vote(x,n):
            return ''.join(n if key=='N' else x for key in METHODS)
        rows=[dict(group=7,i=0,truth={'a':'R','b':'S'},votes={'a':vote('S','U'),'b':vote('S','S')}),
              dict(group=7,i=1,truth={'a':'S','b':'R'},votes={'a':vote('R','S'),'b':vote('R','U')})]
        self.assertEqual(neighborhood(rows),dict(neighbors={'SR':1},readers={'US':1},
                                                 neutral={'RR':1,'RS':1}))
        with self.assertRaises(ValueError):
            neighborhood(rows[:1])
        with self.assertRaises(ValueError):
            neighborhood(rows+rows)



class UnitRepresentationTests(unittest.TestCase):
    def test_convert_written_amount_and_reject_unspecified_changes(self):
        from grounding_study.formats import convert_one
        pairs=[('at 300,000 meters in 2015','at 300 kilometers in 2015'),
               ('exactly 330 meters','exactly 0.330 kilometers'),
               ('294000 kilograms','294 metric tons'),
               ('74 kilometers','74 kilometers')]
        for s,t in pairs:
            self.assertEqual(convert_one(s),t)
            self.assertEqual(convert_one(t),t)
        for text in ('5,0 meters','no quantity','-4 meters','12 meters and 40 kilometers','0 kilograms'):
            with self.assertRaises(ValueError):
                convert_one(text)

    def test_exhaustive_text_readback(self):
        from grounding_study import formats as f
        docs=set()
        for i in range(24):
            a=f.cases(i,True)
            b=f.cases(i,False)
            self.assertEqual(set(a),set(b))
            for key in a:
                (u,v),x=a[key]
                (w,z),y=b[key]
                self.assertEqual(v,z)
                self.assertEqual({x,y},{'U'} if key.startswith('outside') else {'R','S'})
                self.assertEqual(x,f.answer(u,v))
                self.assertEqual(y,f.answer(w,z))
                docs.update([(u,v),(w,z)])
            self.assertEqual(a['literal'][1],'R')
            self.assertEqual(a['LL_high'][1],'S')
            self.assertEqual(a['LG_low'][0][1].replace(',',''),a['LP_low'][0][1])
            self.assertEqual(f.convert_one(b['literal'][0][1]),b['decimal'][0][1])
        self.assertEqual(len(docs),1152)

    def test_subject_year_and_arithmetic(self):
        from grounding_study.formats import answer,render
        a,b=render(0,True,True,'P','L')
        self.assertEqual(answer(a,b),'S')
        self.assertEqual(answer(a,b.replace('2001','2012')),'U')
        self.assertEqual(answer(a,b.replace('Amber Quay','Rose Cliff')),'U')
        self.assertEqual(answer(a,b.replace('metric tons','kilograms')),'R')
        self.assertEqual(answer(a.replace('at least','less than'),b),'R')
        with self.assertRaises(ValueError):
            answer(a,b.replace('metric tons','kilometers'))

    def test_summary_has_no_label_shortcut(self):
        from grounding_study import formats as f
        rows=[]
        for flag in (True,False):
            truth={k:v[1] for k,v in f.cases(1,flag).items()}
            rows.append(dict(group='x',truth=truth,votes={k:'U'*len(f.METHODS) for k in truth}))
        s=f.summary(rows,'X')
        self.assertEqual(s['scores']['LP']['correct'],0)
        self.assertEqual(s['scores']['outside_G']['perfect'],1)
        self.assertEqual(s['changes']['LL_high_literal']['both'],0)
        for r in rows:
            r['votes']={k:y*len(f.METHODS) for k,y in r['truth'].items()}
        s=f.summary(rows,'X')
        self.assertEqual(s['scores']['PL']['perfect'],1)
        self.assertEqual(s['changes']['LL_high_literal']['both'],2)
        self.assertEqual(s['changes']['literal_decimal']['changed'],0)



class RepresentationReplayTests(unittest.TestCase):
    def test_independent_reconstruction_detects_damage(self):
        from unittest.mock import patch
        from grounding_study import crosscheck as cc, formats as f
        rows=[]
        for j in range(24):
            for above in (False,True):
                data=f.cases(j,above)
                rows.append(dict(group=str(j),axis='mass' if j<12 else 'distance',edge=j%3==0,
                    above=above,truth={k:y for k,(_,y) in data.items()},
                    votes={k:('S' if above else 'U')*15 for k in data}))
        summary={scope:{m:f.summary([r for r in rows if scope=='all' or r['axis']==scope],m)
                  for m in cc.METHODS} for scope in ('all','mass','distance')}
        with patch.object(cc,'fetch',return_value=dict(rows=rows,summary=summary)):
            cc.verify_formats()
            summary['mass']['C']['scores']['GL']['correct']+=1
            with self.assertRaises(ValueError):
                cc.verify_formats()
