import unittest
import torch
from runtime_sdpa_math import precision_context,load

def flags():
    c=torch.backends.cuda
    return (c.math_sdp_enabled(),c.flash_sdp_enabled(),c.mem_efficient_sdp_enabled(),c.cudnn_sdp_enabled(),
        c.fp16_bf16_reduction_math_sdp_allowed(),c.matmul.allow_bf16_reduced_precision_reduction)

class MathRuntimeTests(unittest.TestCase):
    def test_context_selects_math_and_restores(self):
        before=flags()
        with precision_context():self.assertEqual(flags(),(True,False,False,False,False,True))
        self.assertEqual(flags(),before)
    def test_exception_restores_backend_state(self):
        original=flags();c=torch.backends.cuda
        try:
            c.allow_fp16_bf16_reduction_math_sdp(True)
            c.matmul.allow_bf16_reduced_precision_reduction=False
            before=flags()
            with self.assertRaisesRegex(RuntimeError,'probe'):
                with precision_context():
                    self.assertEqual(flags(),(True,False,False,False,False,True))
                    raise RuntimeError('probe')
            self.assertEqual(flags(),before)
        finally:
            c.allow_fp16_bf16_reduction_math_sdp(original[4])
            c.matmul.allow_bf16_reduced_precision_reduction=original[5]
    def test_requires_explicit_configuration_before_loading(self):
        with self.assertRaisesRegex(ValueError,'Explicit'):
            with load({'dtype':'bfloat16','attention_implementation':'sdpa'},None):pass

if __name__=='__main__':unittest.main()
