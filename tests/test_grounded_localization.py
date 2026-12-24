import copy
import json
import unittest
from grounded_validation import oracles,localization as method
from model_format_cases import fixtures
import model_format_study as previous


class LocalizationTests(unittest.TestCase):
    def test_baseline_exact_and_only_instruction_changes_for_minimal(self):
        rows,refs=oracles.build()
        self.assertEqual(len(rows),45)
        for row,old in zip(rows,fixtures()[0]):
            self.assertEqual(method.payload(row,'raw'),previous.request(old))
            self.assertEqual(method.payload(row,'minimal'),method.payload(row,'raw'))
        self.assertEqual(method.prompt('raw'),previous.system('semantic',0))
        self.assertEqual(method.prompt('structured'),method.prompt('raw'))

    def test_oracle_has_provenance_without_verdict_or_arithmetic_answer(self):
        rows,refs=oracles.build()
        for row in rows:
            p=method.payload({**row,'expected':'SECRET','reason':'SECRET'},'structured')
            value=json.dumps(p)
            self.assertNotIn('SECRET',value);self.assertNotIn(row['id'],value)
            self.assertNotIn('annotation_provenance',value)
            for word in ('SUPPORTED','REFUTED','NOT_ENOUGH_INFO'):self.assertNotIn(word,value)
            prov=row['evidence_structure']['provenance']
            self.assertEqual(prov['answer_quote'],row['original']['evidence'][0]['answer'])
            self.assertEqual(prov['question_quote'],row['original']['evidence'][0]['question'])
        packets=oracles.evidence_structures('package_contents',0)
        self.assertEqual([x['value'] for x in packets],[9,8,0])
        self.assertNotIn(72,[x['value'] for x in packets])

    def test_critical_missing_bridges_stay_missing(self):
        packets=oracles.evidence_structures('package_contents',2)
        self.assertNotIn('tablets_per_packet',[x['attribute'] for x in packets])
        self.assertEqual(packets[-1]['unit'],'milligram')
        self.assertNotIn('end_date',[x['attribute'] for x in oracles.evidence_structures('event_date',2)])
        self.assertEqual(len(oracles.evidence_structures('percentage_change',2)),1)
        self.assertNotIn('day',oracles.evidence_structures('conjunct_actor_time',2)[1])
        self.assertEqual(oracles.evidence_structures('obligation',2)[0]['modality'],'permitted')
        self.assertNotIn('obligation',oracles.evidence_structures('obligation',2)[0])
        self.assertIsNone(oracles.evidence_structures('conditional_threshold',2)[0]['trials'][1]['pressure'])

    def test_expansion_does_not_modify_source_or_polarity(self):
        rows,refs=oracles.build();before=copy.deepcopy(rows)
        for row,ref in zip(rows,refs):
            method.payload(row,'expanded');method.payload(row,'structured')
            if ref['group']=='strict_count' and ref['variant']==2:
                self.assertIn('July 2036',row['expanded_answer'])
                self.assertIn('no July 2037',row['expanded_answer'])
        self.assertEqual(rows,before)


if __name__=='__main__':unittest.main()
