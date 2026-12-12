# Explicit MATH attention runtime

`runtime_sdpa_math.load` is an opt-in runtime context for the local BF16 Qwen
checkpoints. It keeps model weights and revisions unchanged, selects SDPA with
only its MATH backend enabled, and explicitly disables reduced-precision math
attention. This does not change project defaults or constitute fine-tuning.

```python
from pathlib import Path
from next_eval.common import read
from model_format_runtime import MODEL7
from runtime_sdpa_math import load
from source_isolation.generation import emit, build_token_enforcer_tokenizer_data

config = {**read('configs/grounded_v1.json'), **MODEL7,
          'attention_implementation': 'sdpa', 'sdpa_backend': 'MATH'}
with load(config, Path('E:/MiniFact-LLM-runtime/offload/new_math_run')) as (backend, execution, torch):
    tokenizer_data = build_token_enforcer_tokenizer_data(backend.tokenizer)
    result = emit(backend, 'Copy the source exactly.', {'source': 'Year 2025.'},
                  96, tokenizer_data)
    # Save execution and the complete result to the new run's own directory.
```

All inference must occur inside the `with` block. SDPA backend flags and the
two reduction flags changed by this context are restored on normal exit or an
exception. Existing loader behavior for seeds, deterministic settings and TF32
is retained; this is not a promise to restore every global PyTorch setting.

For a 3B/7B task comparison, both models must use the same declared attention
policy. Do not silently mix old eager runs with new MATH runs. Prior experiments
remain preserved and should be described by their actual runtime configuration.

Exact copying is a runtime health check. It does not certify independent fact
extraction, qualifier retention, evidence sufficiency or news accuracy. The
MATH backend may require more memory; long-news/context capacity needs separate
validation before deployment. See the round report for observed results and
the limits of the tests.
