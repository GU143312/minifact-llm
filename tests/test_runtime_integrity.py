import json
import unittest
import runtime_integrity as r

class IntegrityTests(unittest.TestCase):
    def test_exact_copy_rejects_numeric_mutation(self):
        self.assertFalse(r.evaluate('{"copy":"2225"}',True,'2025')['exact_copy'])
        self.assertTrue(r.evaluate('{"copy":"2025"}',True,'2025')['exact_copy'])
    def test_shape_and_completion_fail_closed(self):
        for raw in ('{"copy":"x","copy":"x"}','{"copy":"x","extra":0}','["x"]'):
            self.assertFalse(r.evaluate(raw,True,'x')['exact_copy'])
        self.assertFalse(r.evaluate('{"copy":"x"}',False,'x')['exact_copy'])
    def test_whitespace_is_data(self):
        self.assertFalse(r.evaluate(json.dumps({'copy':'x '}),True,'x')['exact_copy'])
    def test_single_factor_arms_and_complete_census(self):
        base=r.ARMS['baseline']
        for name,arm in r.ARMS.items():
            if name!='baseline':self.assertEqual(sum(arm[k]!=base[k] for k in base),1)
        s=r.schedule();self.assertEqual(len({(x['case']['id'],x['arm']) for x in s}),16)

if __name__=='__main__':unittest.main()
