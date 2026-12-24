# Verification record

Repository: `GU143312/minifact-llm`, branch `codex/pipeline-repair-20261130`.
Date: 2026-12-01 (UTC+8).
Python: `E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe`.
Working directory: `.`.

Before inference:

```text
python -m unittest discover -s tests -p test_relation_semantic.py -v
python -m unittest discover -s tests -p test_relation_v2.py -v
python -c "from scripts.relation_semantic import bindings; print('verified source bindings', len(bindings()))"
```

Observed: 5 semantic tests passed, 2 existing v2 grammar tests passed; 88 source
bindings verified. Tests cover balanced triplets and no gold in payloads, neutral
perturbations, unchanged original prompts, enumeration-only controls, all three
label grammar paths with invalid early EOS rejection, and failure of stable-wrong
outputs to count as correct sensitivity or invariance.

Executed with the same local Python:

```text
python scripts/relation_semantic.py run --directory E:/MiniFact-LLM-runtime/experiments/relation_semantic_20261201
python scripts/report_relation_semantic.py --directory E:/MiniFact-LLM-runtime/experiments/relation_semantic_20261201 --destination reports/relation_semantic_20261201
```

Observed: both processes exited 0. The run automatically called `summarize` after
completion, which reloaded raw journals and replayed all 368 calls and source hashes.
All 200 mapped outputs passed their constrained grammar paths and first-token greedy
score check; all 168 final verdicts parsed; no generation lacked EOS. The logged audit
counter `decision_traces=368` includes mapper traces because the same trace-auditing
helper is reused; it does not mean there were 368 final decisions.

Actual dtype, revision, attention implementation, runtime versions, device map and
terminator were compared with the frozen expected runtime and matched. This includes
the pre-existing CPU offload for later model layers; this run is not described as
entirely GPU-resident. Model snapshot hashes also matched v2 before inference.

Registration and metrics exports are byte-identical to the E: originals. Export
generation recomputes tables from audited outputs, not manually entered scores.
`supplementary.json` is explicitly an exploratory analysis added after registration;
it is not a new model run or an extra frozen acceptance gate.

After export, ran the standalone audit and exporter again:

```text
python scripts/relation_semantic.py summarize --directory E:/MiniFact-LLM-runtime/experiments/relation_semantic_20261201
python scripts/report_relation_semantic.py --directory E:/MiniFact-LLM-runtime/experiments/relation_semantic_20261201 --destination reports/relation_semantic_20261201
git diff --exit-code
```

Observed: all succeeded, the existing metrics/report were reproduced without
overwriting different content, and the tracked-file diff was empty.

The source files bound at registration were not edited during inference. Existing
tracked files have no diff; the unrelated pre-existing untracked
`reports/evaluation_basis_20261201/` was left untouched.

Unverified boundaries: no independent human adjudication of the new fictional
expectations; no independent recomputation of every model forward pass; no claim of
news generalization, training benefit, or statistically significant improvement.
No replacement deployment, commit, push or merge was performed.
