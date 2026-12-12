# Verification — semantic follow-up, 2026-12-01

Repository: `GU143312/minifact-llm`, branch `codex/pipeline-repair-20261130`.
Starting HEAD: `e8608a042d4c9ebd0e1d771db4e2cff754924fdf`.
Python: `E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe`.
All commands below run from the MiniFact repository root.

## Tests

```powershell
& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' -m unittest tests.test_semantic_numeric_probe tests.test_semantic_followup tests.test_semantic_judgment tests.test_semantic_entailment -v
```

Observed: 16 tests passed, exit 0. They cover FP32 chunked/dense arithmetic,
unchanged weights, captured token positions, hook removal, full-vocabulary
normalization, strict label parsing, frozen scope, existing candidate scoring,
payload isolation, order mapping, truncation, and binary truth-table handling.

An initial `-m pytest tests/test_semantic_numeric_probe.py -q` attempt exited 1
because this environment has no pytest. No dependency was installed; the existing
unittest-compatible suite above completed successfully. The three new numerical
tests were also run alone and passed.

## Actual model execution and export

```powershell
& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' -u scripts/semantic_followup.py run --directory E:/MiniFact-LLM-runtime/experiments/semantic_followup_20261201 *> E:/MiniFact-LLM-runtime/experiments/semantic_followup_20261201.log
& 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe' scripts/report_semantic_followup.py --directory E:/MiniFact-LLM-runtime/experiments/semantic_followup_20261201 --destination reports/semantic_followup_20261201
```

Observed: both exited 0. Completed 18 numerical cases and 12 semantic cases,
including 36 real greedy generations, all EOS-terminated. Export invokes the
offline audit, checks the 18-case census and journal/run equality, recalculates
metrics, and verifies pre-run source and input hashes. Exported registration and
metrics are byte-identical to the E: originals.

Loader validation matched the previous calibration's packages, model revision,
FP16 dtype, eager attention, EOS and CPU/GPU device map. The model weights were
loaded locally at revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`.
TF32 was disabled. The 99 frozen prior method-source bindings remain unchanged.
No fresh fixture or previous result was edited. The read-back prompts and source
hashes were frozen before this run; no response-dependent prompt tuning occurred.

The audit exiting 0 means its saved evidence is internally consistent. It does
**not** mean the scientific criteria all passed: the original 0.1-nat prefix-path
tolerance failed again (maximum 0.3426308632 nats). Saved native candidate scores
repeat exactly; FP32-head and first-token-only comparisons preserve all 18 choices.

The FP32 reference is only a chunked output projection on stored FP16 hidden and
weight values. It does not test a full FP32 decoder. Three fixed-vector controls
and two FP32 chunk sizes are recorded in `diagnostic_evidence.json`.

## Boundaries

The semantic subset was selected after prior outcomes and qualitative reviews
were visible. It is 6 support / 3 contradiction / 3 unresolved cases, not a random
or class-balanced sample. Prior qualitative review was by Agent, not independent
human annotation. Read-back is a text-interpretation task; it cannot establish
evidence-checking accuracy or isolate prompt length as the single causal factor.

Not tested: which exact decoder operator introduces shape-dependent numerical
differences; full-model FP32; adversarially wrong analyst notes under the read-back
prompt; new independent samples; news generalization; benefits of fine-tuning or
changing model size. These remain follow-up questions, not positive findings.

No commit, push, merge, dependency installation or production-default change was
performed. New diagnostics and reports are local untracked additions; pre-existing
untracked work was preserved. `git diff --check` and `git diff --exit-code` passed
for tracked files; new-file and artifact checks are recorded in the manifest.
