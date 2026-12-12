"""Opt-in BF16-weight runtime with explicitly selected FP32 math attention.

Use the returned backend only inside the load() context. This module does not
change production defaults or certify downstream factual-judgment accuracy.
"""
from contextlib import contextmanager
from next_eval.common import require
from model_format_bf16_runtime import load as load_bf16

@contextmanager
def precision_context():
    import torch
    from torch.nn.attention import sdpa_kernel,SDPBackend
    old_math_reduction=torch.backends.cuda.fp16_bf16_reduction_math_sdp_allowed()
    old_gemm_reduction=torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction
    try:
        torch.backends.cuda.allow_fp16_bf16_reduction_math_sdp(False)
        torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction=True
        with sdpa_kernel(SDPBackend.MATH):
            require(torch.backends.cuda.math_sdp_enabled() and not torch.backends.cuda.flash_sdp_enabled() and
                not torch.backends.cuda.mem_efficient_sdp_enabled() and not torch.backends.cuda.cudnn_sdp_enabled(),'MATH-only context failed')
            yield
    finally:
        torch.backends.cuda.allow_fp16_bf16_reduction_math_sdp(old_math_reduction)
        torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction=old_gemm_reduction

@contextmanager
def load(config,offload):
    require(config.get('dtype')=='bfloat16' and config.get('attention_implementation')=='sdpa' and
        config.get('sdpa_backend')=='MATH','Explicit BF16/SDPA/MATH configuration required')
    base,execution,torch=load_bf16({**config,'attention_implementation':'eager'},offload)
    base.model.set_attn_implementation('sdpa')
    require(base.model.config._attn_implementation=='sdpa','SDPA selection failed')
    base.config=dict(config)
    with precision_context():
        execution={**execution,'load_attention_implementation':'eager','attention_implementation':'sdpa','sdpa_backend':'MATH',
            'math_reduced_precision':torch.backends.cuda.fp16_bf16_reduction_math_sdp_allowed(),
            'bf16_gemm_reduction':torch.backends.cuda.matmul.allow_bf16_reduced_precision_reduction}
        yield base,execution,torch
