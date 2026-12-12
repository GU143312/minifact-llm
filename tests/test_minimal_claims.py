import copy
import unittest
import minimal_claims as m

class MinimalTests(unittest.TestCase):
    def test_repeats_do_not_choose_first(self):
        s='The gate is shut. The gate is shut.';v=m.locate(s,'The gate is shut.')
        self.assertEqual(v['status'],'ambiguous');self.assertIsNone(v['resolved']);self.assertEqual(len(v['candidates']),2)
    def test_offsets_unicode_and_missing(self):
        s='先说 £7，再说 £8。';v=m.locate(s,'£8')['resolved']
        self.assertEqual(s[v['start_idx']:v['end_idx']],'£8');self.assertEqual(m.locate(s,'£ 8')['status'],'missing')
    def test_no_source_bleed(self):
        r=copy.deepcopy(m.CASES[0]);c=m.request(r,'claim');e=m.request(r,'evidence')
        r['evidence'][0]['answer']='POISON';self.assertEqual(m.request(r,'claim'),c)
        r['text']='POISON';r['reference']={};r['evidence'][0]=copy.deepcopy(m.CASES[0]['evidence'][0]);self.assertEqual(m.request(r,'evidence'),e)
    def test_quote_does_not_certify_text(self):
        g={'ended_with_eos':True,'raw_response':'{"facts":[{"text":"Invented assertion","quote":"2020"}]}'}
        p=m.parse(g,m.CASES[0],'claim');self.assertTrue(p['schema_valid']);self.assertEqual(p['facts'][0]['locator']['status'],'unique')
        self.assertNotIn('semantic_correct',p)
    def test_truncation_and_duplicates(self):
        self.assertFalse(m.parse({'ended_with_eos':False,'raw_response':'{"facts":[]}'},m.CASES[0],'claim')['schema_valid'])
        self.assertFalse(m.parse({'ended_with_eos':True,'raw_response':'{"facts":[],"facts":[]}'},m.CASES[0],'claim')['schema_valid'])

if __name__=='__main__':unittest.main()
