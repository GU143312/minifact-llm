"""No real benchmark content, network or model needed."""
import json
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile
from contextlib import redirect_stdout
from io import StringIO

from direct_study.review import build, check_submission, payload, render


class FormTest(unittest.TestCase):
    def setUp(self):
        self.items = [dict(id=f'V{i:03d}',text='The hall is open </script> at noon.',context={},
                           evidence=[dict(question='',answer='Schedule')],batch=int(i>=12))
                      for i in range(18)]
        self.a,self.b = [payload(self.items,x) for x in 'AB']

    def test_hidden_and_escape(self):
        self.assertNotEqual(self.a['key'],self.b['key'])
        self.assertNotEqual(self.a['items'],self.b['items'])
        self.assertEqual({r['id'] for r in self.a['items']},{r['id'] for r in self.b['items']})
        src = render(self.a).decode('utf8')
        body = src.split('<script id="content" type="application/json">')[1].split('</script>')[0]
        self.assertEqual(json.loads(body),self.a)
        self.assertNotIn('</script>',body)
        with self.assertRaises(ValueError):
            payload([dict(self.items[0],verdict='SUPPORTED')],'A')
        with self.assertRaises(ValueError):
            payload([dict(self.items[0],context=dict(label='REFUTED'))],'A')

    def test_submission_core(self):
        response = dict(version=1,key=self.a['key'],reviewer='A',origin='independent',answers={
            row['id']:dict(relation='support',evidence=['E1'],issues=[],reason='Opening hours match.',cue=False)
            for row in self.items if row['batch']==0})
        self.assertEqual(len(check_submission(self.a,response)),12)
        with self.assertRaises(ValueError):
            check_submission(self.a,response,include_extra=True)
        with self.assertRaises(ValueError):
            check_submission(self.b,response)
        response['answers']['V000']['evidence']=['E2']
        with self.assertRaises(ValueError):
            check_submission(self.a,response)
        response['answers']['V000'].update(evidence=[],relation='insufficient')
        self.assertEqual(len(check_submission(self.a,response)),12)
        response['answers']['V000'].update(issues=['原句不清楚','未见关键差异'])
        with self.assertRaises(ValueError):
            check_submission(self.a,response)

    def test_offline_packages(self):
        with TemporaryDirectory() as temp,redirect_stdout(StringIO()):
            build(self.items,Path(temp))
            build(self.items,Path(temp))
            for path in Path(temp).glob('*.zip'):
                with ZipFile(path) as z:
                    self.assertEqual(set(z.namelist()),{'index.html','README.txt'})
                    self.assertIn(b"connect-src 'none'",z.read('index.html'))
                    self.assertNotIn(b'__PACKET__',z.read('index.html'))
