"""Guards for development-only diagnostics."""
import importlib.util
import unittest
from direct_study.common import F, T, QUESTION
from direct_study.swap import swap


def row(i, narrative):
    return dict(id=str(i), text=['copper red','cerulean sea','iron gray','ivy green'][i%4],
                context={'speaker':'Reporter '+str(i)},evidence=[dict(
                answer='Evidence '+str(i),question=QUESTION if narrative else 'Where?')])


class EvidenceControl(unittest.TestCase):
    def test_derangement(self):
        rows = [row(i,i<4) for i in range(8)]
        moved,pairs = swap(rows)
        self.assertEqual(set(pairs),set(pairs.values()))
        self.assertEqual(pairs,swap(rows[::-1])[1])
        for old,new in zip(rows,moved):
            self.assertEqual(old['text'],new['text'])
            self.assertEqual(old['context'],new['context'])
            self.assertEqual(old['evidence'][0]['question'],new['evidence'][0]['question'])
            self.assertNotEqual(old['evidence'],new['evidence'])
            self.assertEqual(new['evidence'],rows[int(pairs[old['id']])]['evidence'])

    def test_refuse_self(self):
        with self.assertRaises(ValueError):
            swap([row(1,True),row(2,False)])

    @unittest.skipUnless(importlib.util.find_spec('numpy'),'numerical analysis environment')
    def test_word_control(self):
        from direct_study.diagnostics import lexical,naive
        rows = [row(0,True),row(1,True)]*8
        self.assertFalse(lexical(rows[0],'statement') & {'reporter','speaker','evidence'})
        y,_ = naive(rows,[T,F]*8,rows,'statement')
        self.assertEqual(y,[T,F]*8)
