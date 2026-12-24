"""Test the fixed attribution rule without any study data."""
import unittest

from direct_study.common import F,T,U
from evidence_study.unanimity import link,panel


def example(z,v):
    return dict(case='a',score=z,bias=0,values=[0,0,z],votes=[v]*3,missing=False)


class AgreementTests(unittest.TestCase):
    def test_direct_and_fallback(self):
        for z,want in [(-.05,T),(-.04,F),(0,F),(.2,F)]:
            self.assertEqual(link(example(z,T),T,F,F,'test')['amended'],want)
        self.assertEqual(link(example(.2,F),F,T,T,'test')['amended'],T)
        self.assertEqual(link(example(.2001,F),F,T,T,'test')['amended'],F)

    def test_cant_turn_unavailable_reading_into_agreement(self):
        base = example(-1,T)
        with self.assertRaises(ValueError):
            link(dict(base,missing=True),T,F,F,'test')
        for votes in ([T,T,U],[T,F,T],[U,U,U]):
            self.assertIsNone(link(dict(base,votes=votes),T,F,F,'test')['unanimous'])

    def test_changes_in_both_directions(self):
        rows = [link(dict(example(z,v),case=str(i)),y,U,c,'source')
                for i,(z,v,y,c) in enumerate(((-1,T,T,F),(-2,T,F,F),(.5,F,F,T),(.6,F,T,T)))]
        table = panel(rows)
        self.assertEqual(table['original'],table['amended'])
        for k in ('agree_T','agree_F'):
            self.assertEqual(table[k]['opposite'],2)
            self.assertEqual(table[k]['matches_label'],1)
            self.assertEqual(table[k]['edits']['hidden'],{U:2})

    def test_replay(self):
        with self.assertRaises(ValueError):
            link(dict(example(-1,T),values=[1,1,1]),T,T,F,'test')
        with self.assertRaises(ValueError):
            link(example(-1,T),T,T,U,'test')


if __name__=='__main__':
    unittest.main()
