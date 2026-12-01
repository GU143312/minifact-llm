# Bounded development adjustments

Authorized 2026-11-30 (UTC+8). This extends the original repair study with at most
two adjustment rounds; the initial run is round 0. All original 32 files and the
round-0 42-file contract remain unchanged. Each adjustment has its own immutable
source contract, execution, audit and metrics. Adding round 2 must not invalidate
round 1. No cherry-picked model reruns or held-out peeking.

## Fixed boundaries

Reuse the exact 56 development / 120 project-held-out samples and source labels
in `data/pipeline_repair_v1`. The model, revision, precision, environment, seed,
attention, decoding and extraction/feedback/decision caps remain as specified in
`PIPELINE_REPAIR_PROTOCOL.md`. Each development round runs D, F and two candidates
on all 56 samples. D/F remain unchanged. Candidate names P1/P2 are qualified by
round number; they must never be confused with the original P1/P2 implementation.

The selection rule remains accuracy strictly greater than D, with strict FNR,
abstention-inclusive missed-error rate and FPR each no greater than D. Tie-break
by accuracy, generated tokens, elapsed time, then P1. Stop at the first round
with an eligible candidate; otherwise run at most one further adjustment. If
neither round yields a candidate, preserve the 120 samples without inference.
No extra candidate versions may be tested under this two-round budget.

If eligible, bind the complete development run and selection, freeze the candidate,
and run D/F/candidate once on 120. Separately run the selected candidate once on
the old exposed 60-reference subset and perform Agent semantic regression using
the frozen rubric. Never tune or reselect using those outcomes. Original final
targets and the pending human-semantic acceptance remain unchanged.

## Round 1, specified before inference

Diagnosis reviewed all 45 original feedback transitions and all 7 cases where
D was correct but at least one candidate was wrong. Agent judgments are exposed
development diagnostics, not human truth. Thirteen feedback instructions added
unsupported content, eleven were redundant, five stylistic/malformed, one
ambiguous and fifteen addressed actual omissions. Two regression cases retained
the entire source, so extraction omissions cannot explain every regression.

Both candidates use a shorter source-preserving extraction instruction, exact
source quotes and a deterministic conservative completeness guard. Every source
letter/digit must be represented in accepted main quotes;
every proposition must equal its literal quote. Detached leading predicates,
modifiers and unresolved pronouns are rejected. Nonempty external reconstruction
is rejected. A failed extraction receives one concrete corrective attempt, then
falls back to the exact D input. The two-attempt bound is retained. These guards
do not establish semantic independence: a complete compound sentence can pass,
and unnecessary source wording can cause conservative fallback. Report those
limits and fallback costs, rather than describing coverage as semantic accuracy.

- **R1/P1:** verify accepted complete claims and supply claims plus tentative
  verdicts to the unchanged final judge.
- **R1/P2:** use the same extraction and guard, but supply only accepted claims to
  the unchanged final judge. Omit separate atom-verifier calls and free-form
  feedback. This tests whether intermediate verdicts contribute harmful advice.

The unsupported feedback mechanism is disabled in both round-1 candidates;
source-bound validation failures drive the single correction attempt. The
source-preservation change and guard form one combined engineering intervention.
P1/P2 isolate the presence of atom-verifier advice and its computation cost, not
an equal-compute causal contrast. Report source completeness, semantic judgments,
classification, positions and computation separately.

Round 2, if needed, must be documented in a separate versioned specification
before its inference, using development diagnosis only. This document and the
shared runner must remain frozen after round 1 starts. Large runs remain on E:;
private identities, shared planning documents and raw large traces stay local.
