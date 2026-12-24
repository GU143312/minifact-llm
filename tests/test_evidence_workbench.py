"""The editable offline calculator is checked against the Python evaluator, not model scores."""
from dataclasses import asdict
import json
import random
import shutil
import subprocess
import unittest

from direct_study.common import F, T, U, ROOT
from evidence_study.annual import unpack
from evidence_study.arithmetic import verify
from evidence_study.contrasts import data
from evidence_study.workbench import configuration,example,payload


def exercises():
    for x in payload()['presets']:
        yield dict(query=x['query'],observations=x['observations'])
    docs,refs = data('contrast')
    keys = {k['id']:k['query'] for k in refs}
    for doc in docs:
        yield dict(query=keys[doc['id']],observations=[asdict(x) for x in unpack(doc)])
    rnd = random.Random(20261215)
    units = list(configuration())
    for i in range(500):
        mode = rnd.choice(['level','relative','multiple','delta','points'])
        count = mode=='level'
        source = rnd.choice(units)
        dest = source if rnd.random()>.25 else rnd.choice(units)
        requested = {'relative':'%','multiple':'factor','points':'pp'}.get(mode,dest)
        if mode=='points' and rnd.random()<.8:
            source=dest='%'
        def amount():
            return rnd.choice([str(rnd.randrange(-1000,2000))+'/7',str(rnd.randrange(5000))+'.25',
                                '123456789123456789.5','0','-.25','+7'])
        items = [(2021,amount(),dest)]
        if not count:
            items.append((2018,amount(),source))
        if i%5==2:
            items.append((2021,amount(),source))
        direction = -1 if mode in ('delta','points','relative') and i%2 else 1
        d = example(mode,requested,amount(),items,direction)
        q = d['query']
        q['op'] = rnd.choice(['eq','gt','ge','lt','le'])
        q['tolerance'] = '0.05' if q['op']=='eq' and i%2 else '0'
        yield d
    for unit,settings in configuration().items():
        yield example('level',settings['group'],settings['factor'],[(2021,'1',unit)])
    for x in ['0.0000000000000000001','9007199254740993','1/3','.001','123.']:
        yield example('level','m',x,[(2021,x,'m')])


class WorkbenchTests(unittest.TestCase):
    def test_preset_coverage(self):
        items = payload()['presets']
        self.assertEqual(len(items),12)
        self.assertTrue(all(len(x['observations'])<=3 for x in items))

    @unittest.skipUnless(shutil.which('node'),'JavaScript runtime required for calculator parity')
    def test_same_as_python(self):
        rows = list(exercises())
        self.assertEqual(len(rows),877+len(configuration()))
        runner = """
const calc=require('./evidence_study/workbench.js');
const data=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const out=data.rows.map(r=>{
  const result=calc(data.units,r.query,r.observations);
  return [result.verdict,result.reason,result.computed??null];
});
process.stdout.write(JSON.stringify(out));
"""
        encoded = json.dumps(dict(rows=rows,units=configuration()),ensure_ascii=True)
        proc = subprocess.run([shutil.which('node'),'-e',runner],input=encoded,text=True,
                              capture_output=True,timeout=60,cwd=ROOT,encoding='utf-8')
        self.assertEqual(proc.returncode,0,proc.stderr)
        reference = []
        for doc in rows:
            verdict = verify(doc)
            reference.append([{T:'T',F:'F',U:'U'}[verdict['verdict']],verdict['reason'],
                              verdict['trace'].get('computed')])
        for i,(a,b) in enumerate(zip(reference,json.loads(proc.stdout),strict=True)):
            with self.subTest(index=i):
                self.assertEqual(a,b)


    @unittest.skipUnless(shutil.which('node'),'JavaScript runtime required for calendar checks')
    def test_calendar_anchors(self):
        rows = []
        expected = []
        for spoken in (1,2,3,1999,2000,2022,2024,9999):
            for lag in (0,1,2):
                end = spoken-lag
                item = dict(source='relative',spoken=f'{spoken:04}',lag=str(lag),level=True,
                            target='1992',base='1990')
                rows.append(item)
                expected.append([end,None] if end>0 else None)
                for anchor in ('spoken','target'):
                    for years in (1,2,3,5,10,100):
                        start=(spoken if anchor=='spoken' else end)-years
                        rows.append({**item,'level':False,'back':str(years),'anchor':anchor})
                        expected.append([end,start] if 1<=start<end else None)
        normal=dict(source='relative',spoken='2022',lag='1',level=False,base='2018',target='2020',
                    anchor='target',back='3')
        for override in [dict(spoken=''),dict(spoken='0'),dict(spoken='202'),dict(spoken='2022-01-01'),
                         dict(spoken='-100'),dict(source='unknown'),dict(anchor=''),dict(lag=''),
                         dict(lag='-1'),dict(lag='3'),dict(back=''),dict(back='0'),dict(back='1.5'),
                         dict(back='1e3'),dict(back='-2'),dict(anchor='explicit',base='2021')]:
            rows.append({**normal,**override})
            expected.append(None)
        rows.extend([dict(normal,anchor='explicit'),dict(normal,source='manual')])
        expected.extend([[2021,2018],[2020,2018]])
        runner = """
const {resolveYears}=require('./evidence_study/workbench.js');
const rows=JSON.parse(require('node:fs').readFileSync(0,'utf8'));
const value=rows.map(x=>{
  const r=resolveYears(x);
  return r.reason?null:[r.year,r.start??null];
});
process.stdout.write(JSON.stringify(value));
"""
        proc = subprocess.run([shutil.which('node'),'-e',runner],input=json.dumps(rows),text=True,
                              capture_output=True,timeout=60,cwd=ROOT,encoding='utf-8')
        self.assertEqual(proc.returncode,0,proc.stderr)
        self.assertEqual(len(rows),330)
        for i,(actual,target) in enumerate(zip(json.loads(proc.stdout),expected,strict=True)):
            with self.subTest(index=i):
                self.assertEqual(actual,target)


if __name__=='__main__':
    unittest.main()
