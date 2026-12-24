import unittest
from copy import deepcopy

from direct_study.common import T,F,U,QUESTION
from evidence_study import extensions, measure
from evidence_study.piece_data import EMPTY, donors, variations
from evidence_study.piece_score import level, pieces, response, keysets, verify_record


def ev(s):
    return [dict(question=QUESTION,answer=s)]


def packet(tag,n):
    return dict(id=tag,text=tag+' has a bridge.',context={'claim_date':'2020-01-01'},
                evidence=[ev(tag+' example '+str(i))[0] for i in range(n)])


def case(parts=('I','I'),refs=(1,2)):
    values = dict(raw=F,cited=F,empty=U,swap=F,rest=U,only_1=T,only_2=U,without_1=U,without_2=T)
    return dict(case='a',truth=T,relation='S',donor='b',panel='new',n=2,refs=list(refs),single=list(parts),
                results={'D':values,'C':dict(values)})


class Selection(unittest.TestCase):
    def test_minimum_overlap_stays_in_the_panel(self):
        a = {k:dict(x=packet(k,1),panel='new' if k!='d' else 'other') for k in 'abcde'}
        a['e']['panel'] = 'other'
        a['b']['x']['evidence'] = ev('A remarkable bridge')
        r = donors(a)
        self.assertEqual(r['a'],'c')
        self.assertEqual(r['d'],'e')
        self.assertEqual(r['e'],'d')
        with self.assertRaises(ValueError):
            donors({'a':a['a']})

    def test_empty_and_duplicate_views(self):
        row = packet('a',2)
        original = deepcopy(row)
        fields,items = variations(row,[2],ev('donor'))
        self.assertEqual(row,original)
        self.assertIsNone(fields['raw'])
        self.assertEqual(fields['cited'],fields['without_1'])
        self.assertEqual(fields['rest'],fields['only_1'])
        self.assertEqual(items[fields['empty']]['evidence'],EMPTY)
        self.assertEqual(len(items),4)
        for r in items.values():
            self.assertEqual(set(r),set(row))
            self.assertEqual((r['text'],r['context']),(row['text'],row['context']))
        self.assertEqual(variations(row,[],ev('donor'))[0].keys(),{'raw','empty','swap'})
        for refs in ([0],[1,1],[3]):
            with self.assertRaises(ValueError):
                variations(row,refs,ev('donor'))

    def test_single_reference_reuses_original(self):
        r = packet('q',1)
        views,items = variations(r,[1],ev('other'))
        self.assertIsNone(views['only_1'])
        self.assertIsNone(views['cited'])
        self.assertEqual(views['rest'],views['without_1'])
        self.assertEqual(views['rest'],views['empty'])
        self.assertEqual(len(items),2)

    def test_stage_is_temporary(self):
        prior = measure.ALLOWED
        with self.assertRaises(ValueError):
            with extensions.registered('pieces'):
                with extensions.registered('pieces'):
                    pass
        self.assertEqual(prior,measure.ALLOWED)
        with self.assertRaises(ValueError):
            with extensions.registered('../oops'):
                pass


class Scoring(unittest.TestCase):
    def test_level_and_negative_controls(self):
        self.assertEqual(level(case()),'combination')
        self.assertEqual(level(case(('S','R'))),'conflict')
        self.assertEqual(level(case(('A','S'))),'single_suffices')
        self.assertEqual(level(dict(n=1)),'one')
        r = response([case()],'D')
        self.assertEqual(r['swap']['same'],1)
        self.assertEqual(r['empty']['flow']['T']['F']['U'],1)
        self.assertEqual(r['empty']['same'],0)

    def test_consistency(self):
        r = case()
        frame = dict(a=dict(panel='new',truth=T,relation='S',raw=dict(C=F,D=F)),
                     b=dict(panel='new'))
        verify_record(r,frame)
        self.assertEqual(set(keysets(2,r['refs'])),set(r['results']['C']))
        r['results']['C']['rest'] = F
        with self.assertRaises(ValueError):
            verify_record(r,frame)
        for changed in (dict(single=['R']),dict(refs=[]),dict(donor='a'),dict(panel='liar'),dict(note='raw')):
            with self.assertRaises(ValueError):
                verify_record(dict(case(),**changed),frame)

    def test_no_credit_for_accidental_support(self):
        a,b=case(),case(('S','I'))
        r = pieces([a,b],'C')
        self.assertEqual(r['only_individual'],2)
        self.assertEqual(r['one_sufficient_hit'],1)
        self.assertEqual(r['any_drop_hit'],2)
        self.assertEqual(r['drop_uncited_hit'],0)
        self.assertEqual(r['view']['raw']['reading_match'],0)
        a['results']['C']['raw']=T
        b['results']['C']['only_1']=F
        r = pieces([a,b],'C')
        self.assertEqual((r['both'],r['neither']),(1,1))


if __name__=='__main__':
    unittest.main()
