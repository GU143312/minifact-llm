import unittest
import numpy as np
from direct_study.common import T,F,U
from evidence_study.channels import channels,evidence,joint,movements,vote


class ChannelTests(unittest.TestCase):
    def test_no_vote(self):
        self.assertEqual(vote(2,-1),T)
        self.assertEqual(vote(-2,-1),F)
        self.assertEqual(vote(0,-1),U)
        self.assertEqual(vote(-2,0),U)
        self.assertEqual(joint(.7,.2,False),T)
        self.assertEqual(joint(.2,.7,False),F)
        self.assertEqual(joint(.1,.1,False),U)
        self.assertEqual(joint(.8,.1,True),U)

    def test_linear_decomposition(self):
        block=dict(scores=np.zeros((1,11)),Q4=np.array([[2.]]),R4=np.array([[-3.]]))
        conf={k:dict(mean=[0]*v.shape[1],scale=[1]*v.shape[1]) for k,v in block.items()}
        data=list(channels(block,dict(normalization=conf,beta=[1]*13,intercept=-.75)))
        self.assertEqual(data[0]['values'],[0.,0.,-1.])
        self.assertEqual(data[0]['score'],-1.75)

    def test_fallback_and_contrary_readouts(self):
        a=dict(y=T,C=F,D=U,missing=False,votes=[U,T,U],direct=True,edited=dict(scores4=U,nli=T,hidden=F))
        b=dict(a,direct=False)
        e=evidence([a,b])
        self.assertEqual((e['n'],e['direct'],e['correct_view']),(2,1,1))
        self.assertEqual(e['votes_for_error'],[1,0,0,0])
        self.assertEqual(e['edited_direct']['scores4']['wrong_to_unknown'],1)
        self.assertEqual(e['edited_direct']['nli']['gain'],1)
        self.assertEqual(movements([a,b])['hidden']['fp'],2)


if __name__=='__main__':
    unittest.main()
