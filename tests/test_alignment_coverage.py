"""Lexical residue, protected slots and alternative word orders."""
from unittest import TestCase
from alignment_study.coverage import inspect,resolve

NAMES = {'A':'West Ridge','B':'South Village'}


class CoverageTests(TestCase):
    def test_one_level_and_one_event(self):
        levels = [('West Ridge had 12 deaths in 2022.', 'B'),
                  ('In 2021, West Ridge recorded 12.3 live births per one thousand residents.', 'C'),
                  ('The death rate in South Village was 0.5% in 2019.', 'F'),
                  ('For every ten thousand people, South Village had 19 live births in 2020.', 'G')]
        for text,code in levels:
            self.assertEqual(inspect(text,NAMES),code,text)

    def test_conditions_do_not_silently_disappear(self):
        for suffix in (' in rural homes',' during summer',' except those registered late',
                       ' from road accidents',' to mothers in employment',' on Tuesdays',
                       ' and 1 death',' in West Ridge',' outside the region'):
            self.assertIsNone(inspect('West Ridge had 12 live births in 2022'+suffix+'.',NAMES),suffix)

    def test_unknown_or_nonaffirmative(self):
        for text in ('West Ridge had no live births in 2021.',
                     'West Ridge did not record 12 deaths in 2022.',
                     'In 2022, West Ridge had more than 12 deaths.',
                     'West Ridge had approximately 12 deaths in 2022.',
                     'In 2022, West Ridge had -12 deaths.',
                     'In 2022, West Ridge had 41 deaths per ten thousand adults.',
                     'In 2022, West Ridge had 41 deaths and live births.'):
            self.assertIsNone(inspect(text,NAMES),text)

    def test_reference_not_year_order(self):
        for text,code in [('In 2022, West Ridge had 12 fewer live births than in 2021.','J'),
                          ('Compared with 2022, West Ridge had 12 fewer live births in 2021.','I'),
                          ('The 2021 total for deaths in West Ridge exceeded the 2022 total by 12.','K'),
                          ('Taking 2021 as the reference, deaths in West Ridge were 12 higher in 2022.','L')]:
            self.assertEqual(inspect(text,NAMES),code,text)

    def test_scope_and_direction_interventions_are_distinct(self):
        text = 'In 2022, West Ridge had 12 fewer live births than in 2021.'
        def choices(a,b):
            model = dict(split=dict(choice=a),unchecked=dict(choice=b))
            return {k:v['choice'] for k,v in resolve(text,model,NAMES).items()}
        self.assertEqual(choices('I','I'),dict(split='I',unchecked='I',scope='I',direction='J',both='J',rules='J'))
        self.assertEqual(choices('X','I')['direction'],'X')
        self.assertEqual(choices('I','K')['both'],'X')
