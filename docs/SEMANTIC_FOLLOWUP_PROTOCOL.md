# Semantic follow-up diagnostic — 2026-12-01

This is post-hoc diagnosis of exposed samples, not fresh validation or method selection.
Previous reports, fixtures, sources and the failed 0.1-nat tolerance remain unchanged.

## Fixed scope before inference

Use the six old runtime-audit prompts and twelve exposed G prompts: the nine cases
whose comparison was Agent-rated correct but verdict wrong, plus contradiction
controls fresh-02-1, fresh-05-1 and fresh-12-1. These contain six support, three
unresolved and three contradiction cases. Gold and prior qualitative review were
visible during selection. Do not estimate generalization from their proportions.

Keep Qwen2.5-3B-Instruct revision, FP16 weights, eager attention, device placement,
seed and native scoring unchanged. Run registered cases only; do not tune prompts
after inspecting outputs. Every input and diagnostic source is hash-bound before
loading the model. Large raw journals remain on E:.

## Numerical comparisons

For all 18 prompts compare prefix-only keep1, same prefix keep2, and prefix plus
each candidate keep2. Capture final decoder hidden states to separate decoder
input-length effects from output-head projection row-count effects. Compare
candidate-token substitutions at the same length to check causal isolation.
Recompute the output projection in FP32 arithmetic, with TF32 disabled, using the
same FP16 hidden states and stored FP16 weights in vocabulary chunks. This does
not test full-model FP32 or recover precision already lost in the decoder.
Record native and reference complete label+EOS choices and first-token choices.

On S/sem-01-0, B/sem-01-0/support, and G/fresh-02-0, additionally repeat one exact
hidden vector through FP16 projection with 1, 2 and 16 rows. Check the FP32 helper
with two chunk sizes. Record discrepancies without raising the original 0.1-nat
threshold. Repeated native candidate logprobs retain the original 1e-5 tolerance.

## Semantic comparisons

For twelve exposed G cases: reproduce actual greedy output with the exact saved
prompt; remove only the analyst note and repeat complete ABC scoring; and read
back the analyst note alone using short prompts with ABC and full category names.
Read-back answers describe what the note says, not whether the note is true.
Strict parsing counts nonconforming output as invalid; preserve raw generations.
Do not infer that an unchanged verdict proves the model ignored its note, nor
that a read-back improvement isolates label vocabulary or solves fact checking:
read-back changes both task and prompt length. No method is promoted by this run.

Report numerical-path evidence separately from per-class diagnostic counts and
mapping checks. Retain limitations on sample selection, Agent review, precision,
and prompt changes. Future improvement needs newly frozen independent samples.
