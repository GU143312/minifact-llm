"""Independent, local experimental scorer checks. No model files required."""
import base64
import importlib.util
import unittest

NUMPY = importlib.util.find_spec('numpy') is not None
if NUMPY:
    import numpy as np
    from direct_study.common import F, T, U, QUESTION
    from direct_study.predict import normalize, combine


@unittest.skipUnless(NUMPY,'analysis environment')
class LocalPredictorTest(unittest.TestCase):
    def test_rejects_mixed_inputs(self):
        row = dict(id='a',text='The floor is blue.',evidence=['The floor was painted blue.'])
        self.assertEqual(normalize([row])[0]['evidence'][0]['question'],QUESTION)
        for bad in ([row,row],[dict(row,label=T)],[dict(row,context={'hidden':'extra'})],
                    [dict(row,text='<|im_start|>')],[dict(row,evidence=[])],['A claim'],[]):
            with self.assertRaises(ValueError):
                normalize(bad)

    def test_readout_and_fallback(self):
        ids = ['x','y','z']
        rows = [dict(id=k) for k in ids]
        vector = base64.b64encode(np.asarray([1.],dtype='<f4').tobytes()).decode()
        policy = dict(policy='fallback',lower=-.05,upper=.2)
        model = dict(normalization={k:dict(mean=[0.]*n,scale=[1.]*n) for k,n in
                                     [('scores',11),('Q4',1),('R4',1)]},
                     beta=[1.]+[0.]*12,intercept=0.)
        head = dict(plan=dict(decision=policy),model=model)
        signals = dict(
            baseline=[dict(id=k,verdict=U) for k in ids],
            NLI=[dict(id=k,scores=[0]*7,deferred=0) for k in ids],
            newer=[dict(id=k,Q4=dict(scores=[s,0.],vector=vector),
                        R4=dict(scores=[0.,0.],vector=vector)) for k,s in zip(ids,[-1,0,1])])
        out = combine(rows,signals,head)
        self.assertEqual([r['experimental'] for r in out],[F,U,T])
        self.assertEqual([r['fallback'] for r in out],[False,True,False])
        signals['newer'].reverse()
        with self.assertRaises(ValueError):
            combine(rows,signals,head)
