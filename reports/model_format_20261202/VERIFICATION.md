# Verification record — 2026-12-02, UTC+8

Repository: `GU143312/minifact-llm`, branch `codex/pipeline-repair-20261130`.
Tracked HEAD at execution: `e8608a042d4c9ebd0e1d771db4e2cff754924fdf`.
Study additions are local files; HEAD alone does not identify them. Exact source
hashes are bound by the registrations and final artifact manifest.

Python for all commands:
`E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe`.
Commands below run from `.`.

## Tests and observed outcomes

```powershell
E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe -m unittest tests.test_model_format tests.test_model_format_bf16 -v
```

8 tests passed. Coverage includes the 45-case census and 234 conditions per model,
absence of reference leakage, equality of non-label prompt text, exact parsing,
invalid/truncated answer handling, arithmetic/date references, rejection of altered
official bytes, paired improvements/regressions, symmetric precision changes and
rejection of modified amendment inputs or sources.

```powershell
E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe scripts/model_format_bf16.py freeze --directory E:/MiniFact-LLM-runtime/experiments/model_format_bf16_20261202
E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe -u scripts/model_format_bf16.py run --directory E:/MiniFact-LLM-runtime/experiments/model_format_bf16_20261202 --model 7b
E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe -u scripts/model_format_bf16.py run --directory E:/MiniFact-LLM-runtime/experiments/model_format_bf16_20261202 --model 3b
```

Freeze and both runs exited successfully. Each model completed 45 cases and 234
evaluation calls. All calls saved actual greedy token IDs, raw selected-token
logprobs, full-vocabulary entropy, prompt IDs, generation settings, elapsed time
and peak CUDA allocation. No formal BF16 call failed or required a restart.
Both revisions, all parameter dtypes (BF16), eager attention and actual device
maps are retained. All 13 official 7B file checks passed before loading; the 3B
snapshot also matched its frozen hashes. No weights or large offload files were
placed in the repository.

```powershell
E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe scripts/report_model_format.py --directory E:/MiniFact-LLM-runtime/experiments/model_format_bf16_20261202 --destination reports/model_format_20261202
E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe scripts/verify_model_format_delivery.py --directory E:/MiniFact-LLM-runtime/experiments/model_format_bf16_20261202 --destination reports/model_format_20261202
```

Both exited successfully. Export applies the amendment audit and the unchanged
original metric implementation. Delivery verification replayed **468 calls and
1364 generated tokens without model inference**, checked 234 cross-model prompt
pairs, and confirmed identical prompt text and token IDs. Generation settings,
EOS, decoding, token trace order, finite logprobs/entropy and parsed relations all
matched. Both runtime versions and all non-checkpoint settings were identical.
This replay verifies saved records, not a second model rerun.

All 111 original frozen sources and 6 amendment sources matched. The 15 study,
amendment and delivery files passed applicable Python AST / whitespace checks.
The 34 files in the three previous report manifests were unchanged. Both model
runs remained bound to their registration and session hashes; the earlier 3B FP16
run's registration/session bindings were also intact.

## Preserved failure and amendment

The original FP16 3B run completed; the original FP16 7B run failed at the neutral
warm-up, with **zero formal 7B evaluation cases**. Do not count this as 0/36.
`scripts/diagnose_model_format_runtime.py` located the first observed nonfinite
hidden output at layer 27, followed by all-NaN vocabulary logits.
`scripts/preflight_model_format_bf16.py` produced `OK` and EOS with finite scores
on the same neutral input. The precise overflowing operation was not identified.

The new registration, created before any formal 7B outcome, binds these diagnostic
artifacts and the earlier 3B run. Both models then reran BF16 on the unchanged
corpus. Earlier 3B outcomes had already been inspected; this exposure is recorded.
The six historical 3B controls retained identical generated token sequences under
BF16, but maximum token-logprob difference was 0.42212681472301483 nat. This is a
descriptive precision bridge, not a zero-difference acceptance test.

## Unverified boundaries and decision

No independent human validation of these new synthetic references, no new news
generalization test, no extraction/qualifier/span evaluation, no fine-tuning and
no pure causal identification of model size. The previous prefix-path tolerance
failure remains unresolved. All four cells failed the separate semantic-class,
order-stability, all-order correctness and elementary-anchor screening gates;
format validity passed in every cell. No production promotion was made.

Full BF16 journals and run records remain at
`E:/MiniFact-LLM-runtime/experiments/model_format_bf16_20261202`.
The initial attempt and neutral probes remain at
`E:/MiniFact-LLM-runtime/experiments/model_format_20261202`.
`artifact_manifest.json` binds the delivered report files, source files, complete
BF16 JSON artifacts and preserved parent evidence. Raw download logs and any
private shared planning document are not included in this report directory.
