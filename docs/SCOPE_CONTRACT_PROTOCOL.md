# Scope contract improvement — 2026-12-03

One frozen implementation; Qwen2.5-3B-Instruct, pinned parent revision, BF16,
SDPA MATH / FP32 attention, seed 42 and unchanged greedy generation settings.
No new model download, training, production promotion or 7B run in this round.
Prior deliveries remain immutable; caches, raw journals and offload stay on E:.

Hypotheses: (1) explicit scope rules and selecting source units improve faithful
extraction; (2) separately checking entailment and refutation reduces the
confusion between missing evidence and contradiction. These are separate tasks;
the relation controls consume raw claim/QA, not extracted facts. No end-to-end
accuracy claim is permitted.

Fresh set: nine fictional claims, each with two minimally changed evidence
variants; 18 relation packets, balanced six supports / six contradicts / six
unresolved. Grouped topics: reported speech, exceptions, negation, shared
subject, pronoun/ordering, event timing, people/doses, repeated reported speech,
record absence. Claim extraction runs once per distinct claim; relation paired
rows are not 18 independent claims. This is a targeted same-Agent-authored
diagnostic, not human gold, a random news sample or wholly novel phenomena.
The prior eight F packets are seen regressions and are reported separately.

All cases, references/reasons, inference code, metric code, tests, protocol,
source hashes, parent manifest, runtime configuration, packages and prompt
specifications must freeze before the first model call. No prompt selection or
selective retries after outputs. A run may resume only matching saved journals.
Reference/identity/cohort/labels never enter model requests. Same-source paired
claim extraction is deduplicated. Fresh arm order rotates deterministically.

For fresh object-identity and event-order qualifiers, the text must name the
referent/earlier event explicitly: an unresolved it, same thing or standalone
Later does not earn that qualifier. Quote/context cannot substitute for missing
normalized text. Seen F regression uses the parent's already-frozen qualifier
convention; do not compare absolute scores across these different references.

Extraction compares old text+free-quote JSON to scope rules+text/kind/source_ids.
Code resolves selected IDs into literal original spans and a contiguous envelope.
The sentence segmentation is a simple English punctuation heuristic, not a
general linguistic parser. All facts remain in scoring, including semantic
errors; an ID-valid output is NOT automatically marked semantically valid.
Candidate is a bundled interface intervention, not an isolated prompt ablation.
Both extraction caps are 384. No silent truncation recovery.

Four relation arms isolate progressively added components:
1. baseline: unchanged old minimal prompt and payload, label only, cap16;
2. guided: scope/entailment instructions, same old payload, label only, cap16;
3. guided_units: same guided instructions, full original text plus indexed units,
   label only, cap16;
4. dual: same indexed payload and principles, JSON support/refutation booleans
   with evidence IDs and short reasons, cap256. Code maps true/false to supports,
   false/true to contradicts, false/false to unresolved. Both true, invalid IDs,
   positive checks without evidence, or nonpositive checks carrying witnesses
   are execution failures, never silently converted to unresolved.
Longer output/budget is part of dual's cost; it is not an equal-compute contrast.
Witness IDs are syntactic grounding, not automatically verified logical proofs.

Fresh calls: 9*2 claim + 18*2 evidence + 18*4 relation = 126.
Seen regressions: 8*(candidate claim, candidate evidence, guided, guided_units,
dual) = 40; baseline reuse is bound to the previous healthy MATH 3B delivery.
Three copy health checks surround these 166 task calls (169 calls total).
Health failure stops inference and disqualifies a healthy-runtime conclusion.

Evaluation keeps the parent fact matching and qualifier denominators. Report
coverage, independently split coverage, fully faithful reference content,
qualifier retention, introduced wrong assertions, literal quote occurrences,
explicit source-pointer validity and manually reviewed citation support
separately. Split coverage may include incompletely expressed facts; it is not
atomic-fact accuracy. Full-faithfulness can include unsplit output. Missing and
truncated outputs stay in all reference denominators. Citation support means
the cited text (selected envelope) licenses the generated assertion, evaluated
separately from whether the assertion is self-contained and fully qualified.
Evidence extraction positions/format and qualitative semantic checks are
separate from primary claim metrics; no invented aggregate evidence accuracy.
Every generated claim gets a match or explicit extra/error classification.

Relation agreement is per class, plus both-correct minimal-pair counts, confusion
matrices, execution failures and changed-case lists. No composite pass rate.
Token counts/time/mean raw logprob are saved; logprob is not truth probability.
Audit actual token IDs, grammar masks, prompt tokens, spans and runtime state;
do not claim independent forward replay of all logits. Semantic review is
post-output same-Agent nonblind, human-confirmed accuracy null.

Operational gates on fresh only: split coverage >=90%, qualifier retention
>=95%, zero introduced wrong assertions, no empty/invalid claim or evidence
packet, all citations exist and candidate pointer slices match. Citation semantic
support must be 100% for promotion. Relations require >=90% in EACH class and
zero execution failures (six per class effectively means all correct).
Report each gate independently. If any fail, do not claim readiness for news or
promote the model. Do not retune on this fresh set; use it as seen regression in
a later separately frozen experiment. Independent human review, unstructured
news and longer-context behavior remain unverified.
