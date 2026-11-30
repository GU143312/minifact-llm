# Fixed-model pipeline repair study

Implementation authorized 2026-11-30 (UTC+8). This project-specific protocol is
independent of the private planning document and the original frozen news protocol.

The target is Qwen/Qwen2.5-3B-Instruct at revision
`aa8e72537993ba99e69dfaafa59ed015b17504d1`, FP16, eager attention, greedy decoding,
seed 42. Extraction/feedback/decision caps are 256/64/16 tokens. No fine-tuning.
Preserve all 32 original frozen source/config files. New code belongs outside
`next_eval/`. Large runtime artifacts and model caches belong on E:.

## Data and comparisons

Use pinned AVeriTeC train bytes (SHA256
`ae5eda7c42ddf1695ef185a7ba1bc716928f5adf57103e4f78aae5f9afe00f9c`). Retain inherited
whole-sample binary labels and filtered fixed QA. This is privileged-evidence
classification, not retrieval or independent truth adjudication. Model inputs
omit labels, reference answers, sample IDs, source URLs and curation explanations.

Development: original 32 plus 24 new samples, 56 total. New project-held-out test:
120, balanced 60/60. Exclude historical texts/articles, pool duplicates, previously
excluded upstream indices and Agent-screened event overlaps. All event screening
is disclosed as AI-assisted; pretraining overlap and all semantic event overlap
cannot be ruled out. Preserve original text/date; exclude conflicting records.

Compare D (direct original/context/QA), original F, P1 and P2 on development.
P1 validates extraction, retries once after a concrete validation failure and
falls back to exactly D's final input on persistent failure. P2 adds a parsed,
source-anchored semantic repair. Only valid feedback may cause revision. Format
and semantic retries share **two total extraction attempts**. Final judgment
consumes only the last fully valid extraction, never failed/intermediate analyses.
P1 is assessed as a combined format-and-fallback change, not two causal ablations.

At most two candidate-adjustment rounds after the initial development comparison.
Keep every attempt, failure, prompt, token trace, score, interruption and cost.
Choose at most one candidate whose development accuracy is strictly above D and
whose strict FNR, abstention-inclusive missed-error rate and FPR are each no worse
than D. Tie-break by accuracy, then total generated tokens, then elapsed time,
then P1 before P2. If none qualifies, keep the new test sealed and deliver the
development negative result. No repeated testing to find a favorable result.

Freeze the selected candidate before test. Run D, original F and that candidate
once on the 120 test samples. Primary comparison: candidate minus D; secondary:
candidate minus original F. Report a class-stratified paired 95% percentile
bootstrap (10,000 repetitions, seed 42) and discordant-pair counts.

## Separate outcomes

Report accuracy, strict FNR, abstention-inclusive missed-error rate, FPR, coverage,
format failures, fallback, position correctness and costs separately. UNKNOWN and
INVALID remain in total denominators. Position matching among accepted spans must
be 100%; also report rejected and empty outputs. Original targets remain reference
targets: accuracy >=80%, gain over D >=5 percentage points with paired CI lower
bound >0; strict FNR <=10%, inclusive missed <=15%, FPR <=25%; the latter two may
increase no more than 2 points versus D. No guarantee of reaching them.

The existing 60-reference subset receives a separate Agent semantic baseline
review; identical E/F predictions are reviewed once with reuse recorded. A selected
candidate may be evaluated once on the same exposed subset after selection, for
semantic regression only; do not retune or reselect on that result. Follow
`benchmark_eval/agent_rubric.md`. Record immutable hashes, evidence, uncertainty,
counts and denominators. Do not overwrite frozen reference answers. No new human
review is available: original human semantic metrics and comprehensive acceptance
remain pending. This does not prevent completing the independent AI study.

## Verification and delivery

Validate dataset reconstruction, historical exclusion, label isolation, exact
source contracts, bounded retry/fallback, malformed and truncated output, duplicate
quotes, invalid feedback, complete/resumed execution and prompt/token/score replay.
Independently recount public per-sample predictions. Preserve old artifacts;
repair the old boundary bundle mismatch with a same-bundle boundary freeze and
new 30x3 run, without rerunning old news. Publishable artifacts exclude personal
reviewer files, private planning documents, caches and raw large runs.
