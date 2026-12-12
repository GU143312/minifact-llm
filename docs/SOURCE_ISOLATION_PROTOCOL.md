# Source isolation and constrained decoding — preregistration 2026-12-02

Question: can constrained JSON generation fix execution failures, and does separating
claim extraction from evidence extraction reduce evidence-to-claim contamination?
No training. No changes to the previous frozen sources, reference structures,
semantic engine, original traces or production defaults. Large artifacts on E:.

## Conditions and causal boundaries

Development factorial: joint/free (JF), joint/constrained (JC), split/free (SF),
split/constrained (SC). Same named-field fact schema and common instructions in all
conditions. Within a mode, constrained and free prompts/input tokens are identical;
the only generation change is the LM Format Enforcer prefix token filter.
Split claim input contains only original statement and allowed context, no evidence
or evidence-derived field. Split evidence input contains original statement for
relevance and QA, never generated claim facts. Assembly cannot rewrite either side.
Joint receives statement/context/QA and emits both sides in one generation.

Split is a package intervention (visibility, smaller task, two calls), not proof
that all effects are caused by visibility alone. Canonical target alignment may
worsen across independent calls. Verify claim input invariance under evidence
mutation as an architectural property; do not count cached identical calls as new
model evidence or as independently learned stability.

Qwen2.5-3B-Instruct revision aa8e72537993ba99e69dfaafa59ed015b17504d1,
BF16/eager, greedy/seed42, same GPU5GiB/CPU4GiB runtime. Joint max2048 generated
tokens; split claim1024 + evidence1024 = same total ceiling. Token ceilings are not
equal realized cost: report tokens, prefill inputs, wall time and memory separately.
Direct minimal three-way control max16 per case. No grammar for direct control.
Condition order rotates across cases. One model load per stage; no concurrent GPU
jobs. Keep truncation/failure in full denominators; no automatic repair or retries
selected by success. Interrupted calls can resume from already journaled calls.

LMFE0.11.3/interegular0.3.3/pydantic1.10.26 are additive pinned dependencies. Python
3.11 runtime had no pip; use existing uv and SHA-verified PyPI wheels, preserve
before/after package inventory. Existing40 package versions unchanged. The schema
constrains keys/types/enums, source IDs for each role, array bounds; quotes/operands
remain open strings. It contains no reference text, labels, target facts or answers.
Post-generation JSON Schema, exact quote/operand checks and the same typed engine
remain independent acceptance layers. Schema validity is not semantic correctness.

Record raw logits at actual selected tokens, allowed-token count/hash, membership,
raw top-1 and whether it was masked, and constrained-distribution logprob. Only raw
model logprob is comparable to ordinary generation; neither is truth confidence.
Replay prefix constraints with a fresh parser and tokenizer. Grammar can fail or
hit cap; do not assume success merely because it was configured.

## Samples, freeze and new evaluation

Development8 exposed cases, chosen for prior failure mechanisms before new outputs:
MFN-1520, MFN-0224, MFN-2414, MFN-2804, EB12, EB29, NSV-0364, NSV-0068.
Use their immutable prior packets and Agent references. Former validation cases
are explicitly development here. Eight times6 extraction calls plus8 direct =56.

After neutral runtime/schema preflight, freeze code/prompts/settings and do not
tune on these8 outputs. New evaluation compares JC versus SC plus fresh direct
control; both methods are fixed in advance, not selected after seeing development.
Target12 newly model-evaluated natural-news packets:3 supports,3 contradicts,
3 unresolved,3 semantic-review references. Use pinned cached AVeriTeC dev/train,
deterministic rank, history claim/article and manual event exclusions, complete
retained QA without truncation. Same-Agent draft labels define planned strata
before inference, not upstream binary labels or model outcomes. If a stratum cannot
be filled after screening, report shortfall rather than relabel a case. Previously
seen candidate text may be curated, but prior model-evaluated events are excluded.
Freeze selection/exclusions/references before new-evaluation inference.12 times
(1JC+2SC+1direct)=48 calls if all strata filled. Reference labels/structures never
enter extractor prompts. No post-validation tuning or default promotion.

## Separate outcomes and acceptance

1. JSON/schema validity, valid literal-source structure, completion and routing.
2. Independent reference facts identified; original qualifiers retained; introduced
   wrong conditions and contradictions to original source, with full denominators.
3. Claim/evidence source contamination, missing facts, exact literal quotes and
   numeric/date operands. Whole-source quotes alone do not credit all facts.
4. Supports/contradicts/unresolved separately, semantic review separately, execution
   failure separately; hybrid corrected/harmed against direct is secondary.
5. Raw generated-content reading and accepted executable-fact coverage separately.
   Same-Agent nonblind annotations, not formal human accuracy or model-graded truth.

Mechanism success: JC has fewer format failures than JF; SC reduces evidence-driven
claim alterations versus JC without losing coverage/qualifiers. Report paired
case changes and uncertainty;8/12 cases are exploratory, not significance proof.
Candidate acceptance still requires facts>=90%, qualifiers>=95%, accepted literal
spans100%, no unsupported values, no introduced wrong scope and useful three-way
behavior without harmed controls. Human gold remains unconfirmed, so even apparent
threshold success is provisional. Reject a method if it merely produces legal JSON
or returns unsupported/empty facts. Keep prior engine semantic blind spots visible.

Official dependency reference: https://github.com/noamgat/lm-format-enforcer
uses JsonSchemaParser and build_transformers_prefix_allowed_tokens_fn. The package
filters available next tokens; it does not validate factual truth.

Preflight implementation note: LMFE's constructor resets parser config, so the
adapter initializes the full tokenizer alphabet and restores explicit limits after
construction. Its free-text shortcut excludes some valid packed punctuation tokens
(text followed by quote and comma); alternative tokenization remains possible.
The initial all-BPE-path unit assertion failed on token10465 ('.",'), not on model
output. Preserve that test log; revised test checks an actual complete Unicode
path and EOS, not completeness of the library's accepted token language. Report
forced-token counts; constrained output is a changed search space, not merely a
post-hoc JSON formatter.
