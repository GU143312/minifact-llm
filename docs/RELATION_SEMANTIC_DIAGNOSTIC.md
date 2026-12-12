# Relation semantics diagnostic — prospective protocol

Purpose: distinguish semantic evidence sensitivity, relation-label bias, output-format
burden, and downstream disagreement after the v2 news run produced 240 `supports` cards.
No prior source, news input, gold verdict or completed run is changed. This diagnostic
does not authorize a larger news test, training, model substitution or promotion.

## Samples and provenance

Agent-authored fictional records, explicitly marked fictional. Eight groups cover
entity, event/date, people versus doses, strict numeric thresholds with year scope,
negation, universal scope, attributed content, and before/after comparison.
Each group fixes one claim and supplies three evidence packets: support,
contradiction, unresolved. There are 24 primary cases, eight per relation.
Paired evidence variants isolate the relevant fact or missing bridge; this is not
a perfectly factorial design with one universal changed field across all groups.

One variant per group (cycling S/C/U) also receives a neutral framing/distractor
rewrite and a reversed QA order: 16 perturbations, 40 inputs total. The rewrite
retains the decisive sentence verbatim; it tests shallow invariance only, not
arbitrary paraphrase robustness. Each packet has one relevant QA and one distractor.
URLs, case IDs, gold, dimension expectations and explanations never enter prompts.
All primary claims, evidence, expectations and accepted dimension labels are frozen
before inference. These are authored diagnostic expectations, not human-adjudicated
news labels. Several missing-bridge cases accept more than one reasonable check
word; the full accepted sets are visible in the registration, not fitted to output.

## Conditions

- D: unchanged direct evidence judge, all 40 cases.
- C/R: unchanged v2 card mapper (generic/checklist) and unchanged final judge, all 40.
- R1/R2: same R except cyclic order of the three relation words in the first-line
  instruction; all 24 primary cases. Same grammar, IDs, six check-word choices and
  final judge. This changes prompt enumeration only; not token IDs or grammar order.
- L0/L1/L2: relation-only mapper with explicit relation meanings and the same R
  checklist, cyclic enumeration, all 24 primary cases. Same model and greedy
  constrained generation. This jointly changes task complexity and prompt wording;
  an improvement cannot be attributed solely to shorter output or grammar removal.

Total 368 actual calls: 128 full cards, 72 single relations, 168 final verdicts.
Within each case conditions rotate deterministically using the existing order helper.
No tuning, retries for wrong answers, example additions or condition selection during
the run. Interrupted completed calls replay from immutable journals. Any protocol
change requires a new version and run directory, with the original failure retained.

Model: local Qwen2.5-3B-Instruct at revision
`aa8e72537993ba99e69dfaafa59ed015b17504d1`, FP16/eager, seed 42,
greedy, unchanged config, caps 64 for mapping and 16 for final verdict.
Weights and runtime must equal v2. Grammar allows all three relation token paths.
Capture raw first-step scores of every allowed token and verify greedy selection;
raw generated-token log probabilities are not truth probabilities.

## Separate measures and acceptance

Report primary counts with explicit denominators, separately:

1. Relation correct for S/C/U (8 each), output-label distribution, all-three-correct
   triplets (8). A constant answer must fail triplet sensitivity.
2. Critical dimension check acceptable, by dimension, using the frozen per-case
   labels. Do not score all six equally when only one is decisive. Full cards remain
   available for qualitative inspection. This is not a claim-extraction recall metric.
3. Final verdict correct for S/C/U; correct-card/wrong-final, wrong-card/correct-final,
   and total card/final conflicts. Agreement alone does not demonstrate causal use.
4. For each perturbation: relation and verdict unchanged, and both-correct counts.
   Stable wrong output is not successful understanding.
5. Cyclic-order agreement and all-orders-correct (24 each), selection of the first
   listed option by order, per-order class accuracy, raw allowed first-token scores.
6. Audit: complete census, prompt/token replay, constrained path verification,
   score arithmetic, journals and source/model hashes; costs and generated logprobs.

Diagnostic gates are distinct: R >=7/8 in each relation, all eight complete triplets
correct, all critical checks acceptable, 8/8 unchanged relation under each neutral
perturbation, 24/24 unchanged under option order, and no correct R card lost by its
final judge. Do not combine gates into an overall pass-rate. A gate failure locates
a problem; even passing these small synthetic cases does not establish news accuracy.
No statistical significance claim: the 40 rows are related and not independent samples.

## Reproduction and interpretation boundary

Run `python -m unittest discover -s tests -p test_relation_semantic.py -v` and the
existing v2 grammar tests before freezing, then:

```text
python scripts/relation_semantic.py run --directory E:/MiniFact-LLM-runtime/experiments/relation_semantic_20261201
python scripts/relation_semantic.py summarize --directory E:/MiniFact-LLM-runtime/experiments/relation_semantic_20261201
```

Large journals stay on E:. Registration, small metrics and a readable report may be
copied into the repository after audit. No shared planning document or private human
review material is included. Auditing validates logged logits and arithmetic; it does
not independently recompute all model forward passes. Card/verdict disagreement
does not by itself establish whether the judge causally used the card. Label-only
controls still use lexical labels and constraints; no conclusion about unconstrained
reasoning or a model-wide capability ceiling follows from these controls alone.
