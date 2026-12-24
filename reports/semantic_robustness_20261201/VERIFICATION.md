# Verification record

Repository: `GU143312/minifact-llm`; branch `codex/pipeline-repair-20261130`.
Starting HEAD: `e8608a042d4c9ebd0e1d771db4e2cff754924fdf`.
Run identifier uses its start date, 2026-12-01; timestamps in raw artifacts are UTC.

## Tests

From the MiniFact repository root:

```powershell
& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' -m unittest tests.test_semantic_robustness tests.test_semantic_judgment tests.test_semantic_entailment -v
```

Observed: 15 tests passed, exit 0. New tests check the balanced counterfactual-note
assignment, same-claim/different-evidence donors, exact development/test separation,
payload exclusion of IDs/gold/donor metadata, unchanged long prompt, full-sequence
scoring equivalence to the old scorer, rejection of tampered traces/mappings, and
the new-error denominator. A deliberately consistent but wrong result verifies
that order agreement is not counted as semantic correctness. Historical scoring,
boundary and truth-table tests also passed.

## Registered actual-model run

```powershell
& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' -u scripts/semantic_robustness.py run --directory E:/MiniFact-LLM-runtime/experiments/semantic_robustness_20261201 *> E:/MiniFact-LLM-runtime/experiments/semantic_robustness_20261201.log
```

The registration was saved before model loading and binds both datasets, authored
notes, prompts, selection rule, acceptance thresholds, source files and model
snapshot hashes. It freezes one short candidate; no prompt adjustment followed
development results. The development selection is saved before any new-sample
inference. Both frozen comparators are evaluated on new samples regardless of the
development winner, as explicitly specified before the run.

The loader uses the same local Qwen2.5-3B-Instruct revision
`aa8e72537993ba99e69dfaafa59ed015b17504d1`, FP16 weights, eager attention, seed 42,
disabled TF32 and calibrated CPU/GPU placement. Scoring uses actual teacher-forced
forwards for complete A/B/C plus EOS with full-vocabulary log probabilities. No
cached prediction replay substitutes for new score calls. Journals permit recovery
of interrupted completed conditions without overwriting them.

During execution, twelve repeated long/no-note real-model controls matched prior
follow-up inputs, selected labels and token log probabilities exactly (maximum
absolute difference 0). Six short-prompt unconstrained greedy checks matched their
candidate choices and ended with EOS. These are bounded implementation checks,
not a claim of universal equivalence between complete-sequence and greedy scoring.

## Delivery verification commands

```powershell
& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' scripts/report_semantic_robustness.py --directory E:/MiniFact-LLM-runtime/experiments/semantic_robustness_20261201 --destination reports/semantic_robustness_20261201
& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' scripts/verify_robustness_delivery.py --directory E:/MiniFact-LLM-runtime/experiments/semantic_robustness_20261201 --destination reports/semantic_robustness_20261201
git diff --check
git diff --exit-code
```

The exporter invokes the offline audit, checks every condition against its journal,
recomputes development selection and test metrics, and checks source and run hashes.
The separate delivery verifier reconstructs each prompt/payload, checks the six
greedy inputs, independently checks explicit numerical reference cases, compares
the twelve old actual-model controls, and verifies prior report hashes. These
checks do not constitute independent human validation of the semantic fixtures.

## Preserved boundaries

Final observed status: the model run, report exporter and separate delivery verifier
all exited 0. Completed 36 development and 36 test cases, 720 scoring calls / 2160
actual candidate forwards, and 6 EOS-terminated greedy generations matching candidate
choices. The exporter recalculated metrics and development selection successfully.
The verifier checked all 720 payloads, 6 greedy inputs, 12 arithmetic/date references,
and 12 old real-model controls (max token-logprob difference 0). It verified 23 prior
report files unchanged and parsed/checked seven new source/protocol files. The 99
historical method sources and five newly frozen files matched registration hashes.
The three exported registration/selection/metrics files are byte-identical to raw
artifacts. All ten preregistered short-method acceptance checks failed; process exit
0 records successful execution and auditing, not scientific acceptance.

The run completed at 2026-12-01T16:03:46 UTC, which is 2026-12-02 00:03:46 UTC+8.
`label_order_review.json` is a post-hoc descriptive inspection of raw letter choices
across rotations, explicitly outside the preregistered acceptance criteria.

The development notes use a fixed explicit-conclusion template, whereas the new
test notes use concrete fact comparisons. This cross-stage wording difference is
retained and disclosed; developmental-to-test changes cannot isolate case novelty
from note style. Within-test prompt comparisons use the same notes.

The earlier prefix-only versus appended-candidate 0.1-nat tolerance failure remains
unresolved. This run neither raises that tolerance nor changes the native scoring
path. Its scores are not calibrated truth probabilities. Pure output-label results
do not measure claim extraction recall, atomicity, span alignment or qualifier
retention; those metrics require their own evaluation.

Both datasets and note references were authored by Agent. Development was exposed
in previous experiments. New test cases use new wording and structures but related
semantic concepts; paired variants within a group are dependent. Correct notes
intentionally provide a warranted comparison, while wrong notes intentionally
describe a different evidence variant. They are controlled interventions, not
independent corroboration, human annotation or end-to-end generated analyses.

No model fine-tuning, new weights, dependency installation, production-default
change, commit, push or merge is part of this run. Earlier untracked work and frozen
sources are preserved. Tracked-file Git checks do not inspect untracked additions;
the delivery verifier separately parses and checks new source files.
