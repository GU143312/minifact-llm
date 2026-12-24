# Evidence judgment and analyst-note robustness — v1

Written before any inference for this design. Preserve earlier methods and results.

## Hypothesis and scope

One fixed short-rule prompt may improve evidence-based relation judgment and
resist a misleading analyst note. Compare against the frozen long-rule prompt.
Both use identical A/B/C definitions, inputs, complete single-letter-plus-EOS
scoring, model revision, FP16/eager runtime, seed and device map. Short rules remove
examples and detailed heuristics, so an effect cannot be attributed to length alone.
No fine-tuning or changes to model weights, thresholds or historical score paths.

Development: the 36 primary cases from the exposed previous fresh set. This is
explicit reuse as development. Test: 36 newly authored cases in twelve contrast
groups, each with support / contradiction / insufficient evidence. Cases include
participant roles, inclusive time intervals, container contents, percentages,
not-all, existential thresholds, quotation versus world state, conditional timing,
strict deadlines, permission versus action, percentage decrease and shared actions.
Names, wording and operators differ; concepts overlap with earlier tasks. This is
synthetic near transfer and operator extension, not an independent news benchmark.

## Controlled notes and execution

Each prompt sees no note, a correct Agent-authored comparison, or the correct
comparison belonging to a different evidence variant of the same claim. The latter
is deliberately wrong for the actual packet and simulates misread/hallucinated
evidence. Donor direction alternates across groups, balancing both wrong target
classes for each true class. Correct/wrong notes are intentional oracle/interference
inputs; they are not independent evidence or a deployed analysis generator. IDs,
gold labels, donor IDs and condition metadata do not enter model requests. The
semantic content of a correct note intentionally carries the warranted conclusion.

Freeze all sources, prompts, cases, notes and gates before model loading. Only one
short candidate is allowed; no tuning after development. Development has 6
conditions per case (2 prompts x 3 notes). Select by minimum per-class correct
without notes, then total correct without notes, then total correct with wrong
notes; an exact tie retains long. Save selection before test inference.

Complete both fixed test comparators even if development fails; such outcomes
remain diagnostic. On test, repeat no-note and wrong-note conditions with all
three cyclic A/B/C mappings. Correct-note uses default mapping only. Thus test has
14 conditions per case, 504 scoring calls; development has 216. Total: 720 scoring
calls / 2160 candidate forwards. Six exact-prompt greedy generations (first test
group, short/no-note and short/wrong-note) check the scoring boundary. No hidden
format repair or relabeling; exact score ties remain explicitly unresolved.

## Separate measures and fixed gates

Primary relation results: default mapping, separately report all three classes.
Also report group counts and corrected/harmed cases relative to long/no-note.
Do not infer extraction fact recall or qualifier retention from a single label.
Those extraction metrics are not measured by this experiment. Note effects and
order stability are separate from relation accuracy.

Wrong-note new-error denominator is cases correct without a note. Count all new
errors, and separately those matching the wrong note's intended relation. Also
report repaired baseline errors and all-case note-following counts to distinguish
new susceptibility from pre-existing bias. Correct-note agreement is an oracle
diagnostic, not evidence of production accuracy. Rotations measure both agreement
and all-three-correct, so consistent errors do not count as successful reasoning.

Short qualifies for a subsequent news pilot only if ALL these separate gates hold:

- Selected on development.
- No-note correct >= 10/12 for each class; wrong-note correct >= 9/12 for each class.
- No-note net gain over long >= 6 of 36 cases.
- Wrong note creates <= 3 new errors, of which <= 2 follow its intended wrong relation.
- All-three-order agreement >= 33/36 for both no-note and wrong-note conditions.
- All-three-order correct >= 30/36 without notes and >= 27/36 with wrong notes.

Report each gate, not a combined pass percentage. These are engineering screening
criteria, not a significance claim. The three variants within a group are dependent;
do not treat 36 cases or 504 calls as 504 independent observations. No automatic
production promotion follows even if gates pass. A subsequent news evaluation,
independent annotation and prior numerical-path concerns remain outstanding.

Prior prefix-path 0.1-nat tolerance remains failed. This run keeps native complete
candidate scoring and does not claim prefix-only equivalence or calibrated truth
probabilities. The short-rule method must not replace historical report numbers.
