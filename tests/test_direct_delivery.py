"""Portable cross-checks and tamper tests for the 960 anonymous paired decisions."""
import csv
import importlib.util
from pathlib import Path
import tempfile
import unittest

from direct_study.audit_review import verify
from direct_study.bundle import validate_text
from direct_study.common import REPORT,read
from direct_study.transitions import audit,detail


class Published(unittest.TestCase):
    def test_counts(self):
        data = audit()
        self.assertEqual(data,read(REPORT/'transitions.json'))
        self.assertEqual(data['panels']['liar']['strict_from_deferral'],8)
        self.assertEqual(data['panels']['liar']['strict_from_caught'],6)
        self.assertEqual(data['panels']['quantemp']['strict_from_deferral'],14)
        cues = verify()
        self.assertEqual(cues['liar_plain']['candidate_correct'],36)
        self.assertEqual(cues['liar_cue']['candidate_correct'],18)

    def test_decision_changes(self):
        with (REPORT/'pairs.csv').open(encoding='utf-8-sig') as f:
            rows = [r for r in csv.DictReader(f) if r['panel']=='av']
        chosen = read(REPORT/'selection.json')['plan']['decision']
        metric = read(REPORT/'results.json')['panels']['av']
        rows[0]['linear_score'] = 'nan'
        with self.assertRaises(ValueError):
            detail(rows,metric,chosen)
        rows[0]['linear_score'] = '1.2'
        rows[0]['candidate'] = 'REFUTED'
        with self.assertRaises(ValueError):
            detail(rows,metric,chosen)

    def test_private_material(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp)/'wrong.json'
            file.write_text('{"'+'hidden_'+'f32":"example"}',encoding='utf8')
            with self.assertRaises(ValueError):
                validate_text(file,REPORT)

    @unittest.skipUnless(importlib.util.find_spec('numpy'),'requires numpy')
    def test_portable(self):
        from direct_study.bundle import checks
        self.assertEqual(checks()['pairs'],960)
