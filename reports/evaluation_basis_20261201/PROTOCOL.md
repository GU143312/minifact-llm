# Small evaluation-basis check — 2026-12-01

The ongoing experiment continues unchanged. This is an offline review of 30 already-exposed cases, with no model inference, training, web fact lookup, source repair, old-label modification or new candidate tuning. The parallel experiment's new predictions are not inputs to this review.

## Selection and disclosure

Before opening the new packet, prepare all 13 earlier candidate repair opportunities, 8 benchmark-correct controls (4 earlier decisive, 2 insufficient, 2 ambiguous), 8 errors (4 insufficient, 4 ambiguous), and the one earlier decisive label/date conflict. `prepare.py` selects by fixed SHA256 order with seed 42 and reorders aliases EB01–EB30. This is a purposive diagnostic panel, not a random accuracy sample. The mapping preserves excluded-field provenance; the review packet contains only source, context and complete supplied QA.

The same Agent has prior knowledge of aggregate outcomes and the 13 opportunity descriptions. Hiding labels does not remove that knowledge. This is not independent blind review, a second person, a new model experiment or human ground truth. Do not calculate kappa as independent agreement. No human confirmation is fabricated.

## Two explicit interpretation contracts

1. **Complete statement:** Assess the entire source at its stated historical context, including material time, quantity, modality, attribution and scope. Distinguish asserting X from asserting that someone said X. A supported material contradiction can refute a conjunction even if other conjuncts lack coverage; complete support requires all material assertions. Interpret ordinary language reasonably: no artificial demand to repeat every background fact in every answer.
2. **Narrow focal target:** Write the exact narrower target suggested by the QA and state which original assertion or context would be omitted/changed. Evaluate it separately. If unchanged, say so. Narrowing is a diagnostic interpretation, not an authorized replacement of the original task or a way to improve the historical score.

For both, choose `supports`, `contradicts`, `insufficient` or `ambiguous`. Question wording is not by itself proof of its presuppositions. A direct yes/no answer must be read with its question. Treat the QA as supplied reference assertions, not independently authenticated real-world truth. Missing information is not a contradiction. Different time/population/unit is not automatically a contradiction. If semantics or QA conflict admits competing reasonable readings, keep uncertainty.

Each review includes: full verification target; material assertions; focal target and change; both relations; literal answer excerpts with QA IDs (or explicit empty evidence if absent); separate time/quantity/negation/modality/scope/attribution notes; precise missing information; reasons; and a proposed human confirmation question. Do not infer the model's private reasoning or a verified factual error from benchmark disagreement.

## Freeze and join

Write and hash `review.json` before reading the selection mapping or historical per-case answers. Then create a separate joined comparison with the old audit and benchmark outcomes. Changes are interpretation disagreements, not new gold or measured model improvements. Preserve the first review; any later correction requires a separately recorded version and reason.

Use a small human-review priority list to expose the strongest task-definition disputes, but describe all 30 as not independently human-confirmed. Lack of available human review limits conclusions; it does not authorize calling Agent rechecking independent validation.

## Validation and reporting

Verify deterministic selection, all 30 complete rows, no hidden fields in the input packet, exact full QA copying, literal evidence excerpts and their source indexes, SHA binding of source materials and the review, no changes to earlier labels/results, and counts directly from joined rows. Report source changes if any; do not silently use a newer source snapshot.

Report contracts separately, each prior selection stratum, earlier-audit differences, sufficiency/ambiguity, unresolved questions and human-review needs. Do not generate a combined pass rate, estimated accuracy gain, model ceiling, independent annotation score or outcome for the concurrent experiment. Store only project data and audit artifacts; no private planning or identity files.
