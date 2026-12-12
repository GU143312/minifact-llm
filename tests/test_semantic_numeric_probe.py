import unittest
from types import SimpleNamespace
import torch

from semantic_numeric_probe import fp32_head, traced_forward, distribution, lp_gap, choose


class Decoder(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.embedding=torch.nn.Embedding(128,8)

    def forward(self,input_ids,**kwargs):
        return SimpleNamespace(last_hidden_state=self.embedding(input_ids))


class Model(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.model=Decoder()
        self.lm_head=torch.nn.Linear(8,128,bias=False)

    def get_input_embeddings(self):
        return self.model.embedding

    def forward(self,input_ids,attention_mask,use_cache,logits_to_keep):
        value=self.model(input_ids)
        return SimpleNamespace(logits=self.lm_head(value.last_hidden_state[:,-logits_to_keep:]))


class NumericProbeTests(unittest.TestCase):
    def test_chunked_reference_matches_dense_and_preserves_weights(self):
        torch.manual_seed(1)
        hidden=torch.randn(3,8).half()
        weights=torch.randn(23,8).half()
        before=weights.clone()
        previous=torch.backends.cuda.matmul.allow_tf32
        try:
            torch.backends.cuda.matmul.allow_tf32=False
            actual=fp32_head(hidden,weights,5)
        finally:
            torch.backends.cuda.matmul.allow_tf32=previous
        expected=torch.nn.functional.linear(hidden.float(),weights.float())
        self.assertTrue(torch.allclose(actual,expected,atol=1e-6,rtol=1e-6))
        self.assertTrue(torch.equal(before,weights))

    def test_hook_capture_preserves_positions_and_does_not_leak(self):
        model=Model().eval()
        logits,hidden=traced_forward(model,[1,2,3],2)
        self.assertEqual(logits.shape,(2,128))
        self.assertTrue(torch.equal(hidden,model.model.embedding(torch.tensor([2,3]))))
        self.assertEqual(len(model.model._forward_hooks),0)
        self.assertEqual(len(model.model._forward_pre_hooks),0)

    def test_distribution_denominator_is_full_vocabulary(self):
        d=distribution(torch.tensor([0.,0.,0.,0.]),[0,1])
        self.assertAlmostEqual(d['candidate_logprobs']['0'],-1.38629436,places=6)
        self.assertEqual(lp_gap(d,d),0)
        self.assertIsNone(choose({'A':-1.,'B':-1.}))
        self.assertEqual(choose({'A':-1.,'B':-2.}),'A')


if __name__=='__main__':
    unittest.main()
