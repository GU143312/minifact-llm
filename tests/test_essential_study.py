"""Offline, synthetic invariants. No user submissions, internet or model required."""
import unittest
import importlib.util
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory

from essential_study import prompts, scoring
from essential_study.augment import select
from essential_study.choice import alternative, reduce_choice, verbalize, ROLES
from essential_study.core import doc, opaque, persist, save_group, unique
from essential_study.distractor import locate
from essential_study.enriched import additional
from essential_study.gather import hit, public
from essential_study.independent import prepare, reduce_packet, reduce_codes
from essential_study.intervention import removed, twins
from essential_study.relaxed import relaxed
from essential_study.retrieval import pick
from essential_study.science import arrangements


class NewEvidence(unittest.TestCase):
    def test_original_and_added_answer_locations_are_checked(self):
        from essential_study.conditions import anchor
        texts=[dict(answer='a single sentence'),dict(answer='😀 exact')]
        ref=dict(ref=2,start_idx=2,end_idx=7,quote='exact')
        self.assertEqual(anchor(texts,ref),2)
        for modified in [dict(ref=0),dict(ref=1),dict(end_idx=6),dict(quote='Exact')]:
            with self.assertRaises(ValueError):
                anchor(texts,{**ref,**modified})
        with self.assertRaises(ValueError):
            anchor([dict(answer='a a')],dict(ref=1,start_idx=0,end_idx=1,quote='a'))

    def test_uncertain_reference_is_not_a_substantive_link(self):
        from essential_study.conditions import decisions
        table=decisions([dict(code='U',ref=2),dict(code='R',ref=1)],1,2)
        self.assertTrue(table['points_to_new'])
        self.assertFalse(table['refutes_new'])
        self.assertTrue(table['unresolved_new'])
        self.assertFalse(decisions([],1,2)['parse'])
        with self.assertRaises(ValueError):
            decisions([dict(code='R',ref=3)],1,2)

    def test_both_references_can_point_to_the_same_answer(self):
        from essential_study.conditions import decisions
        tab=decisions([dict(code='S',ref=2),dict(code='U',ref=2)],1,3)
        self.assertTrue(tab['supports_new'] and tab['unresolved_new'])


class ReadableTables(unittest.TestCase):
    def test_binary_table_does_not_double_count_misses_or_discard_unknowns(self):
        from essential_study.audit_tables import csv_checks
        row=dict(panel='news_balanced',condition='lex',endpoint='source',method='K',
                 n='4',support='2',refute='2',insufficient='0',all_missed='2',
                 false_as_true='1',true_as_false='0',unknown='1',invalid='0',
                 insufficient_correct='',correct='2',percent_correct='50.000')
        self.assertEqual(csv_checks([row]),1)
        for items in [[row,row],[dict(row,invalid='1')],[dict(row,false_as_true='3')],
                      [dict(row,percent_correct='66.667')],[dict(row,insufficient_correct='0')]]:
            with self.assertRaises(ValueError):
                csv_checks(items)

    def test_risk_table_has_no_accuracy_or_positive_count(self):
        from essential_study.audit_tables import csv_checks
        row=dict(panel='news_risk',condition='lex',endpoint='source',method='K',
                 n='3',support='0',refute='3',insufficient='0',all_missed='3',
                 false_as_true='1',true_as_false='',unknown='1',invalid='1',
                 insufficient_correct='',correct='',percent_correct='')
        self.assertEqual(csv_checks([row]),1)
        with self.assertRaises(ValueError):
            csv_checks([dict(row,correct='0',percent_correct='0.000')])


class HardVerdicts(unittest.TestCase):
    def test_integer_bounds_match_all_mappings_including_forced_answers(self):
        from itertools import product
        from essential_study.vote_patterns import frontier
        groups={'RR':dict(S=1,R=2),'SU':dict(S=2,R=1),'SR':dict(S=3,R=4),
                'UX':dict(S=2),'UR':dict(R=3)}
        for select in (True,False):
            scenarios=[]
            for pattern in product(*(set(tags) if select else set('SRU') for tags in groups)):
                hits=cost=right=0
                for ans,obs in zip(pattern,groups.values(),strict=True):
                    if ans=='R':
                        hits+=obs.get('R',0)
                        cost+=obs.get('S',0)
                    right+=obs.get(ans,0)
                scenarios.append((hits,cost,right))
            for f in range(9):
                for m in range(11):
                    expected=max((z for z,p,v in scenarios if p<=f),default=None)
                    minimal=min((p for z,p,v in scenarios if z>=10-m),default=None)
                    r=frontier(groups,f,m,select)
                    self.assertEqual((r['max_detected'],r['min_fp_for_miss_limit']),(expected,minimal))
                    self.assertEqual(r['max_correct'],max(t[2] for t in scenarios))

    def test_patterns_depend_on_which_method_issued_each_answer(self):
        from essential_study.vote_patterns import variants
        record=dict(main={'D':'S','C':'R'},transfer=dict(A0='U'),lead={},diverse={},target={})
        a=variants(record)
        b=variants(dict(record,main={'C':'R','D':'S'}))
        c=variants(dict(record,main={'C':'S','D':'R'}))
        self.assertEqual(a,b)
        self.assertNotEqual(a,c)
        self.assertEqual(set(a['same_two']),set(c['same_two']))


class Archive(unittest.TestCase):
    def test_regression_is_a_join_and_strict_cannot_reverse(self):
        from essential_study.regression import combined,CODES
        older={v:'REFUTED' for v in CODES.values()}
        new=dict(P='U',K='S',G='U')
        table=combined(older,new)
        self.assertEqual(table,dict(D='R',C='R',A0='R',A1='R',A2='R',P='U',K='S',G='U'))
        for k in (dict(K='X',G='R'),dict(G='R'),dict(P='?'),dict(key='sensitive')):
            with self.assertRaises(ValueError):
                combined(older,{**new,**k})

    def test_regression_does_not_accept_misaligned_or_missing_swaps(self):
        from unittest.mock import patch
        from essential_study import regression as z
        older={v:'REFUTED' for v in z.CODES.values()}
        a=dict(id='abc',group='x',truth='REFUTED',extra=False,main=older,
               changed=older,changed_overlap=False,review=dict(relation='AMBIGUOUS',reason='ambiguous'))
        v=dict(P='U',K='S',G='U')
        with patch.object(z,'prior',return_value=([a],{})):
            with self.assertRaises(ValueError):
                z.prepare([])
            with self.assertRaises(ValueError):
                z.prepare([dict(main=v)])
            item=z.prepare([dict(main=v,changed=v)])[0]
            self.assertEqual(item['basis'],'A')
            self.assertEqual(item['main'],item['gap'])


class Composition(unittest.TestCase):
    def test_mixture_can_hide_a_reversal(self):
        from essential_study.composition import standardize
        # Counts are (mistakes, total) on each of two subsets of a source.
        table={'a':[(9,10),(72,90)],'b':[(18,90),(1,10)]}
        report=standardize(table)
        self.assertGreater(report['raw']['delta'],0)
        self.assertAlmostEqual(report['by_count'],-.1)
        self.assertAlmostEqual(report['by_overlap'],-.1)
        self.assertEqual(report['n'],200)

    def test_excluded_sites_are_visible_and_single_site_has_no_leave_one_range(self):
        from essential_study.composition import standardize
        table={'a':[(1,2),(0,0)],'b':[(0,2),(1,4)]}
        report=standardize(table)
        self.assertEqual(report['raw']['absent'],[1,4])
        self.assertEqual(report['available']['absent'],[0,2])
        self.assertEqual((report['n'],report['sites'],report['by_count']),(6,1,.25))
        self.assertIsNone(report['both5']['delta'])
        self.assertIsNone(report['leave_one_range'])

    def test_no_common_source_does_not_return_zero(self):
        from essential_study.composition import standardize
        x=standardize({'a':[(1,1),(0,0)],'b':[(0,0),(1,1)]})
        self.assertEqual(x['raw']['delta'],0)
        self.assertIsNone(x['available']['delta'])
        self.assertIsNone(x['by_count'])
        with self.assertRaises(ValueError):
            standardize({'a':[(1,0),(0,1)]})


class Compatibility(unittest.TestCase):
    def test_ceiling_is_conditional_and_keeps_all_unaudited_rows(self):
        from essential_study.compatibility import ceiling
        loose=ceiling('RRSSRR','USURAR',40,20,False)
        strict=ceiling('RRSSRR','USURAR',40,20,True)
        self.assertEqual((loose['whole_correct_at_most'],loose['missed_at_least'],
                          loose['strict_at_least'],loose['fp_at_least']),(38,1,0,0))
        self.assertEqual((strict['whole_correct_at_most'],strict['missed_at_least'],
                          strict['strict_at_least'],strict['fp_at_least']),(36,2,1,1))
        self.assertEqual(strict['miss_slack'],1)

    def test_ambiguous_uses_source_and_budget_is_absolute(self):
        from essential_study.compatibility import ceiling
        r=ceiling('RRRRR','UUUUA',40,20,True)
        self.assertEqual((r['correct_at_most'],r['excess'],r['whole_miss_budget']),(1,1,3))
        self.assertEqual(ceiling('RS','AA',4,2,True)['whole_correct_at_most'],4)

    def test_review_cannot_be_larger_than_its_panel(self):
        from essential_study.compatibility import ceiling
        with self.assertRaises(ValueError):
            ceiling('RSS','USU',6,5,False)


class Adjudication(unittest.TestCase):
    def test_extremes_match_exhaustive_common_adjudication(self):
        from itertools import product
        from fractions import Fraction
        from essential_study.disagreement import range_for,EVENTS
        r=[dict(human=list(v),main={'K':k,'D':d}) for v,k,d in
              zip(['SU','RS','UR','SR','SS','UU','RR'],'SRXRUSS','USUSXUR')]
        for allow in (False,True):
            cases=[set(row['human']) if not allow or len(set(row['human']))==1
                   else set('SRU') for row in r]
            for kind,target in EVENTS.items():
                for base in (None,'D'):
                    value=range_for(r,kind,'K',base,allow)
                    def rate(y,m):
                        rows=[(a,b['main'][m]) for a,b in zip(y,r) if not target or target==a]
                        def error(a,b):
                            return {'correct':a==b,'strict':b=='S','missed':b!='R',
                                    'fp':b=='R','retained':b=='U'}[kind]
                        return Fraction(sum(error(a,b) for a,b in rows),len(rows))
                    scores=[rate(y,'K')-(rate(y,base) if base else 0) for y in product(*cases)]
                    self.assertEqual(Fraction(value['min']['num'],value['min']['den']),min(scores))
                    self.assertEqual(Fraction(value['max']['num'],value['max']['den']),max(scores))

    def test_empty_risk_is_not_zero(self):
        from essential_study.disagreement import range_for
        r=[dict(human=['S','U'],main={'K':'S'})]
        self.assertIsNone(range_for(r,'strict','K')['max'])
        x=range_for(r,'missed','K',allow_third=True)
        self.assertEqual((x['den_min'],x['den_max'],x['min']),(0,1,dict(num=1,den=1)))

    def test_varying_unresolved_labels_cannot_unpair_the_baseline(self):
        from essential_study.disagreement import range_for
        r=[dict(human=['S','R'],main={'K':'S','D':'S'})]
        for k in ('correct','strict','missed','fp'):
            x=range_for(r,k,'K','D')
            self.assertEqual(x['max']['num'],0)
            self.assertEqual(x['min']['num'],0)


class Removal(unittest.TestCase):
    def test_equal_margin_can_hide_new_and_resolved_flips(self):
        rows=[dict(id=i,group=i,truth=y,main=dict(C=y),sham=dict(C=a),gap=dict(C=b))
              for i,(y,a,b) in enumerate(zip('SSRR','SURU','URUX'))]
        result=scoring.removal_contrast(rows)['C']
        x=result['U']
        self.assertEqual((x['gap'],x['sham'],x['added'],x['removed'],x['net']),(2,2,2,2,0))
        self.assertEqual(result['X']['added'],1)
        self.assertEqual(result['X']['removed'],0)
        self.assertEqual(x['interval'],scoring.removal_contrast(rows[::-1])['C']['U']['interval'])
        self.assertEqual(sum(z['net'] for z in result.values()),0)

    def test_no_change_on_one_class_does_not_hide_other_class(self):
        rows=[dict(id=i,group=i,truth=y,main=dict(K=y),sham=dict(K=y),gap=dict(K=w))
              for i,(y,w) in enumerate(zip('SR','UR'))]
        x=scoring.removal_contrast(rows)['K']['U']
        self.assertEqual((x['S']['added'],x['R']['added'],x['interval']),(1,0,[.5,.5]))


class AbstractReading(unittest.TestCase):
    def test_checks_one_based_references_and_reason(self):
        from essential_study.abstract_audit import check
        docs=[dict(number=1,passages=['a','b'])]
        row=dict(number=1,label='U',reason=5,refs=[1,2])
        check([row],docs)
        for patch in (dict(number=9),dict(refs=[]),dict(refs=[0,2]),dict(refs=[1,1]),
                      dict(refs=[3]),dict(reason=1),dict(label='R')):
            with self.assertRaises((RuntimeError,ValueError,AssertionError)):
                check([{**row,**patch}],docs)

    def test_pointing_to_a_passage_need_not_support_a_decision(self):
        from essential_study.abstract_audit import report
        sample=[dict(truth=t,reading=dict(label='U',reason=3,covered=t!='U'),
                main=dict(C='R',K='X')) for t in 'S'*20+'R'*20+'U'*60]
        r=report(sample)
        self.assertEqual(r['by_reference']['S']['covered'],20)
        self.assertEqual(r['by_reference']['S']['same_covered'],0)
        self.assertEqual(r['without_rationale']['C']['R'],{'U':60})
        self.assertEqual(r['without_rationale']['K']['X'],{'U':60})


class Grounds(unittest.TestCase):
    def test_complete_citation_can_be_used_in_the_wrong_direction(self):
        rows=[dict(truth=y,main=dict(K=a),only=dict(K=b),minimum=1,
            cited=dict(K=True),citations=dict(K=1),cover={k:True for k in ['lead','lex','diverse','target']})
            for y,a,b in zip('SSR','SUS','SUR')]
        z=scoring.grounding(rows)['citation']['K']
        self.assertEqual((z['issued'],z['full'],z['with_correct_vote']),(3,3,1))
        self.assertEqual(z['direction']['R'],dict(n=1,main={'S':1},only={'R':1}))


class Rechecks(unittest.TestCase):
    def test_new_false_acceptance_can_leave_correct_total_unchanged(self):
        rows=[dict(id='only',truth='R',main={'K':'U'},augmented={'K':'S'},after='S',content='R')]
        shift=scoring.shift(rows,'main','augmented')
        self.assertEqual(shift['change']['K']['losses'],0)
        self.assertEqual(shift['change']['K']['risk']['missed']['net'],0)
        counts=scoring.audit_risk(rows)['K']
        self.assertEqual(counts['strict']['added'],dict(n=1,after={'S':1},after_content={'SR':1}))
        self.assertEqual(counts['missed']['added']['n'],0)


class ControlRegression(unittest.TestCase):
    def test_classifier_checks_include_the_question_like_research_inputs(self):
        from essential_study.independent import controls,checks,prepare
        docs=controls()[:2]
        cases=checks()
        lookup,_=prepare(docs,{opaque(docs[0]['text']):dict(facts=[])})
        self.assertEqual(set(cases.values()),set(lookup.values()))
        self.assertEqual(len(cases),2)

    def test_reacting_to_a_change_does_not_mean_both_directions_are_right(self):
        rows=[]
        for j,(x,y) in enumerate([('S','U'),('S','R')]):
            for label,z in zip('SR',[x,y]):
                rows.append(dict(id=label+str(j),group=j,truth=label,main={'K':z}))
        metrics=scoring.pairs(rows)['by_method']['K']
        self.assertEqual(metrics['changed'],2)
        self.assertEqual(metrics['both'],1)
        self.assertEqual(metrics['patterns'],{'SR':1,'SU':1})


class ExistingVerdicts(unittest.TestCase):
    def test_extremes_are_tight_for_selecting_whole_answers(self):
        from itertools import product
        from essential_study.selection import counts
        y='SRRSRS'
        choices=['US','RS','SU','RX','SS','RR']
        scores=[]
        for guess in product(*choices):
            flags=[scoring.events(t,z) for t,z in zip(y,guess)]
            scores.append((sum(t==z for t,z in zip(y,guess)),*(sum(c) for c in zip(*flags))))
        rows=[dict(truth=t)for t in y]
        out=counts(rows,choices)
        ideal=tuple(out[k] for k in ('correct','strict','missed','fp'))
        c,a,b,d=zip(*scores)
        self.assertEqual(ideal,(max(c),min(a),min(b),min(d)))
        self.assertIn(ideal,scores)

    def test_no_accuracy_in_negative_only_extrema(self):
        from essential_study.selection import counts
        out=counts([dict(truth='R')]*3,['SS','SX','RS'],True)
        self.assertEqual(out,dict(n=3,f=3,missed=2,strict=1))

    def test_supplements_and_internal_scores_are_excluded(self):
        from essential_study.selection import profiles
        r=dict(main={'D':'U','C':'U','K':'S'},transfer={'A0':'S'},lead={'D':'R'},
               diverse={'K':'U'},target={'D':'R'},augmented={'K':'X'},q={'K':'X'})
        self.assertEqual(profiles(r),dict(controls={'U'},same_two={'S','U'},
            including_archive={'S','U'},any_search_view={'R','S','U'}))


class RotationStability(unittest.TestCase):
    def test_all_maxima_distinguish_ties_from_genuine_disagreement(self):
        data=[]
        for row in [('S','S','S'),('U','U','S'),('SU','S','US'),('UR','RS','SU')]:
            data.append(dict(maxima={'V':dict(zip('012',row))},
                   orders={'V':''.join(t[0] for t in row)}))
        counts=scoring.order_stability(data,'V')
        self.assertEqual((counts['always_same'],counts['depends_on_ties'],
                          counts['no_common_winner']),(1,1,2))
        self.assertEqual((counts['unique_all'],counts['unique_changed']),(2,1))
        self.assertEqual(counts['tied_rounds'],5)


class Sensitivity(unittest.TestCase):
    def test_singleton_scoring_keeps_original_decision_and_flags_near_ties(self):
        from essential_study.singleton import rescore
        def judge(gap):
            data=dict(S=-1,R=-1-gap,U=-2)
            return rescore([dict(assignment=order,logp=[data[t] for t in order]) for order in ROLES])
        self.assertEqual(judge(1e-8),dict(vote='S',separated='X',orders='SSS'))
        self.assertEqual(judge(0)['vote'],'X')
        self.assertEqual(judge(.5),dict(vote='S',separated='S',orders='SSS'))

    def test_rebatching_shares_denominators(self):
        from essential_study.isolation import summarize
        a,b,c=[dict(V=v,W=v) for v in 'SUR']
        rows=[dict(id=1,truth='R',main=a,single=c,robust=b,single_robust=c,serial_orders={'W':'RSR','V':'RRR'}),
              dict(id=2,truth='R',main=c,single=b,robust=c,single_robust=b,serial_orders={'W':'UUU','V':'SUU'})]
        info=summarize(rows,True)
        self.assertNotIn('correct',info['rebatch']['end']['methods']['W'])
        self.assertEqual(info['rebatch']['change']['V']['risk']['strict']['removed'],1)
        self.assertEqual(info['rebatch']['change']['V']['risk']['missed']['net'],0)
        self.assertEqual(info['independent_orders']['W']['same'],1)


class Extraction(unittest.TestCase):
    def test_duplicate_substring_keeps_all_occurrences(self):
        raw='abc || A word.\nabc || A word.'
        f=prompts.extract_rows('☕🍉abcabc',raw)
        self.assertEqual(f['facts'][0]['positions'],[[2,5],[5,8]])
        self.assertEqual(len(f['facts']),1)
        self.assertFalse(f['clean'])
        self.assertEqual(prompts.spans('ababa','aba'),[[0,3],[2,5]])

    def test_wrong_span_or_truncation_is_not_repaired(self):
        x=prompts.extract_rows('The hall opened in 2020.',
                 '2019 || Earlier.\nhall || It opened.',finished=False)
        self.assertFalse(x['clean'])
        self.assertFalse(x['facts'])
        self.assertFalse(x['rows'][0]['usable'])

    def test_claim_does_not_get_answers(self):
        d=doc('X was last.', ['NEVER_COPY_EVIDENCE'], {'speaker':'UNKNOWN_SPEAKER'})
        d.update(answer='HIDDEN_GOLD',vendor='LABEL')
        self.assertTrue(prompts.messages('extract',d).endswith(d['text']))
        self.assertNotIn('NEVER_COPY_EVIDENCE',prompts.messages('extract',d))
        for mode in ('flat','guided'):
            message=prompts.messages(mode,d,{'facts':[]})
            self.assertIn('NEVER_COPY_EVIDENCE',message)
            self.assertNotIn('HIDDEN_GOLD',message)
            self.assertNotIn('LABEL',message)

    def test_invalid_link_does_not_become_valid_support(self):
        for bad in ('1 S0','1 U2','1 R3','2 S1'):
            z=prompts.decode(bad+'\nALL S',1,2)
            self.assertFalse(z['valid'])
            self.assertEqual(z['vote'],'S')
            self.assertEqual(prompts.reconcile(z,True),'U')
        valid=prompts.decode('1 S1\n2 R1\nALL R',2,1)
        self.assertEqual(prompts.reconcile(valid,True),'R')
        self.assertEqual(prompts.reconcile(valid,False),'U')
        self.assertEqual(prompts.reconcile(prompts.decode('1 S1\n2 U0\nALL S',2,2),True),'U')

    def test_sensitivity_changes_syntax_only(self):
        self.assertEqual(prompts.decode('U',0,1)['vote'],'X')
        self.assertEqual(relaxed('U',0,1,True)['vote'],'U')
        self.assertTrue(relaxed('1 U2\nALL U',1,2,True)['valid'])
        for task in ('1 R4\nALL S','ALL S\nALL R','ALL S','1 S1\nALL U'):
            raw=prompts.decode(task,1,1)
            changed=relaxed(task,1,1,True)
            self.assertEqual(raw['vote'],changed['vote'])
        self.assertEqual(relaxed('ALL S',0,1,False)['vote'],'X')
        self.assertEqual(relaxed('maybe U',0,1,True)['vote'],'X')

    def test_no_article_equality_guessed(self):
        with self.assertRaises(ValueError):
            unique([{'id':'same'},{'id':'same'}])
        with self.assertRaises(ValueError):
            save_group('not_used',{},[dict(id='x',cases={'main':'y'})],False)
        with TemporaryDirectory() as t:
            p=Path(t)/'signed.json'
            a=persist(p,{'tag':1},True)
            self.assertEqual(a,persist(p,{'tag':1},False))
            with self.assertRaises(ValueError):
                persist(p,{'tag':2},True)


class Evidence(unittest.TestCase):
    def test_retrieval_baseline_and_extra_have_identical_budget(self):
        text='Two halls opened north of town on Monday.'
        pool=['On Monday both halls opened.','Garden plants bloomed.','A town north of the river.']
        hints={'facts':[{'proposition':'Halls opened north of town.'}]}
        base=pick(text,pool)
        self.assertEqual(len(base),2)
        self.assertEqual(base[0],pick(text,pool,extract=hints)[0])
        key=opaque(text)
        packet=doc(text,[pool[i] for i in base])
        copies=deepcopy(pool)
        extra,rows=select('news',[packet],{key:dict(text=text,pool=pool,first=base)},{key:hints})
        self.assertNotIn(packet['id'],extra)
        self.assertEqual(rows[0]['mapping']['lex'],packet['id'])
        self.assertEqual(rows[0]['positions']['lead'],base[:1])
        self.assertEqual(copies,pool)
        self.assertEqual(2,len(rows[0]['positions']['target']))

    def test_all_reference_sentences_removed_but_sham_retains_them(self):
        pool=['First word', 'Second word', 'Third word', 'Fourth word', 'Fifth word']
        t=arrangements('Something',pool,[1,3])
        self.assertEqual(len(t['gap']),len(t['sham']))
        self.assertEqual(t['gap'],[0,2,4])
        self.assertTrue(hit(t['sham'],[[1,3]]))
        self.assertFalse(hit([1],[[1,3]]))
        self.assertTrue(hit([1],[[1,3],[1]]))

    def test_unchanged_audit_reuses_original_packet(self):
        d=doc('A statement',['A','B'])
        k=opaque(['packet',d['id']])
        blind=[dict(key=k,text=d['text'],excerpts=['A','B'])]
        before=[dict(i=1,key=k,code='U',reason='gap')]
        revised=[dict(i=1,after='U',content='-',add=[],comment='missing')]
        packets,records=additional(blind,before,revised,[d])
        self.assertFalse(packets)
        self.assertFalse(records[0]['cases'])
        revised[0]['after']='R'
        with self.assertRaises(ValueError):
            additional(blind,before,revised,[d])
        revised[0]['add']=[dict(note='The verdict is true.',url='https://example.org',
                                date='May',org='Test')]
        with self.assertRaises(ValueError):
            additional(blind,before,revised,[d])
        revised[0]['add'][0]['note']='A new record was available.'
        p,r=additional(blind,before,revised,[d])
        self.assertEqual(p[r[0]['cases']['main']]['evidence'][:2],d['evidence'])
        self.assertNotIn('https:',repr(p))

    def test_erasure_keeps_question_exactly_and_does_not_renumber(self):
        materials=[dict(question='When?',answer='🌏 Day 5, month 06.'),dict(question='Who?',answer='Z')]
        masked,r=removed(materials,[(1,'5','5'),(1,'06','06')])
        self.assertEqual(masked[0]['answer'],'🌏 Day […], month […].')
        self.assertEqual(masked[1],materials[1])
        self.assertEqual(masked[0]['question'],'When?')
        self.assertEqual(r[0][0]['start_idx'],6)
        with self.assertRaises(ValueError):
            removed(materials,[(1,'Day','month'),(1,'5','5')])
        with self.assertRaises(ValueError):
            removed(materials,[(1,' ',' ')])
        self.assertEqual(twins(dict(shell='X {} Y',yes='did',no='did not',axis='negation')),
                         {'S':'X did Y','R':'X did not Y'})

    def test_background_ranking_rejects_duplicates(self):
        z=locate('harbour',['a','b'],['harbour arrivals'],'rain yesterday',{'facts':[]})
        self.assertTrue(all(r['any'] for r in z.values()))
        with self.assertRaises(ValueError):
            locate('a',['a','b'],['a'],'c',{'facts':[]})


class Readers(unittest.TestCase):
    def test_rotations_only_help_the_intended_role(self):
        rows=[dict(assignment=role,logp=[0 if t=='R' else -5 for t in role]) for role in ROLES]
        res=reduce_choice(rows)
        self.assertEqual(res['vote'],'R')
        self.assertEqual(res['by_order'],['R']*3)
        self.assertEqual(reduce_choice([dict(assignment=r,logp=[0,-10,-3])
                                       for r in ROLES])['vote'],'X')
        with self.assertRaises(ValueError):
            reduce_choice(rows[:2])

    def test_example_and_optional_hint_only(self):
        d=doc('Original text',['Support'])
        f={'facts':[{'proposition':'Derived text'}]}
        self.assertEqual(alternative('example_R',d,f),
                         prompts.messages('guided',d,f).replace('1 S2','1 R2'))
        self.assertNotIn('Example format:',alternative('without_example',d,f))
        self.assertNotIn('Derived text',verbalize(d,f,'plain','SRU'))
        self.assertIn('Derived text',verbalize(d,f,'hints','SRU'))

    def test_joint_excess_restricts_both_readers(self):
        d=doc('X.',['A','B'])
        vals,plan=prepare([d],{opaque('X.'):dict(facts=[{'proposition':'Y.'}])})
        n=plan[d['id']]
        raw={k:([4,0,-3] if v!='Y.' else [-2,-1,5]) for k,(u,v) in vals.items()}
        self.assertEqual(reduce_packet(n,raw)['I'],'R')
        raw[n['matrix'][0][1]]=None
        raw[n['matrix'][1][0]]=None
        out=reduce_packet(n,raw)
        self.assertEqual(out['used'],[2])
        self.assertEqual(out['top_N'],[2])
        self.assertEqual(out['top_I'],[2])
        raw[n['matrix'][2][1]]=None
        self.assertEqual(reduce_packet(n,raw)['N'],'X')
        self.assertEqual(reduce_packet(n,raw)['I'],'X')

    def test_one_contradiction_suffices(self):
        for votes,want in [(['R','S','U'],'R'),(['S','U'],'U'),(['S','S'],'S'),
                           (['X','S'],'X'),([], 'X')]:
            self.assertEqual(reduce_codes(votes),want)


class Scoring(unittest.TestCase):
    def test_denominators_include_abstentions_and_invalid(self):
        t=scoring.metric(list('RRRRSSU'),list('RSUXRSU'))
        self.assertEqual((t['correct'],t['t'],t['f'],t['u']),(3,2,4,1))
        self.assertEqual((t['strict'],t['missed'],t['fp']),(1,3,1))
        self.assertEqual((t['invalid'],t['abstain'],t['retained']),(1,2,1))
        self.assertNotIn('accuracy',scoring.metric(list('RR'),list('RX'),negative=True))
        with self.assertRaises(ValueError):
            scoring.metric(['A'],['U'])

    def test_move_to_unknown_does_not_resolve_miss(self):
        change=scoring.change(['R','R','S'],['S','U','S'],['U','R','R'])
        self.assertEqual(change['net'],0)
        self.assertEqual(change['risk']['strict']['removed'],1)
        self.assertEqual(change['risk']['missed']['removed'],1)
        self.assertEqual(change['risk']['fp']['new'],1)
        self.assertEqual(scoring.change(['R'],['S'],['U'])['risk']['missed']['net'],0)

    def test_deletion_effect_uses_same_previously_correct_subset(self):
        rows=[dict(id=i,truth=t,main={'K':a},gap={'K':b},sham={'K':c})
              for i,(t,a,b,c) in enumerate(zip('SRRS','SRUS','UUXR','SURR'))]
        d=scoring.deletion(rows,control=True)['removed']['K']
        self.assertEqual(d['original_correct']['n'],3)
        self.assertEqual(d['original_correct']['flipped'],1)
        self.assertEqual(d['original_correct']['unknown'],2)
        self.assertEqual(d['recovered_unknown'],1)

    def test_unmatched_denominators_fail(self):
        r=[dict(id='001',group=1,truth='S',main={'K':'U'})]
        with self.assertRaises(ValueError):
            scoring.pairs(r)
        with self.assertRaises(ValueError):
            scoring.summary(r+r)
        with self.assertRaises(ValueError):
            scoring.summary(r+[dict(id='002',truth='R',main={'D':'S'})])

    def test_portable_output_drops_sensitive_fields(self):
        rows=[dict(id='private_study_id',group='local_tag',text='sensitive',
                   vendor='private_name',truth='R',main={'K':'U'},comments='user reason')]
        result=public({'news':rows,'science':rows})
        self.assertEqual(result['news'],[dict(id=1,group=1,truth='R',main={'K':'U'})])

    @unittest.skipUnless(importlib.util.find_spec('numpy'),'Numerical intervals require numpy')
    def test_exactly_80_fails_and_equal_risk_is_not_proof(self):
        rows=[dict(id=i,group=i//2,truth='SR'[i%2],main={'D':k,'K':k})
              for i,k in enumerate('SRSRSRSRUU')]
        z=scoring.effect(rows,'D','K')
        self.assertEqual(z['candidate']['correct'],8)
        self.assertFalse(z['checks']['accuracy_gt80'])
        self.assertFalse(z['checks']['strict_uncertainty'])
        self.assertEqual(z['pair']['delta_ci95']['accuracy'],[0.,0.])
        self.assertEqual(z['pair']['groups'],5)



class AdditionalDiagnostics(unittest.TestCase):
    def test_two_different_questions_same_evidence(self):
        from essential_study.question import expanded, FOCUS, decisions
        case=doc('The paper says the bridge is closed.', ['A report.','The bridge remains open.'])
        case['truth']='INACCESSIBLE'
        pending=expanded(case,{'facts':[]})
        self.assertEqual(len(pending),12)
        cache={}
        for (task,mode,rotation),(key,text) in pending.items():
            self.assertTrue(text.startswith(FOCUS[task]))
            self.assertEqual(text.count('The bridge remains open.'),1)
            self.assertNotIn(case['truth'],text)
            z='S' if task=='quote' else 'R'
            cache[key]=dict(id=key,logp=[-0.2 if k==z else -3.4 for k in rotation])
        resulting=decisions(cache,pending)
        for m in ['V','W']:
            self.assertEqual(resulting['quote'][m]['vote'],'S')
            self.assertEqual(resulting['content'][m]['vote'],'R')

    def test_ambiguous_target_is_not_an_unknown(self):
        from essential_study.supplement import dual
        a,b=dict(V='S',W='S'),dict(V='R',W='U')
        conditions=dict(quote=a,content=b)
        rows=[dict(audit=dict(after='S',content=target),main=a,augmented=a,
              targets=conditions,new_targets=conditions) for target in ('A','R','U')]
        result=dual(rows)['after']
        self.assertEqual(result['V']['content']['n'],2)
        self.assertEqual(result['V']['quote']['n'],3)
        self.assertEqual(result['V']['both_correct'],1)
        self.assertEqual(result['W']['both_correct'],1)
        self.assertEqual(result['V']['free_correct'],0)

    def test_accuracy_does_not_override_the_two_nested_risks(self):
        from essential_study.supplement import requirements
        base=dict(n=400,t=200,f=200,correct=110,strict=32,missed=141,fp=37)
        trial=dict(n=400,t=200,f=200,correct=218,strict=63,missed=74,fp=88)
        v=requirements(trial,base)
        self.assertEqual((v['minimum_correct'],v['accuracy_gap']),(321,103))
        self.assertEqual((v['strict_gap'],v['missed_gap'],v['fp_gap']),(43,44,51))
        self.assertEqual(v['changes'],103)
        trial.update(correct=325,strict=32,missed=35,fp=40)
        self.assertEqual(requirements(trial,base)['changes'],15)
        self.assertEqual(requirements(trial,base,True)['changes'],12)

    def test_source_matches_are_partitioned_with_abstentions_retained(self):
        from essential_study.coverage import decomposition
        sample=[dict(id=i,truth='R',main=dict(K=k),audit=dict(before=t)) for i,(k,t) in
                enumerate(zip('RRRXU','SRUUA'))]
        counts=decomposition(sample,'main','before')
        self.assertEqual(counts['total']['methods']['K']['correct'],3)
        self.assertEqual(counts['subsets']['agrees']['methods']['K']['correct'],1)
        self.assertEqual(counts['subsets']['opposes']['methods']['K']['correct'],1)
        self.assertEqual(counts['subsets']['U']['methods']['K']['correct'],1)
        self.assertEqual(counts['subsets']['U']['methods']['K']['invalid'],1)

    def test_public_scores_never_contain_text_fields(self):
        from essential_study.release import whitelist,CODES
        rec=dict(group=1,truth='R')
        for arm in ('main','lead','lex','target','diverse'):
            rec[arm]=dict.fromkeys(CODES,'U')
        data={k:[dict(id=i+1,**rec) for i in range(n)] for k,n in [('news',600),('science',260)]}
        whitelist(data)
        data['news'][10]['q']=dict(original='Prose should not be released.')
        with self.assertRaises(ValueError):
            whitelist(data)
        del data['news'][10]['q']
        data['news'][0]['main']=dict(D='S')
        with self.assertRaises(ValueError):
            whitelist(data)


    def test_ceiling_counts_news_cases_instead_of_individual_flags(self):
        rows=[dict(truth='R',q=dict(item_votes='',item_votes2=x),main=dict(K='U',K2='U'))
              for x in ['S','RRS','U']]
        v=scoring.contradictions(rows)
        self.assertEqual(v['strict']['rows'],0)
        self.assertEqual(v['relaxed']['labels']['R']['possible_R'],1)
        self.assertEqual(v['relaxed']['labels']['R']['passed'],0)

    def test_independent_recount_inverts_binomial_by_the_other_tail(self):
        from essential_study.crosscheck import upper, raw_counts
        from direct_study.metrics import bound
        for added,removed,n in [(0,0,20),(1,9,10),(19,1,200),(5,170,200),(197,3,200)]:
            expected=upper(added,n)-(1-upper(n-removed,n))
            self.assertAlmostEqual(bound(added,removed,n),expected,places=10)
        rows=raw_counts('RRRRSSUU','RSUXRSSU')
        self.assertEqual((rows['strict'],rows['missed'],rows['fp'],rows['correct']),(1,3,1,3))

    def test_shortlist_change_limits_the_reachable_accuracy_change(self):
        rows=[dict(id=i,group=i,truth='S',main=dict(P='U'),lead=dict(P='R'),lex=dict(P='U'),
                   diverse=dict(P='U'),target=dict(P=('S' if i else 'U')),
                   same=dict(target=not i,diverse=True,diverse_target=not i))
                   for i in (0,1)]
        measured=scoring.retrieval(rows)
        self.assertEqual(measured['different_packet']['diverse_target'],1)
        self.assertEqual(measured['changes']['diverse_target']['P']['wins'],1)


if __name__=='__main__':
    unittest.main()
