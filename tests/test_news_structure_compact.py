import copy
import unittest
from news_structure.compact import decode,parse
from news_structure.development import inputs,drafts
from news_structure.engine import evaluate,FIELDS


class CompactTests(unittest.TestCase):
    def test_lossless_wire_roundtrip_of_all_development_structures(self):
        rows={r['id']:r for r in inputs()}
        for r in drafts():
            wire={'C':[],'E':[],'U':r['structure']['unrepresented']}
            for name,side in (('C','claim'),('E','evidence')):
                for f in r['structure'][side]:
                    wire[name].append({'k':[f[k] for k in FIELDS], 'v':[f[k] for k in ('kind','op','value','upper','unit')],
                        's':[[c['source'],c['quote'],c['occurrence']] for c in f['citations']], 'x':f['calculation']})
            self.assertEqual(decode(wire),r['structure'])
            self.assertEqual(evaluate(decode(wire),rows[r['id']]),evaluate(r['structure'],rows[r['id']]))

    def test_missing_slot_rejected_not_defaulted(self):
        for bad in ({'C':[{'k':[],'v':[],'s':[],'x':None}],'E':[],'U':[]},
                    {'C':[],'E':[]},{'C':[{'k':['A']*5,'v':['number','eq','1','','items'],'x':None}],'E':[],'U':[]}):
            with self.assertRaises(ValueError):decode(bad)

    def test_truncated_or_malformed_is_review(self):
        row=inputs()[0]
        for g in ({'ended_with_eos':False,'raw_response':'{}'},{'ended_with_eos':True,'raw_response':'not json'}):
            result=parse(g,row);self.assertIsNone(result['relation']);self.assertTrue(result['status'].startswith('needs_review'))


if __name__=='__main__':unittest.main()
