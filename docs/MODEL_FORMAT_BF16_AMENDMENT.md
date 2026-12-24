# Symmetric BF16 runtime amendment, 2026-12-02

The original FP16 registration and 3B results remain immutable. The 7B run failed
on the neutral `Reply with only OK.` warm-up before any formal case. A neutral
forward diagnostic found NaNs at layer 27 and in all 152064 vocabulary logits.
All 13 downloaded files had passed official pinned hashes. The local GPU supports
BF16; the identical neutral warm-up in BF16 produced `OK`, EOS and finite scores.
This supports a precision-dependent runtime failure, not a claim that the exact
overflow operation has been identified or every previous numerical issue solved.

Create a separate registration and run directory. Change both models to BF16 using
the same loader, preserving revisions, eager attention, generation parameters,
frozen corpus, prompts, order rotations, parsing, metrics and acceptance gates.
Run 7B then 3B. Keep GPU budgets at 5 GiB, CPU budgets at 8 / 4 GiB respectively;
record actual placement and all parameter dtypes. Weights, offload, temporary
files and full traces stay on E:. No quantization is introduced.

The initial 3B FP16 results had already been inspected. This is therefore an
explicit runtime amendment on an unchanged corpus, not a newly blinded test.
The change was selected using neutral numerical feasibility, before any 7B formal
outcome. The four primary cells must all use BF16; never combine the earlier 3B
FP16 result with a 7B BF16 result. Retain the failed attempt and diagnostic evidence.
The six historical 3B FP16 controls become a descriptive precision bridge: neither
token equality nor zero logprob difference is required after changing precision.

References remain Agent-authored, with logical and numeric checks but without
independent human validation. The experiment does not establish news accuracy,
extraction recall, qualifier preservation, span correctness, or a causal effect of
parameter count alone. Original production-promotion restrictions still apply.

Run with `scripts/model_format_bf16.py freeze`, then `run --model 7b`, then
`run --model 3b`, each with `--directory` pointing to the new E: experiment folder.
The `audit` command validates both original and amendment source/evidence bindings
before applying the unchanged original scoring implementation.
