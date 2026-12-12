# Final fresh screen, frozen before execution

2026-12-02. Choose the one bounded-calculation + Qwen3B/minimal fallback candidate.
Development: 30/36 versus minimal 24/36, six corrected and none harmed, but the
insufficient-evidence class remains 6/12 and anchors 8/9. Therefore this is a
candidate for evaluation, not an accepted general verifier. NLI candidates and
7B were evaluated and not selected. Their failed results remain intact.

Primary fresh corpus: 36 cases in 12 three-way groups, plus nine anchors and nine
separate boundary probes. New entities/events/values/phrasing, but same conceptual
families. Agent-authored, not independent human gold. Its text was prepared before
the parser and visible to its author; no inference outcome was used in development.
An additional 48 seeded numerical cases (16 groups) are materialized only after
the implementation freeze. Those test the declared grammar, not open-language
generalization. Independent integer/Decimal calculations provide their labels.

Freeze implementation, test generators, inputs, labels and settings before any
test execution. No post-test tuning. Preserve every attempted configuration.
Actual new Qwen3B BF16 calls on the 45 primary/anchor inputs:
- raw semantic prompt under three option orders;
- minimal prompt under three orders of its response-label list;
- minimal prompt with answer-before-question JSON key order;
- minimal prompt with one explicitly unrelated extra QA.
Thus 360 primary/anchor calls, 9 boundary calls and 48 numerical-stress calls.
The hybrid reuses those identical minimal calls when its parser is out of scope;
do not count those reused calls as independent generations. Numeric routing is
independent of option lists. Adding a QA can deliberately exit the strict parser.

Report class accuracy, validity, anchors and net corrected/harmed separately.
Existing primary gates: each class >=10/12, valid >=35/36, option-order agreement
>=33/36, all-three-order correctness >=30/36, all anchors 9/9. Improvement gate:
at least six net improvements and no class regression against minimal (stronger
control); also show raw comparison. Do not lower a failed gate. Evidence-format
robustness is a separate three-condition measurement (original, key order,
irrelevant QA), with 33/36 agreement and 30/36 all-condition correctness reported
as additional screens, not substituted for label-order stability. Bootstrap 12
whole groups. Stress cases and rotations do not enlarge the primary sample.

The nine boundary probes test long evidence, conflicting evidence and missing
bridges. A contradictory packet needs review, not an automatic three-way gold.
The current candidate has no general conflict detector; count that limitation
explicitly rather than relabeling the probes to fit its output.

Transfer diagnostic: all 200 existing public news inputs, with complete text,
one fresh minimal baseline call each, and hybrid route/replay. They are exposed,
not new held-out news. Show strict-relation outputs, coverage and disagreement
with inherited binary truth labels descriptively, with no official relation
accuracy and no human-gold claim. No source authentication or retrieval. Preserve
full model traces and weights on E:, compact reproducibility evidence in repo.
