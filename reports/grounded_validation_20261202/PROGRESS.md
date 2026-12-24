# Grounded validation campaign progress

2026-12-02, UTC+8. User authorized sequential validation and implementation, with
time for multiple rounds. All registered experiments and their audits are complete.

- Goal and staged plan created: `docs/GROUNDED_VALIDATION_PLAN.md`.
- Reference reconciliation recorded in `REFERENCE_STATUS.md`; no old human answers
  or historical labels were overwritten. The 60 claim-extraction references are
  completed private records; public pending templates are not their current state.
- Stage 1 frozen at `E:/MiniFact-LLM-runtime/experiments/grounded_localization_20261202`.
  Four conditions, 45 cases and 180 actual generations per Qwen checkpoint.
- 3B completed: raw 21/36, expanded 22/36, structured oracle 20/36, minimal 24/36.
  These are exposed-case diagnostics, not new-test accuracy. Per-class figures and
  baseline reproduction will be audited with the complete two-model result.
- Localization finished and audited, 360 calls. 7B raw/expanded/structured/minimal:
  20/21/21/20 correct of 36. Both models' 45 raw outputs and logprobs exactly
  reproduce the historical BF16 run. Oracle representation was not sufficient.
- NLI neutral preflights and 135 actual development classifications completed.
  Base/raw 19/36, large/raw 20/36, large/expanded 20/36; neither selected over
  Qwen3B/minimal. Both official eight-file checkpoints verified and kept on E:.
- One bounded arithmetic candidate implemented/frozen, four complete-record
  grammar families, exact Fraction arithmetic, source spans and explicit fallback.
  Development: 30/36 vs minimal 24/36; corrected 6, harmed 0, routes 12/45.
- Fresh acceptance completed/audited: 417 actual generations (360 main/anchor,
  nine boundary, 48 seeded stress). Hybrid 29/36 vs minimal 24/36, corrected 5,
  harmed 0. Unknown class 6/12; option agreement 32/36, all-order correct 27/36,
  anchors 8/9. Full gates failed. Numeric stress 48/48 vs minimal 29/48.
- Fresh typed records 12/12, fields 156/156, qualifiers 95/95, spans 137/137.
  These are not original-news atomic-claim metrics or independent human gold.
  Same Agent saw prepared fresh text before implementation; no test-output tuning.
- Boundary: long evidence 2/3, conflicting evidence review 0/3, missing bridges
  1/3. No claim of a general conflict detector. Irrelevant QA exits the parser.
- Opt-in CLI and usage documentation added. Full suite: 435 tests, zero failures,
  one tokenizer test initially skipped; that test separately passed with the
  pinned local tokenizer. CLI rules-only smoke tests passed.
- 200 exposed news packets completed and audited: all 200 use model fallback,
  numeric routing changes zero outputs. Supports 96, contradicts 72, unresolved
  32. Strict relation accuracy remains unavailable without appropriate independent
  reference adjudication; no natural-news gain is established.
- Actual CLI integration: one calculation route and two model fallbacks. Both
  model inputs/output tokens match the corresponding frozen experiment exactly,
  maximum token-logprob gap zero. These are extra integration calls, not added
  to the formal 1,112-record experimental denominator.

Delivery includes compact per-case evidence, protocols, reproducible inputs,
Chinese report and integrity checks. Preserve failures, original semantic-metric
gaps and all historical experiments. No production promotion, commit, push or
merge. Future work needs independent strict-relation news adjudication, broader
source-grounded extraction and evidence-conflict detection; this does not reopen
the now-exposed test set for tuning.
