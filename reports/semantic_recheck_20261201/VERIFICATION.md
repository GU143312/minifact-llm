# Verification and reproduction

Date: 2026-12-01 (UTC+8). Repository `GU143312/minifact-llm`.
Branch: `codex/pipeline-repair-20261130`.
Working directory: `.`.
All `python` commands below used `E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe`.

## Before each development freeze

```text
python -m unittest discover -s tests -p test_semantic_judgment.py -v
python -c "from scripts.semantic_recheck import bindings; print('verified bindings:',len(bindings()))"
python -m unittest discover -s tests -p test_semantic_entailment.py -v
python -c "from scripts.entailment_recheck import bindings; print('verified bindings:',len(bindings()))"
```

Observed: 7 semantic-judgment tests and 4 binary-entailment tests passed. Source counts
were 95 for v1 and 99 for v2. Tests verify prompt/data isolation, disjoint fresh claim
census, perturbation conservation, prompt/token boundary checks, complete candidate
plus EOS scoring (a first-token-only shortcut deliberately fails the toy test),
tamper detection, truncated-analysis rejection, logical truth table/conflicts/ties,
option-order-only changes, condition census and development-selection tie policy.

## Model runs

```text
python scripts/semantic_recheck.py dev --directory E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v1_dev_20261201
python scripts/entailment_recheck.py dev --directory E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_dev_20261201 --v1-development E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v1_dev_20261201
python scripts/entailment_recheck.py test --directory E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_test_20261201 --v1-development E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v1_dev_20261201 --development E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_dev_20261201
```

All three exited 0, including their automatic post-run audits. Development v1
completed 24 rows, 144 three-choice scoring calls (432 candidate forwards), 24 generated
analyses. Development v2 completed 24 rows, 96 binary scoring calls (192 candidate
forwards). Fresh test completed 60 inputs, 192 binary scoring calls, 132 prior-method
scoring calls (780 candidate forwards total), plus 192 generated calls for G analyses,
D verdicts and old R cards/verdicts. The complete frozen G selection was made before
fresh inference. S/G and B never receive expected labels or critical-condition notes.

The model snapshot hashes and actual revision, FP16 dtype, eager attention, runtime,
EOS and device map matched the old experiment. Later layers remain CPU-offloaded as
in the original setup; this is not claimed to be entirely GPU-resident. All bound
method/source files remained unchanged after their respective freezes. Fresh input
and expectation canonical hashes match those recorded before v1 development.

Audits replay prompt construction and tokenizer IDs, trace arithmetic, each candidate's
complete score, selection mappings, both Boolean answers and the truth table; compare
every raw call/result and the full expected journal file census, runtime session hash
and all linked development hashes. No pending write remained. This is not an independent
recomputation of every model forward.

## Real-model score-path check: one numerical check failed

```text
python scripts/audit_semantic_score_runtime.py --v1-development E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v1_dev_20261201 --v2-development E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_dev_20261201 --output E:/MiniFact-LLM-runtime/experiments/semantic_recheck_runtime_audit_20261201.json
```

Exited 0 (the script records diagnostics instead of asserting all tolerances pass).
Its pre-run registration fixed six OLD development prompts and tolerances, without
using fresh test cases for this check. Observed:

- Repeated complete candidate-token logprobs matched saved values exactly; max delta 0.
- Candidate choice and actual unconstrained greedy response agreed on all 6 prompts.
- Prefix-only versus candidate-appended first-token logprob differed by up to
  0.21092557907104492 nats, exceeding the registered 0.1-nat tolerance.
- The largest difference was the S prompt for `sem-01-0`. Its selected and greedy
  letter were both C. Other maximum case differences were 0, 0.03125 or 0.07784 nats.

The prefix-path tolerance check therefore **failed**. Its numerical source is not
established. It did not change these six observed choices and does not by itself
explain semantic failure, but it limits claims of score-path equivalence. Preserve
`runtime_score_audit.json` and its registration; do not raise the tolerance afterward
or relabel this check as passed.

## Reports and qualitative review

```text
python scripts/report_entailment_recheck.py --v1-development E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v1_dev_20261201 --development E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_dev_20261201 --test E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_test_20261201 --destination reports/semantic_recheck_20261201
python scripts/review_semantic_analyses.py --directory E:/MiniFact-LLM-runtime/experiments/semantic_recheck_v2_test_20261201 --decisions reports/semantic_recheck_20261201/analysis_review_decisions.json --destination reports/semantic_recheck_20261201
git diff --exit-code
```

Observed: exporters succeeded; registration/metrics copies are byte-identical to the
E: originals; the tracked-file diff is empty. The pre-existing untracked previous
diagnostic and human evidence-review directories were preserved. No commit, push,
merge or production default change was made.

The 36 G analysis reviews are explicitly Agent, not blind, with expected labels and
predictions visible. The detailed qualitative rubric was formed after partial output
inspection and is exploratory. Every displayed analysis quote is copied directly
from its bound raw generation. This review does not change gold, method selection
or acceptance gates, and must not be described as independent human agreement.

Unverified boundaries: news generalization, human agreement on new fixtures, numerical
prefix-path tolerance, causal attribution of the error to any one model component,
and effectiveness of future evidence alignment, arithmetic tools or model changes.
