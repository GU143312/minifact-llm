import copy
import unittest

from next_eval.common import object_sha
from scripts.report_evidence_selection import validate_agent


def fixture():
    source='Ada did not resign in May.'
    extraction={'accepted':[{'claim':source,'start_idx':0,'end_idx':len(source)}]}
    case={'id':'case','source':source,'evidence':[{'id':'E1','question':'Did Ada resign in May?','answer':'No'}],
          'arms':{'H':{'extraction':extraction,'evidence_review':{'approved':False}},
                  'S':{'extraction':extraction,'selected_evidence':[{'id':'E1','question':'Did Ada resign in May?',
                      'answer':'No','answer_start_idx':0,'answer_end_idx':2}]}}}
    case['input_sha256']=object_sha(case)
    packet={'created_at_utc':'2026-12-01T00:00:00+00:00','cases':[case]}
    judgments={'fact_completeness':'complete','fact_reason':'One stated event is retained.',
               'qualifier_attribution_retention':'retained','qualifier_reason':'Negation and month remain.',
               'evidence_sufficiency':'sufficient','evidence_reason':'The full yes/no QA answers the exact event.'}
    h={**judgments,'evidence_sufficiency':'not_selected','evidence_reason':'Review abstained.'}
    review={'reviewer_type':'agent','status':'complete','packet_sha256':object_sha(packet),
            'completed_at_utc':'2026-12-01T01:00:00+00:00','evaluator':'test agent',
            'model_version_limitation':'fixture, not a scientific result',
            'items':[{'id':'case','input_sha256':case['input_sha256'],'second_pass_note':'Rechecked against QA.',
                      'arms':{'H':h,'S':judgments}}]}
    return packet,review


class PublicationValidationTests(unittest.TestCase):
    def test_separate_denominators_and_no_credit_for_abstained_evidence(self):
        packet,review=fixture()
        result=validate_agent(packet,review)
        self.assertEqual(result['dimensions']['H']['evidence_sufficiency'],{'not_selected':1})
        self.assertEqual(result['dimensions']['S']['fact_completeness'],{'complete':1})
        self.assertEqual(result['provenance']['S_accepted_evidence_spans'],1)
        review['items'][0]['arms']['H']['evidence_sufficiency']='sufficient'
        with self.assertRaisesRegex(ValueError,'Selected/not-selected'): validate_agent(packet,review)

    def test_omitted_cases_or_undocumented_semantic_judgments_rejected(self):
        packet,review=fixture()
        missing=copy.deepcopy(review)
        missing['items']=[]
        with self.assertRaisesRegex(ValueError,'Incomplete/duplicate'): validate_agent(packet,missing)
        review['items'][0]['arms']['S']['qualifier_reason']=''
        with self.assertRaisesRegex(ValueError,'Missing separate'): validate_agent(packet,review)

    def test_bound_packet_cannot_change_after_agent_review(self):
        packet,review=fixture()
        packet['cases'][0]['source']='Ada resigned.'
        with self.assertRaisesRegex(ValueError,'Packet changed'): validate_agent(packet,review)

    def test_rehashed_bad_span_still_fails_literal_provenance(self):
        packet,review=fixture()
        case=packet['cases'][0]
        case['arms']['S']['selected_evidence'][0]['answer_end_idx']=1
        case['input_sha256']=object_sha({k:v for k,v in case.items() if k!='input_sha256'})
        review['items'][0]['input_sha256']=case['input_sha256']
        review['packet_sha256']=object_sha(packet)
        with self.assertRaisesRegex(ValueError,'QA span mismatch'): validate_agent(packet,review)


if __name__=='__main__': unittest.main()
