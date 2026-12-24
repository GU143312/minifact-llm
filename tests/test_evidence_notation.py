"""Formatting checks and consequences of holding back a partial match."""
import json
import shutil
import subprocess
import unittest
from itertools import product

from direct_study.common import ROOT
from evidence_study.notation import decimal_string,fragments,inspect,locate
from evidence_study.notation_replay import FILE,read,run


class NotationTests(unittest.TestCase):
    def test_choices(self):
        self.assertEqual(decimal_string('1,250','grouped'),'1250')
        self.assertEqual(decimal_string('1,250','comma'),'1.250')
        self.assertEqual(decimal_string('-1.234,50','comma'),'-1234.50')
        self.assertEqual(decimal_string('+1,234.56','grouped'),'+1234.56')
        self.assertEqual(decimal_string('-.10'),'-.10')
        for source,mode in [('1,250','plain'),('18.7','comma'),('18,75','grouped'),('1.2.3','plain'),
                            ('12,34,567','grouped'),('5e-9','plain'),('1/0','plain'),('1','unknown')]:
            with self.subTest(source=source,mode=mode),self.assertRaises(ValueError):
                decimal_string(source,mode)

    def test_boundary_both_sides(self):
        for mark in ('.',',','’','\u202f','\u00a0',' ','·','٫','٬','，','．'):
            x='📏 78'+mark+'250 m'
            self.assertEqual(list(fragments(x,2,4)),[[2,8]])
            self.assertEqual(list(fragments(x,5,8)),[[2,8]])
            self.assertEqual(list(fragments(x,2,len(x))),[])
            self.assertEqual(list(fragments(x,8,10)),[])
        self.assertEqual(list(fragments('18, 25',0,2)),[])
        self.assertEqual(list(fragments('18. 25',4,6)),[])
        spans = locate('5,10',['ok','3.7'],[dict(type='value',segment=2,claim=[0,1],evidence=[2,3])])
        self.assertEqual([r['field'] for r in spans],['claim','evidence'])
        self.assertEqual([r['number'] for r in spans],[[0,4],[0,3]])
        with self.assertRaises(ValueError):
            list(fragments('5,10',-1,2))

    def test_original_coordinates(self):
        q='Reedmarsh earned less than $ 18,75 million .'
        result=inspect(q,['Reedmarsh earned $ 18.7 million .'])
        self.assertTrue(result['prior'])
        self.assertFalse(result['veto'])
        self.assertEqual(result['reason'],'fragment')
        row=result['fragments'][0]
        self.assertEqual(q[slice(*row['number'])],'18,75')
        self.assertEqual(q[slice(*row['used'])],'$ 18')
        self.assertTrue(inspect(q.replace(',','.'),['Reedmarsh earned $ 18.8 million .'])['veto'])

    def test_known_regression(self):
        run('public')
        v=read(FILE)
        self.assertEqual(sum(r['n'] for r in v['summary'].values()),4448)
        self.assertEqual([r['group'] for r in v['records']],['second','second'])
        for row in v['summary']['second']['methods'].values():
            self.assertEqual(row['held'],2)
            for model in 'DC':
                self.assertEqual(row[model],dict(restore_true=1,miss_again=1,not_enough=0))

    @unittest.skipUnless(shutil.which('node'),'Node.js required for web input validation')
    def test_browser_and_python_notation(self):
        examples = ['','  ','18.75','18,75','18,750','18.750','18,750.13','18.750,13',
                    '2,34,12','3.0.1','1/3','-2/0','1e3','0.','-.7','+,25','-0.10','0,000',
                    '12 300','1,234,567.890','1.234.567,890','9007199254740993.125',
                    '1,2.3','1.',',','0','20%','9'*64,'9'*65,'1,000','–3','12，34']
        values = list(product(examples, ('plain','grouped','comma')))
        code = """
const {decimalString}=require('./evidence_study/workbench.js');
const input=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
process.stdout.write(JSON.stringify(input.map(([v,k])=>{
  try{return decimalString(v,k);}catch{return null;}
})));
"""
        proc=subprocess.run([shutil.which('node'),'-e',code],input=json.dumps(values),
                            capture_output=True,text=True,cwd=ROOT,timeout=60,encoding='utf-8')
        self.assertEqual(proc.returncode,0,proc.stderr)
        for (value,style),js in zip(values,json.loads(proc.stdout),strict=True):
            with self.subTest(value=value,style=style):
                try:
                    result = decimal_string(value,style)
                except ValueError:
                    result = None
                self.assertEqual(result,js)
