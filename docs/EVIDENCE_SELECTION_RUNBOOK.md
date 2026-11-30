# Evidence-selection S1 execution and delivery

The prospective scientific specification is [EVIDENCE_SELECTION_PROTOCOL.md](EVIDENCE_SELECTION_PROTOCOL.md). This runbook documents execution; it cannot change the frozen policy or selection rule. All inference and selection sources are bound in the 65-file freeze. Post-run publication/verification helpers do not alter inference, labels or the registered metrics; their hashes belong in the delivery manifest.

Use PowerShell in the repository root. Large files remain external:

```powershell
$py = 'E:/MiniFact-LLM-runtime/.venv/Scripts/python.exe'
$run = 'E:/MiniFact-LLM-runtime/experiments/evidence_selection_20261201'
$cache = 'E:/MiniFact-LLM-runtime/hf-cache'
$env:MINIFACT_TEST_TOKENIZER = "$cache/models--Qwen--Qwen2.5-3B-Instruct/snapshots/aa8e72537993ba99e69dfaafa59ed015b17504d1"
& $py -m unittest discover -s tests
node --test tests/annotation_app.test.cjs
& $py scripts/pipeline_adjustments.py check-data --bundle data/pipeline_repair_v1
```

The 2026-12-01 registration includes a ZIP of all 65 source files and the exact freeze. Both hashes are recorded before inference. Do not rerun these commands into an existing registered study to obtain another candidate outcome:

```powershell
& $py scripts/evidence_selection.py freeze --stage dev --output "$run/dev.freeze.json"
& $py -u scripts/evidence_selection.py run --freeze "$run/dev.freeze.json" --output "$run/dev.run.json" --cache-dir $cache
```

The runner records each generated response in `dev.run.journal/arm_NNN/call_NNN.json` before parsing it, then writes one immutable arm result. It assembles `dev.run.json` only on completion. Read the append-only inference log for progress. If interrupted, preserve logs and failure files. `--resume` replays completed journal calls with their original measured costs; mismatched prompts, unresolved `.pending` files and completed aggregate outputs fail closed. Recover a pending write only after checking its complete bytes and binding; never erase it and regenerate a call to get a preferable outcome.

After completion, tokenizer audit, registered scoring and selection are separate commands:

```powershell
& $py scripts/evidence_selection.py audit --run "$run/dev.run.json" --freeze "$run/dev.freeze.json" --cache-dir $cache --output "$run/dev.audit.json"
& $py scripts/evidence_selection.py evaluate --run "$run/dev.run.json" --freeze "$run/dev.freeze.json" --output "$run/dev.metrics.json"
& $py scripts/evidence_selection.py select --run "$run/dev.run.json" --freeze "$run/dev.freeze.json" --output "$run/dev.selection.json"
```

Only `selected_arm == "S"` allows the next commands. H is never selectable. If S fails, stop here and publish the negative result. If it qualifies, freeze unchanged code and inputs separately, execute each once, and audit each complete output:

```powershell
& $py scripts/evidence_selection.py freeze --stage test --selection "$run/dev.selection.json" --output "$run/test.freeze.json"
& $py scripts/evidence_selection.py run --freeze "$run/test.freeze.json" --output "$run/test.run.json" --cache-dir $cache
& $py scripts/evidence_selection.py freeze --stage semantic --selection "$run/dev.selection.json" --output "$run/semantic.freeze.json"
& $py scripts/evidence_selection.py run --freeze "$run/semantic.freeze.json" --output "$run/semantic.run.json" --cache-dir $cache
```

The test stage is the original unrun 120-case D/F/S comparison; semantic is S on the exposed 60-case subset. Before the conditional semantic run, bind the existing private adjudication file and rubric hashes in an external registration. Use `benchmark_eval.semantic.prepare_packet(..., arms=('S',))`, `validate_review` and `summarize` for the separate Agent reference assessment. Do not upload private identity/confirmation fields. Record uncertainty and the evaluator's actual known provenance; do not invent a model serving revision. No final human semantic acceptance is implied.

For development publication:

```powershell
$out = 'reports/evidence_selection_20261201'
& $py scripts/report_evidence_selection.py prepare --runtime $run --output $out
# Agent reads every packet case and writes agent.review.json with separate reasons.
& $py scripts/report_evidence_selection.py publish --runtime $run --output $out
& $py scripts/verify_evidence_delivery.py --runtime $run --history 'E:/MiniFact-LLM-runtime/experiments' --output "$out/verification.json"
& $py -m unittest tests.test_evidence_delivery
```

The packet includes all invoked H/S reviews, not just accepted citations or improved cases. Agent case judgments of fact completeness, qualifier/attribution retention and evidence sufficiency have separate denominators. There is no independent atomic reference for these development cases, so do not report a reference-based fact-recall percentage. Review all generated invalid/abstained cases; do not infer sufficiency from literal matching or from an inherited gold label.

Before pushing, check source ZIP CRC/hash bindings, old 58 sources, historical publication manifests, D/F historical reproduction, H/diagnostic-B reproduction, H/S proposal-branch equality, journal-to-aggregate equality, public counts, local links, privacy and staged bytes. Report any mismatch explicitly. Publish code/results to the existing PR without merging, and keep all large raw artifacts on E:.
