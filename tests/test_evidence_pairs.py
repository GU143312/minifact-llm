"""Public test cases for a narrow grammar, including positive and negative controls."""
from copy import deepcopy
from itertools import permutations
import unittest

from direct_study.common import T,F,U
from evidence_study.binding import check
from evidence_study.reference import check as cross
from evidence_study.reference_examples import EXPECTED,build,cross_examples,review


class EvidencePairsTests(unittest.TestCase):
    def test_inputs_and_expected_results(self):
        self.assertEqual(build()['counts'],{T:15,F:15,U:15})
        for block in review():
            self.assertEqual(len({row['date'] for row in block['examples']}),1)
            for x,expected in zip(block['examples'],EXPECTED,strict=True):
                # The names and record order must carry no information about the target.
                for order in permutations(x['observations']):
                    translated = [dict(r,entity=r['entity'].replace('Linford','Valen').replace(
                        'Whitmere','Coln')) for r in order]
                    y=check(dict(x,observations=translated,
                          text=x['text'].replace('Linford','Valen').replace('Whitmere','Coln')))
                    self.assertEqual(y['verdict'],expected,block['heading'])

    def test_date_changes_one_observation(self):
        row = next(x for x in review() if x['claim'].startswith('Last year,'))['examples'][0]
        for year,answer in ((2021,F),(2022,T),(2023,U)):
            self.assertEqual(check(dict(row,date=f'{year}-06-12'))['verdict'],answer)

    def test_cutoffs(self):
        for block in review():
            x = block['examples'][0]
            # A trailing limitation voids the full-sentence match.
            for tail in (' for visiting students.', ' if subsidies are included.', ' and in 2021.'):
                changed = dict(x,text=x['text'][:-1]+tail)
                self.assertIsNone(check(changed)['verdict'],block['heading'])

    def test_no_invented_reference(self):
        r = deepcopy(review()[0]['examples'][0])
        r['observations'].pop()
        self.assertIsNone(check(r)['verdict'])
        # Supplying a comparison in a different year does not solve the question.
        ref = dict(r['observations'][0],entity='Whitmere',year=2019,value=10)
        r['observations'].append(ref)
        self.assertEqual(check(r)['reason'],'missing_reference_year')
        ref['year']=2020
        self.assertEqual(check(r)['verdict'],T)

    def test_structured_reasons(self):
        self.assertEqual([cross(row)['reason'] for row in cross_examples()],
                         ['consistent','contradiction','different_scope','different_dimensions',
                          'missing_reference_year','nonpositive_base'])


if __name__=='__main__':
    unittest.main()
