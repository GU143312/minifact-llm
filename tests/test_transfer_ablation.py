"""Portable replay of developer choices. Uses only data released in the repository."""
import unittest

from direct_study.common import read,sha
from transfer_study.ablation import REPORT,replay,summary


class DevelopmentReplay(unittest.TestCase):
    def test_all_fifteen_methods(self):
        self.assertEqual(replay(),read(REPORT/'development_ablation.json'))
        self.assertEqual(len(read(REPORT/'development.json')['results']),15)

    def test_disallow_extra_fields(self):
        cases = read(REPORT/'development_scores.json')
        cases[-1]['source'] = 'unexpected'
        with self.assertRaisesRegex(ValueError,'fields'):
            summary(cases,read(REPORT/'development.json'),sha(REPORT/'development.json'))

    def test_disagreeing_scores(self):
        cases = read(REPORT/'development_scores.json')
        with self.assertRaisesRegex(ValueError,'counts'):
            summary([dict(r,joint=-10.) for r in cases],read(REPORT/'development.json'),
                    sha(REPORT/'development.json'))
