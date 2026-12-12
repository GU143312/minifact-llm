import unittest
from scripts.semantic_followup import parsed, readback_prompt, specs, SELECTED


class FollowupTests(unittest.TestCase):
    def test_mapping_is_exact_and_invalid_answers_are_not_silently_coerced(self):
        self.assertEqual(parsed(' A\n','letter'),'supports')
        self.assertEqual(parsed('C','letter'),'unresolved')
        self.assertEqual(parsed('NOT_ENOUGH_INFO','word'),'unresolved')
        self.assertIsNone(parsed('A because it matches','letter'))
        self.assertIsNone(parsed('unresolved','word'))

    def test_registered_scope_and_readback_have_no_answer_key(self):
        self.assertEqual(len(specs()),18)
        self.assertEqual(len(set(SELECTED)),12)
        for v in ('letter','word'):
            prompt=readback_prompt(v)
            self.assertNotIn('fresh-',prompt)
            self.assertIn('Do not independently fact-check',prompt)


if __name__=='__main__':
    unittest.main()
