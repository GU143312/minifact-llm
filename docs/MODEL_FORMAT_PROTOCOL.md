# Model x answer format: frozen 2 x 2 comparison, 2026-12-02

## Questions and four conditions

Compare Qwen2.5-3B-Instruct (revision aa8e72537993ba99e69dfaafa59ed015b17504d1)
and Qwen2.5-7B-Instruct (revision a09a35458c702b33eeacc393d103063234e8bc28),
each answering either A/B/C or SUPPORTED/REFUTED/NOT_ENOUGH_INFO. The 7B checkpoint
is a larger same-family comparator, not assumed superior on this task. Its official
model card is https://huggingface.co/Qwen/Qwen2.5-7B-Instruct . These are two specific
trained checkpoints with different architectures as well as sizes; this is not a
pure causal intervention on parameter count.

Within each model, only option labels change. Both forms use identical semantic
rules, option definitions and final output instruction. Payloads are byte-identical
across forms/models: statement, context, complete QA; no analyst note, source URL,
ID, gold or reference rationale. Reorder the three options cyclically in both forms.
For letters this also changes label-to-meaning mapping; for semantic labels it
changes presentation order. This asymmetry is inherent to the representation being
tested and must not be hidden in interpretation.

## New samples and references

36 new primary fictional cases: twelve groups with support / contradiction /
insufficient evidence, twelve per class. Include operator identity, event date,
package contents, strict count, negative quantification, universal scope, speaker
content, percentage change, event order, obligation, conditional thresholds, and
shared actions. Nine separate elementary anchors (literal location, negation and
count contrasts) diagnose failures on minimal cases; do not merge them into the
primary score. Primary concepts overlap prior work but exact statements are new.
All references are Agent-authored and logically checked, with numerical/date
references additionally checked in tests. They are not independent human gold.

Freeze both model identities, sources, prompts, samples, references, controls,
generation settings and thresholds before any evaluation inference. No development
prompt search, post-result tuning, choosing the best rotation or dropping difficult
cases. All 36 primary cases run in 2 formats x 3 orders per model; anchors use only
the default order. That gives 234 actual generation calls per model, 468 total.
Neutral runtime warm-ups and six historical 3B generation controls are outside the
evaluation counts and must be separately retained.

## Execution and scoring

Both models: FP16, eager attention, seed 42, no sampling, one beam, repetition
penalty 1, KV cache enabled, at most 16 new tokens. Use actual unconstrained greedy
generation for both formats. No candidate-likelihood selection: word labels have
different token lengths, so their summed likelihoods are not directly compared to
one-letter scores. Save actual raw token logprobs and entropy for traceability,
without interpreting them as truth probabilities or comparing them as accuracy.

Exact label parsing after whitespace trimming, with EOS required. Truncation,
explanatory extra text and unknown labels count as invalid/incorrect, not as NEI.
Report invalid outputs separately. Both forms share the same final instruction;
thus the ABC prompt wording is not identical to every historical experiment and
historical scores cannot substitute for the new 3B run.

Keep the calibrated 3B loader unchanged. For 7B use GPU budget 5 GiB, CPU budget
8 GiB and E: disk spill where Accelerate requires it. Verify all downloaded files
against official pinned LFS SHA256 / Git blob hashes before loading. Store actual
placement in the session manifest and keep it unchanged within a model run.
Load-time state-dictionary spill and model caches remain on E:. Different placement
and output lengths limit direct latency attribution: report practical local costs,
not a hardware-independent speed comparison. If a runtime condition fails, retain
its failure and do not silently change precision or mix placements within a run.
Background system load is not controlled; model downloading may overlap the 3B
run. Local elapsed times are descriptive resource records, not a speed benchmark.

## Separate outputs and pre-set decision rules

For every model/format cell, primary default-order results by each class; overall
correct count, invalid count, three-order agreement and all-three-order correctness;
anchor score separately; generated tokens and elapsed time separately. Extraction
recall, qualifier retention and source-span correctness are not measured here.

Calculate paired corrected/harmed/net changes for:

- Direct semantic labels minus letters within 3B and within 7B (format effects).
- 7B minus 3B within each form (checkpoint effects).
- Difference between the two format effects (interaction).

Use 10,000 paired group-bootstrap draws, seed 20261202, resampling twelve complete
three-case groups, to describe exploratory 95% percentile intervals. Do not count
rotations as independent samples or claim multiplicity-adjusted confirmation.
Record class-specific differences; a net gain cannot hide a class regression.
An engineering meaningful-improvement flag requires net gain >= 6/36 and no class
regression. It is not proof of general model superiority or a universal format effect.

Each cell's separate screening gates are >=10/12 correct per class, >=35/36 valid,
>=33/36 agreement across orders, >=30/36 all-order correct, and all 9 anchors correct.
Report gates individually. Even a cell passing all gates is only a candidate for
subsequent independent news validation and error-analysis stress tests; no default
method upgrade, new training or fine-tuning follows automatically.

## Preserved limitations

Previous numerical prefix-path tolerance failure remains unresolved. Actual greedy
generation avoids comparing unequal-length candidate scores but does not prove all
numerical precision concerns solved. Reference review is not independent human
annotation; small synthetic contrasts do not establish news accuracy, pretraining
contamination absence, or full-pipeline performance. Comparing two checkpoints
does not isolate parameter count from their training and architectural differences.
