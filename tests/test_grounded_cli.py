import json
import tempfile
import unittest
from pathlib import Path
from scripts.verify_grounded import normalize,run


class GroundedCliTests(unittest.TestCase):
    def test_rules_only_distinguishes_missing_evidence_from_unsupported_input(self):
        rows=[{'text':'Exactly 60 tablets were delivered to Pera centre.','evidence':[{
            'question':'What tablet delivery reached Pera centre?',
            'answer':'Exactly 6 packets of 10-milligram tablets were delivered; tablets per packet are not specified.'}]},
            {'text':'The ship was safe.','evidence':[]}]
        with tempfile.TemporaryDirectory() as folder:
            source=Path(folder)/'in.json';target=Path(folder)/'out.json';source.write_text(json.dumps(rows),encoding='utf8')
            out=run(source,target,True)
            self.assertEqual(out[0]['relation'],'unresolved');self.assertEqual(out[0]['status'],'calculated')
            self.assertIsNone(out[1]['relation']);self.assertEqual(out[1]['status'],'needs_review_out_of_scope')
            with self.assertRaises(ValueError):run(source,target,True)

    def test_metadata_not_forwarded_and_invalid_input_rejected(self):
        r=normalize([{'text':'x','evidence':[],'gold':'SECRET','reason':'SECRET','context':{'speaker':'A','gold':'SECRET'}}])[0]
        self.assertNotIn('SECRET',str(r))
        with self.assertRaises(ValueError):normalize([{'text':'x','evidence':[{'question':'q'}]}])
        with self.assertRaises(ValueError):normalize([{'id':'x','text':'x','evidence':[]},{'id':'x','text':'y','evidence':[]}])


if __name__=='__main__':unittest.main()
