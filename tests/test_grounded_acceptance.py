import unittest
from collections import Counter
from grounded_validation import acceptance as a
from grounded_validation.fresh_cases import fixtures
from grounded_validation.stress_cases import build
from grounded_validation.localization import prompt,payload


class AcceptanceTests(unittest.TestCase):
    def test_baselines_identical_and_order_only_changes_label_list(self):
        r=fixtures()[0][0]
        for c in ('raw','minimal'):
            self.assertEqual(a.prompt(c+'-0'),prompt(c))
            self.assertEqual(a.payload(r,c+'-0'),payload({'original':r},c))
        self.assertEqual(len({a.prompt('minimal-'+str(i)) for i in range(3)}),3)

    def test_presentation_preserves_content_and_separates_irrelevant_evidence(self):
        r=fixtures()[0][0];original=a.payload(r,'minimal-0');swapped=a.payload(r,'minimal-answer-first')
        self.assertEqual(original,swapped)
        self.assertNotEqual(list(original['evidence'][0]),list(swapped['evidence'][0]))
        changed=a.transformed(r,'minimal-distractor')
        self.assertEqual(changed['evidence'][:-1],r['evidence']);self.assertEqual(len(r['evidence']),1)

    def test_stress_generator_deterministic_balanced_and_disjoint(self):
        rows,refs=build();self.assertEqual((rows,refs),build())
        self.assertEqual(len(rows),48);self.assertEqual(len({r['id'] for r in rows}),48)
        self.assertEqual(Counter(r['relation'] for r in refs),{'supports':16,'contradicts':16,'unresolved':16})
        self.assertFalse({r['text'] for r in rows}&{r['text'] for r in fixtures()[0]})
        self.assertNotEqual(rows,build(7)[0])


if __name__=='__main__':unittest.main()
