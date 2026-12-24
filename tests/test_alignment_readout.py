import copy
import unittest
from itertools import permutations

import numpy as np
from alignment_study import readout
from alignment_study.shared import T, F, U


class ExchangeTests(unittest.TestCase):
    def test_average_every_order(self):
        f = [int((i&2 and not i&1) or (i&4 and i&8)) for i in range(16)]
        direct = {k:0 for k in readout.PARTS}
        for order in permutations(range(4)):
            mask=0
            for j in order:
                new=mask | (1<<j)
                direct[readout.PARTS[j]]+=f[new]-f[mask]
                mask=new
        self.assertEqual(readout.shares(f)['units24'],direct)

    def test_dummy_and_harm(self):
        item=readout.shares([12-4*(i&1) for i in range(16)])
        self.assertEqual(item['units24'], dict(Q=-96,J=0,P=0,D=0))
        with self.assertRaises(ValueError):
            readout.shares([0]*15)

    def test_swap_together(self):
        a=dict(scores=np.zeros((2,11)),Q4='old',R4='old')
        b=dict(scores=np.ones((2,11)),Q4='new',R4='new')
        for q in range(8):
            block=readout.replace(a,b,q)
            self.assertEqual(block['Q4'],block['R4'])
            self.assertEqual(block['Q4']=='new',bool(q&1))
            self.assertEqual(block['scores'].tolist(),
                             [[q&1]*4+[int(bool(q&2))]*2+[int(bool(q&4))]*4+[int(bool(q&2))]]*2)
        self.assertFalse(a['scores'].any())

    def test_totals_and_condition_labels(self):
        a=readout.count([dict(results='F'*8+'U'*8,truth=T,before=False,after=False),
                         dict(results='F'*8+'T'*8,truth=F,before=True,after=False)])
        self.assertEqual(a['same_label']['units24']['D'],-24)
        self.assertEqual(a['T']['units24']['D'],24)
        self.assertEqual(a['U']['units24']['D'],24)
        self.assertEqual(a['F']['units24']['D'],-48)

    def test_endpoints(self):
        x,y={},{}
        for k,(a,b) in readout.VIEWS.items():
            x[k]=[dict(id=i,before=i%2==1,after=False,results='F'*8+'T'*8) for i in range(4)]
            y[k]=[dict(id=i,truth=T if i<2 else F,check=U,**{a:{'C':F},b:{'C':T}}) for i in range(4)]
        self.assertEqual(readout.summarize(x,y)['overlap']['insufficient_T']['n'],2)
        wrong=copy.deepcopy(x)
        wrong['missing'][1]['results']='T'*16
        with self.assertRaises(ValueError):
            readout.summarize(wrong,y)
        wrong=copy.deepcopy(x)
        wrong['focus'][0]['id']=1
        with self.assertRaises(ValueError):
            readout.summarize(wrong,y)


if __name__=='__main__':
    unittest.main()
