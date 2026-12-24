# Natural-news structure campaign — completed

2026-12-02 UTC+8. The three user-authorized sequential steps are complete:
12-case development, ideal/automatic structure through the same engine, and
frozen 24-case new-news validation. No active experiment remains for this task.
This final checkpoint supersedes the earlier running checkpoint.

Repository: ..
Branch: codex/pipeline-repair-20261130. No commit, push, merge, model training,
quantization, production promotion or old frozen-source edit in this task.
Earlier unrelated work and README remain as found. Full traces/models stay on E:.

## Executed evidence

- Original development cap mismatch preserved in
  E:/MiniFact-LLM-runtime/experiments/news_structure_dev_20261202.
  Backend min(config16, request2048) caused parameter audit failure. Warmup and
  first direct result were saved; failed extraction raw output was not journaled
  and is unavailable. It is not counted among the completed 96 task generations.
- Separate cap amendment made the actual extraction ceiling 2048 and direct
  ceiling 16. No first-round outcome-dependent prompt change in that correction.
- Complete verbose development: 24 task generations replayed; 0/12 structures
  executable. Nine invalid structures, three invalid JSON. Ideal Agent structure
  coarse agreement 11/12, direct6/12; these include a review reference and are not
  formal accuracy. Per-class figures are primary in REPORT.md.
- Complete one allowed compact development revision: another24 task generations;
  1/12 executable. Chosen by frozen ranking. Direct baseline token sequences
  identical in all12 repeated controls. Same model/checkpoint/precision/engine.
- Selection: pinned cached AVeriTeC dev500,87 lexical candidates. Screened first37
  in deterministic hash order, took24 after semantic quantity/time and conservative
  event exclusions. COVID-19/5G/model/address numeric false positives excluded
  before inference. No outcome or class-balancing selection. QA not truncated.
- Validation inputs/references frozen before inference; all24 completed and48 task
  calls replayed. Three executable structures; all three whole relations disagree
  with Agent draft references. Hybrid corrects0 and harms2 adjudicable cases.
- Development17 fact groups/22 constraints; validation44 fact groups/47 constraints.
  Raw compact content: dev8/17 identifiable facts,26/61 qualifiers; validation6/44
  facts,6/73 qualifiers. These are same-Agent nonblind readings, not repaired input.
- Executable semantic core identification: dev0/17; validation1/44. Validation
  preserves1/73 original qualifier items but introduces three wrong scope fields.
  Post-hoc added-condition audit yields0/44 fully faithful reference fact units.
- Literal raw quote audit: dev33/38; validation48/69. Accepted full packets have
  three/dev and seven/validation exact spans. Position is not semantic provenance.
- 36 deterministic order/duplicate invariance probes and3 boundary probes done:
  missing material claim or shared invented subject can still produce supports;
  invented uncited numeric operands are rejected. These are not news accuracy.
- Six neutral actual-cap checks (two per complete run) separately preserved.

## Verification commands and observed results

Core implementation phase, pinned tokenizer environment:
`python -m unittest discover -s tests -v`:449 passed, no skips (13.211 seconds).
Log: E:/MiniFact-LLM-runtime/experiments/news_structure_20261202_tests.log.
`python scripts/news_structure_probes.py`:36/36 invariances;3/3 expected boundaries.
`python scripts/news_structure_amended.py audit --directory ...dev_capfix...`:
24 task records replayed, exit0.
`python scripts/news_structure_compact.py audit --directory ...dev_compact...`:
24 task records replayed, exit0.
`python scripts/news_structure_compact.py audit --directory ...validation...`:
48 task records replayed, exit0.
New analysis/curation/report/verifier scripts passed py_compile. Raw review
fragments are checked against exact generations, qualifier indices against refs,
complete case censuses and introduced-condition fields against parsed outputs.
Final seal/check command: `python scripts/verify_news_structure_delivery.py --seal`,
then `python scripts/verify_news_structure_delivery.py`; results are recorded in
artifact_manifest.json and the task delivery. The seal is written only after all
independent count/source checks pass; absence of the seal means incomplete delivery.

## Boundaries and next research task

All new structural references are Agent drafts, not new human adjudication.
Old EB12/29 relation clarifications do not establish structural human gold.
Validation distribution:0 supports,7 contradicts,12 unresolved,5 review. No support
class acceptance claim or general-news accuracy. Attribution, modality, full-claim
scope and as-of availability have unsettled annotation choices. Reference encoding
also affects calculator results; its agreement is not a proven upper bound.

Original-condition recall does not detect introduced conditions. A separately
labeled post-hoc precision audit preserves the original frozen metric projection,
checks added/wrong scope, and prevents its legacy fully_faithful_matches field
from being treated as full semantic faithfulness. Quote scopes can be whole
sentences; exact position does not prove atomicity or semantic entailment.

Next experimental hypotheses: constrained JSON decoding versus ordinary generation;
claim extraction sees claim only, evidence extraction runs separately and cannot
rewrite claim structure; verify each side before relation matching. No new package
was installed for constrained decoding this task. Test 3B/7B under the stabilized
interface later, with a fresh event set and supported examples. These24 are now
exposed development material. No post-validation repair was run or promoted.

Deliverables: REPORT.md, summary.json, case_ledger.json, selection_screen.json,
engine_probes.json, artifact_manifest.json; standardized dataset under
 data/news_structure_validation_20261202.json; docs/NEWS_STRUCTURE_USAGE.md.
AVeriTeC attribution/license retained. No shared project document copied.
