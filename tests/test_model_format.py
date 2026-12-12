import copy
import hashlib
import json
import re
import tempfile
import unittest
from collections import Counter
from datetime import datetime
from pathlib import Path
from unittest.mock import patch
import model_format_cases as data
import model_format_study as method
import model_format_runtime as runtime
from semantic_judgment import RELATIONS
from scripts.model_format import conditions,cell_metrics,paired_effect,uncertainty


class ModelFormatTests(unittest.TestCase):
    def test_census_and_no_exact_previous_statement_overlap(self):
        from semantic_robustness_cases import fixtures as previous
        rows,refs=data.fixtures()
        self.assertEqual(len(rows),45)
        self.assertEqual(Counter(r['relation'] for r in refs if r['kind']=='primary'),dict.fromkeys(RELATIONS,12))
        self.assertEqual(Counter(r['relation'] for r in refs if r['kind']=='anchor'),dict.fromkeys(RELATIONS,3))
        self.assertFalse({r['text'] for r in rows}&{r['text'] for r in previous()[0]})
        self.assertEqual(sum(len(conditions(r['kind'])) for r in refs),234)

    def test_only_option_names_change_and_gold_stays_out(self):
        row=data.fixtures()[0][0]
        dirty={**row,'gold':'SECRET','reason':'SECRET','reviewer':'SECRET'}
        payload=method.request(dirty)
        self.assertNotIn('SECRET',json.dumps(payload));self.assertNotIn(row['id'],json.dumps(payload))
        self.assertNotIn('url',json.dumps(payload));self.assertNotIn('untrusted_analysis',payload)
        for rotation in range(3):
            text=method.system('semantic',rotation)
            for letter,(word,relation) in zip('ABC',method.labels('semantic',rotation).items()):
                text=text.replace('\n'+word+':','\n'+letter+':')
            self.assertEqual(text,method.system('letters',rotation))

    def test_invalid_and_truncated_are_not_coerced_to_insufficient(self):
        g={'raw_response':' C\n','ended_with_eos':True}
        self.assertEqual(method.parse(g,'letters',0),'unresolved')
        self.assertEqual(method.parse(g,'letters',1),'supports')
        for raw in ['C because evidence is absent','not_enough_info','', 'D']:
            self.assertIsNone(method.parse({'raw_response':raw,'ended_with_eos':True},'semantic',0))
        self.assertIsNone(method.parse({**g,'ended_with_eos':False},'letters',0))

    def test_explicit_numeric_and_date_references(self):
        groups={r[0]:r for r in data.GROUPS}
        for variant in (0,1):
            a=groups['package_contents'][3][variant]
            packets,items=map(int,re.findall(r'exactly (\d+)',a,re.I))
            self.assertEqual(packets*items==72,variant==0)
            count=int(re.search(r'Exactly (\d+) visitors',groups['strict_count'][3][variant])[1])
            self.assertEqual(count>250,variant==0)
            before,after=map(int,re.findall(r'\d+',groups['percentage_change'][3][variant]))
            self.assertEqual((before-after)*4==before,variant==0)
            pairs=[tuple(map(int,p)) for p in re.findall(r'(\d+)/(\d+)',groups['conditional_threshold'][3][variant])]
            self.assertEqual(all(pressure<20 for temp,pressure in pairs if temp>10),variant==0)
            dates=re.findall(r'on (\d+ June \d{4})',groups['event_order'][3][variant])
            first,last=[datetime.strptime(d,'%d %B %Y') for d in dates]
            self.assertEqual(first<last,variant==0)

    def test_official_checksum_validation_rejects_modified_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp);(folder/'test.json').write_bytes(b'{}');(folder/'test.safetensors').write_bytes(b'abc')
            manifest={'repo_id':runtime.MODEL7['model_id'],'revision':runtime.MODEL7['model_revision'],
                'files':[{'name':'test.json','size':2,'sha256':None,'git_blob_id':hashlib.sha1(b'blob 2\0{}').hexdigest()},
                         {'name':'test.safetensors','size':3,'sha256':hashlib.sha256(b'abc').hexdigest(),'git_blob_id':'unused'}]}
            with patch.object(runtime,'snapshot',return_value=folder):
                self.assertEqual(len(runtime.verify_seven(manifest)),2)
                (folder/'test.safetensors').write_bytes(b'bad')
                with self.assertRaises(ValueError):runtime.verify_seven(manifest)

    def test_paired_changes_count_regressions_and_invalid_predictions(self):
        ledger=[{'expected':'supports','predictions':{'new':'supports','old':None}},
                {'expected':'contradicts','predictions':{'new':None,'old':'contradicts'}},
                {'expected':'unresolved','predictions':{'new':'unresolved','old':'unresolved'}}]
        effect=paired_effect(ledger,'new','old')
        self.assertEqual(effect['corrected'],1);self.assertEqual(effect['harmed'],1);self.assertEqual(effect['net_correct'],0)
        records=[{'id':r['id'],'group':r['group'],'expected':r['relation'],
            'predictions':dict.fromkeys(['3b-letters','3b-semantic','7b-letters','7b-semantic'],r['relation'])}
            for r in data.fixtures()[1] if r['kind']=='primary']
        self.assertTrue(all(v=={'lower':0.,'upper':0.} for v in uncertainty(records).values()))


if __name__=='__main__':unittest.main()
