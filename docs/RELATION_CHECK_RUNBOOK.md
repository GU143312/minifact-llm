# Relation-card experiment: execution and replay

The design is recorded in [the prospective protocol](RELATION_CHECK_NEXT_PROTOCOL.md). Its opening status describes when it was written; completed execution status and the decision belong in the dated report. The protocol and historical results remain immutable.

## Conditions

- D is `next_eval.backend.EvaluationBackend.run(..., 'D')` without changes.
- C and R each make one relation-card call (64 output tokens maximum) followed by one decision call (16 maximum). Both see the complete original statement, context and all QA. The same final prompt consumes a valid card. C uses a generic mapping instruction; R adds the registered checklist.
- Card indexes are integers referring to E1, E2, etc. Invalid JSON, duplicate fields, non-integer/duplicate/unknown indexes, an invalid relation or check string, or missing EOS invalidates the card. There is no retry: keep the raw call, discard the card and use the original D final prompt and inputs.
- Gold, case identifiers, URLs, prior D answers and Agent annotations are absent from generated requests. The frozen Agent audit is joined after execution for diagnostic scoring only.
- The 120 previous validation examples are now **exposed development data**. C is a control, not an alternative candidate to promote after results.

## Frozen registration and run

Commands below describe the completed workflow; use the existing registration and journals for audits. Do not issue another registration or fresh run merely to obtain a preferable result.

```powershell
$env:MINIFACT_TEST_TOKENIZER='E:/MiniFact-LLM-runtime/hf-cache/models--Qwen--Qwen2.5-3B-Instruct/snapshots/aa8e72537993ba99e69dfaafa59ed015b17504d1'
E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe -m unittest discover -s tests -v

E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe scripts/relation_study.py register --output E:/MiniFact-LLM-runtime/experiments/relation_check_20261201/registration.json --prior-run E:/MiniFact-LLM-runtime/experiments/layer_study_20261201/test.run.json

E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe scripts/relation_study.py run --registration E:/MiniFact-LLM-runtime/experiments/relation_check_20261201/registration.json
```

Registration freezes exact prompt strings, 73 source/protocol files, data and historical audit bindings, the calibrated runtime, and hashes of all 11 files in the pinned local model snapshot, including weights. Inference checks the actual dtype, revision, attention implementation, device map and package versions. It performs deterministic greedy generation; there are no model trials to select prompt wording before this run.

The output path is bound by registration. Each completed generation is saved before parsing in `development.run.journal/arm_NNN/call_NNN.json`. Each arm has a case/condition binding. Arm order rotates across samples. A completed output cannot be overwritten. For an infrastructure interruption, inspect any failure or pending files first; explicit `--resume` replays exact stored calls and only continues a missing suffix. It does not resample existing calls. Do not remove journals or overwrite a registration to bypass these constraints.

## Evaluation without model inference

```powershell
E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe scripts/relation_study.py evaluate --registration E:/MiniFact-LLM-runtime/experiments/relation_check_20261201/registration.json --output E:/MiniFact-LLM-runtime/experiments/relation_check_20261201/development.metrics.json --cache-dir E:/MiniFact-LLM-runtime/hf-cache

E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe scripts/report_relation_study.py --runtime E:/MiniFact-LLM-runtime/experiments/relation_check_20261201 --output reports/relation_check_20261201
```

The first command reconstructs all prompts and decoded outputs with the pinned tokenizer, checks stored score arithmetic and control flow, and computes paired differences. The second independently checks raw journals, complete input projection, classification counts, risks, corrections/harms and the development decision. It does not call the model or treat a valid citation as semantic proof. Existing metrics/publication paths are protected against overwriting; an additional read-only audit can use a new audit-output filename with the `audit` subcommand.

All seven development checks must pass. Baseline prompt/token reproduction is an additional integrity requirement. Any failure stops this registration: no second candidate, revised prompt, new threshold or new 200-case evaluation. A positive development result only authorizes preparing the separately specified fresh validation cohort; it does not establish stable gain or human semantic acceptance. The 80% absolute target is reported separately from the six-net-correction development threshold.

Raw model records, local model weights and execution logs stay on E:. Public artifacts contain compact predictions, card outputs, counts, hashes, protocols and reports. They exclude private confirmations and shared planning documents.
