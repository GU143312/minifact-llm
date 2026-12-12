# Supervised relation-head comparison, development only

Prepared 2026-12-02 while the second Qwen localization run is still running.
Do not run or make the final implementation selection until both localization
runs and their audit finish. The first completed 3B localization already shows
that oracle structure did not improve its relation decisions. This motivates
preparing a different trained decision interface, without claiming its superiority.

Two candidate checkpoints, obtained from their publishers and pinned before inference:

| Candidate | Checkpoint | Revision | Official head order |
|---|---|---|---|
| base | cross-encoder/nli-deberta-v3-base | 6c749ce3425cd33b46d187e45b92bbf96ee12ec7 | contradiction, entailment, neutral |
| large | MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli | b3546ea6b0346eb6f8d5d68b13c7dc6d0376b3d7 | entailment, neutral, contradiction |

Publisher sources:
https://huggingface.co/cross-encoder/nli-deberta-v3-base and
https://huggingface.co/MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli .
The first was trained on SNLI/MultiNLI, the second on MultiNLI, FEVER-NLI, ANLI,
LingNLI and WANLI. Those reported benchmark scores are not MiniFact results.
No project-specific fine-tuning is performed in this comparison. Training-data
overlap with public news benchmarks cannot be ruled out. Fresh fictional contrasts
are not a proof of absence from pretraining either.

Both NLI models use FP32, eager attention, batch one, CUDA, deterministic settings
and no quantization. Qwen remains the already registered BF16 baseline. The NLI
comparison changes architecture, training, decision head, serialization and
precision; it tests a practical alternative, not a pure causal training-objective
or parameter-count effect. Do not mix NLI class softmax with Qwen token logprob.

Use the same exposed 36 primary + 9 anchor cases for development. Three fixed
conditions: base/raw QA, large/raw QA, and large/oracle-expanded QA. Only the first
two are eligible automatic candidates. Expansion is diagnostic, not an automatic
method. Input is premise=all complete question/answer pairs, hypothesis=the complete
statement (with declared claim context when present). No reference labels,
rationales, dataset IDs or URLs enter the model. No hidden retrieval or prompt search.

Map official entailment/contradiction/neutral heads to supports/contradicts/unresolved
using verified config labels. Return all logits and uncalibrated class probabilities.
Never truncate: over 512 tokens is an explicit deferral, incorrect in the full-set
accuracy denominator, with coverage reported separately. Exact ties also defer;
neither event is relabeled as insufficient evidence. No confidence threshold tuning.

Report 45 calls per condition (135 total), each class separately, anchors, format
or length deferrals, corrected/harmed cases versus the freshly rerun Qwen3B/raw
baseline, and the stronger Qwen3B/minimal control as a secondary reference. Keep
oracle outcomes separate. Rank the two eligible models by worst-class correct
count, then total correct count, then anchor count, then prefer base on a complete
tie. Report the existing >=6 net/no-class-regression development flag even if it
fails. This ranking only selects a development candidate; it does not promote it.

If executable numeric comparisons remain a bottleneck, implement a separately
versioned source-grounded numerical checker and test oracle versus automatically
extracted operands. No reference operands may be silently supplied to an automatic
candidate. At most one further hybrid development configuration belongs to this
hypothesis; changes beyond it need a new protocol with preserved failures.

Fresh acceptance data and all candidate settings must be frozen before test
inference. A sequence-classification head has no textual answer-option order, so
do not fabricate three repeated option-order results or call that gate passed.
Define and separately report meaningful evidence-presentation/order robustness
before testing, while retaining option-order checks for generative baselines.
