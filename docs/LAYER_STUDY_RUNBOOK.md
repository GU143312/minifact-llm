# Layer diagnosis and prospective H validation: execution

The scientific design is frozen in [LAYER_STUDY_PROTOCOL.md](LAYER_STUDY_PROTOCOL.md). This is a separately registered study after S1 stopped; it does not replace S with H in the old registration. H is the sole automatic candidate and uses the unchanged historical implementation. The new diagnostic selector and checked inputs cannot become candidates after seeing outputs.

The registration binds 69 execution files, all model settings and calibration, the earlier S1 results, project data, 12 Agent references and two balanced halves of the 120-case validation. The original 65 execution files remain byte-identical. Post-run report helpers, delivery tests and this runbook are outside the execution contract and separately hashed in the publication manifest.

Use the repository root and the fixed external environment. These commands describe this completed registration; do not rerun into its paths or tune on the exposed 120 to obtain a preferable result.

```powershell
$py = 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe'
$run = 'E:/MiniFact-LLM-runtime/experiments/layer_study_20261201'
$old = 'E:/MiniFact-LLM-runtime/experiments/evidence_selection_20261201'
$cache = 'E:/MiniFact-LLM-runtime/hf-cache'
$env:PYTHONIOENCODING = 'utf-8'
$env:MINIFACT_TEST_TOKENIZER = "$cache/models--Qwen--Qwen2.5-3B-Instruct/snapshots/aa8e72537993ba99e69dfaafa59ed015b17504d1"
& $py -m unittest discover -s tests
& $py scripts/layer_study.py register --prior-run "$old/dev.run.json" --prior-freeze "$old/dev.freeze.json" --output "$run/registration.json"
```

Before inference, the execution files, `data/layer_diagnostic_v1/agent_reference.json` and original `registration.json` were copied into `source_snapshot.zip` under their repository-relative names. Its SHA256, registration SHA256 and test-log SHA256 are bound in `preflight.json` on E:. The raw registration retains original machine paths for replay. Public registration/freeze views substitute path aliases, are explicitly marked **non-executable**, and include original file hashes; do not mistake their bytes for the original hash-bound files.

The three stages are sequential; each later freeze binds the completed earlier run and rechecks its audit. Every stage runs in a fresh Python process to release GPU resources.

```powershell
& $py scripts/layer_study.py freeze --stage selection --registration "$run/registration.json" --output "$run/selection.freeze.json"
& $py -u scripts/layer_study.py run --freeze "$run/selection.freeze.json" --output "$run/selection.run.json" --cache-dir $cache
& $py scripts/layer_study.py audit --run "$run/selection.run.json" --freeze "$run/selection.freeze.json" --cache-dir $cache --output "$run/selection.audit.json"
& $py scripts/layer_study.py evaluate --run "$run/selection.run.json" --freeze "$run/selection.freeze.json" --output "$run/selection.metrics.json"

& $py scripts/layer_study.py freeze --stage diagnostic --registration "$run/registration.json" --previous-run "$run/selection.run.json" --output "$run/diagnostic.freeze.json"
& $py -u scripts/layer_study.py run --freeze "$run/diagnostic.freeze.json" --output "$run/diagnostic.run.json" --cache-dir $cache
& $py scripts/layer_study.py audit --run "$run/diagnostic.run.json" --freeze "$run/diagnostic.freeze.json" --cache-dir $cache --output "$run/diagnostic.audit.json"
& $py scripts/layer_study.py evaluate --run "$run/diagnostic.run.json" --freeze "$run/diagnostic.freeze.json" --output "$run/diagnostic.metrics.json"

& $py scripts/layer_study.py freeze --stage test --registration "$run/registration.json" --previous-run "$run/diagnostic.run.json" --output "$run/test.freeze.json"
& $py -u scripts/layer_study.py run --freeze "$run/test.freeze.json" --output "$run/test.run.json" --cache-dir $cache
& $py scripts/layer_study.py audit --run "$run/test.run.json" --freeze "$run/test.freeze.json" --cache-dir $cache --output "$run/test.audit.json"
& $py scripts/layer_study.py evaluate --run "$run/test.run.json" --freeze "$run/test.freeze.json" --output "$run/test.metrics.json"
```

Read the append-only inference logs for progress. Each complete call is saved before parsing in `<stage>.run.journal/arm_NNN/call_NNN.json`; each arm result is saved once, and the aggregate appears only after completion and audit. If interrupted, preserve failure records and use `run --resume` on the exact freeze/output. Prefix prompts, generation parameters, source bindings, completed outputs and unresolved `.pending` writes are checked; never discard a call and regenerate it to improve scores. Resume preserves measured original call times.

After the diagnostic stage, the Agent reads all 12 cases and records separate evidence-sufficiency judgments and explanations in external `diagnostic.agent_review.json`. This is a same-Agent, post-run review, not a second independent assessor. The publication validator checks its run/reference hashes, case coverage, fixed labels/flags, actual outputs, QA IDs and literal source positions. It cannot certify the semantic judgment itself.

After all three stages complete:

```powershell
$out = 'reports/layer_study_20261201'
& $py scripts/report_layer_study.py --runtime $run --output $out
& $py scripts/verify_layer_delivery.py --runtime $run --output "$out/verification.json"
& $py -m unittest tests.test_layer_delivery -v
```

The report exporter also independently recounts full-test and half-cohort metrics directly from the prediction ledger. The delivery verifier checks every immutable journal against its aggregate, measured cost sums, source ZIP CRC/hashes, all historical publication manifests and repeated D calls inside H. Repeated identical greedy prompts are execution checks, not independent model trials. Token audits reconstruct prompts and score arithmetic; they do not rerun logits or prove evidence sufficiency.

Review all invoked H test reviews, including refusals/invalid responses, solely to explain outcomes. Do not change H, thresholds, gold labels or test subsets. The main report must separate the prespecified stability decision, absolute classification targets, diagnostic observations, costs and unassessed semantic acceptance. Mark the 120 as exposed even if H fails. Old protocols/reports retain their historical stop statements; current README and dataset-use notes describe the new exposure.

Before publication, verify staged bytes and report hashes, local links, privacy and file sizes. Publish only project code, compact results and Agent provenance; large raw runs, per-token records, model cache and ZIP stay on E:. Shared planning documents, private confirmations and personal identities are excluded. Update the existing PR without merging or changing the default method.
