"""Separate the reference month from the publication day, including missing and reordered sources."""
import unittest
from copy import deepcopy

from alignment_study.shared import T,F,U,packet
from alignment_study.vintage import PREFIX
from alignment_study.vintage_reader import decide
from alignment_study.vintage_analysis import results


class DateBinding(unittest.TestCase):
    def setUp(self):
        self.early = '26 November 2024'
        self.late = '27 December 2024'
        self.words = ('Eurostat estimates that 3.5 million persons in the EU, of whom 2.5 million in the '
                      'euro area, were unemployed in October 2024.')
        def source(date, total):
            return (f'Eurostat release dated {date}. Seasonally adjusted unemployment data for October 2024.\n'
                    f'EU | total persons (thousands): {total} | youth persons (thousands): 145\n'
                    f'euro area | total persons (thousands): 2500 | youth persons (thousands): 100')
        self.docs = [source(self.early,3500),source(self.late,3650)]

    def ask(self, date, docs=None, text=None):
        text = text or self.words
        return decide(packet(PREFIX + date + '. ' + text, docs or self.docs))

    def test_follows_date_not_order(self):
        a = self.ask(self.early)
        b = self.ask(self.early, self.docs[::-1])
        self.assertEqual((a['V'], b['V'], self.ask(self.late)['V']), (T,T,F))
        self.assertNotEqual(a['first'], b['first'])
        self.assertEqual(a['latest'], F)

    def test_missing_publication_is_not_counterevidence(self):
        result = self.ask(self.early, self.docs[1:])
        self.assertEqual((result['V'],result['latest']), (U,F))
        self.assertEqual(self.ask(self.late, self.docs[:1])['V'],U)

    def test_untrusted_release_strings(self):
        self.assertEqual(self.ask(self.early,[self.docs[0],self.docs[0]])['V'],U)
        self.assertEqual(self.ask('31 June 2024')['V'],U)
        self.assertEqual(self.ask(self.early, text=self.words.replace('October','June'))['V'],U)

    def test_no_cross_period_mix(self):
        self.assertEqual(self.ask(self.late, text=self.words.replace('3.5','3.65'))['V'],T)
        self.assertEqual(self.ask(self.late, text=self.words.replace('3.5','3.65').replace('2.5','2.7'))['V'],F)

    def test_conjunctions(self):
        rows = []
        for target in ('early','late'):
            for numbers in ('early','late'):
                goal = T if numbers == target else F
                rows.append(dict(original=1,content=numbers,requested=target,truth=goal,
                                 forward={'D':goal},reverse={'D':goal},missing={'D':U}))
        self.assertEqual(results(rows,'D')['all_twelve'],1)
        changed = deepcopy(rows)
        changed[0]['reverse']['D']=F
        a = results(changed, 'D')
        self.assertEqual((a['both_orders'],a['all_twelve'],a['order_changed'],a['both_dates_orders']),
                         (3,0,1,1))
        rows[3]['missing']['D']=F
        self.assertEqual(results(rows,'D')['all_eight'],1)
        self.assertEqual(results(rows,'D')['all_twelve'],0)


if __name__ == '__main__':
    unittest.main()
