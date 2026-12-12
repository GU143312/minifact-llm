import unittest
from news_structure.alignment import decision_label,qualifier_keys,corrected_cells,summarize


class AlignmentTests(unittest.TestCase):
    def test_invalid_json_not_counted_as_ambiguity_detection(self):
        invalid={'status':'needs_review_invalid_json','relation':None}
        semantic={'status':'needs_review_approximation','relation':None}
        self.assertEqual(decision_label(invalid),'execution_failure')
        self.assertEqual(decision_label(semantic),'needs_review')
        m={'ledger':[{'id':'x','reference_relation':'needs_review','predictions':{'direct':'supports','automatic':'needs_review','oracle':'needs_review','hybrid':'supports'}}],
           'structures':{'x':{'automatic':invalid,'oracle':semantic}}}
        corrected=corrected_cells(m)
        self.assertEqual(corrected['cells']['automatic']['draft_agreement'],0)
        self.assertEqual(corrected['cells']['oracle']['draft_agreement'],1)

    def test_missing_fact_still_has_qualifiers_to_score(self):
        fact={'kind':'number','op':'gt','unit':'people','time':'2020','location':'A','attribution':'B',
              'calculation':{'operation':'ratio','from_time':'2019','to_time':'2020'}}
        self.assertEqual(qualifier_keys(fact),['op','unit','time','location','attribution','calculation.operation','calculation.from_time','calculation.to_time'])

    def test_missing_newness_does_not_become_a_second_independent_fact(self):
        amount={'subject':'peers','attribute':'allowance','kind':'number','op':'eq','value':'323','upper':'','unit':'GBP',
            'time':'2020','location':'','attribution':'','calculation':None,'citations':[]}
        newness={**amount,'attribute':'new allowance','kind':'boolean','value':'true','unit':''}
        ref={'id':'x','structure':{'claim':[amount,newness],'evidence':[],'unrepresented':[]},
            'claim_fact_groups':[{'name':'new allowance','core_any':[0],'rows':[0,1],'modifier_rows':[1]}]}
        out={'status':'unverified_structure_decision','structure':{'claim':[amount],'evidence':[]},'spans':[]}
        review={'reviewer_type':'agent','human_confirmed':False,
            'claim_matches':[{'reference_index':0,'automatic_index':0,'retained_qualifiers':['op','unit','time'],'note':'Amount and year captured, newness omitted.'}],
            'claim_unmatched':[],'evidence_matches':[],'evidence_unmatched':[]}
        result=summarize([ref],{'x':out},{'x':review})
        self.assertEqual(result['claim_fact_coverage']['identified'],1)
        self.assertEqual(result['claim_fact_coverage']['total'],1)
        self.assertEqual(result['fully_preserved_claim_facts']['matched'],0)
        self.assertEqual(result['claim_qualifier_retention'],{'retained':3,'total':5})


if __name__=='__main__':unittest.main()
