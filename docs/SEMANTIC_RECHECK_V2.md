# Development amendment: explicit support and compatibility

The first development design (v1) failed on the already exposed 24 cases: S scored
9/24, G 13/24, both 0/8 on unresolved, with poor mapping invariance. Its code, prompts,
registration, journals and outcomes are retained. No v1 fresh inference was performed.
Adding a long rule list and letter mapping did not establish a successful correction.

Before opening the fixed fresh test to inference, a second development design B asks
two short, separate questions with natural one-token YES/NO answers:

1. Does the evidence logically guarantee the entire statement? (full support)
2. Can the entire statement and supplied evidence both be true? (compatibility)

Both answers are model outputs, each scored using complete YES+EOS and NO+EOS raw
sequence likelihood. Candidate tokens and lengths are checked; no grammar masks,
letter-to-class mapping, threshold fitting or generated JSON. The existing reviewed
binary likelihood implementation is reused (internal TRUE/FALSE keys mean YES/NO).

| Full support | Can coexist | Code result |
|---|---|---|
| yes | yes | supports |
| no | no | contradicts |
| no | yes | unresolved |
| yes | no | unresolved, with inconsistency flag |
| exact score tie in either answer | any | unresolved, with missing binary answer |

This truth table is not benchmark-specific or an oracle. It never reads expected
labels, quantities, entity names or annotation metadata. Serialization is deterministic.
The two model decisions, their scores and inconsistencies remain available for audit.
Reversing only the words `YES or NO` / `NO or YES` checks output-order sensitivity,
without changing the meaning of the two questions. No hidden voting or best-order choice.

## Selection and fresh test

B runs on all 24 exposed development cases with both question orders (96 binary
scoring calls, 192 candidate forwards). Compare with the v1 development-selected arm G
using its frozen outcomes. Select by minimum class correct, then total correct, then
order agreement; final tie prefers S, then B, then G. The order tests differ (v1 has
three letter mappings, B two YES/NO enumerations); report that boundary transparently.
This development adaptation is not a preregistered confirmatory result.

Two designs is the development budget for this round. After B development, freeze
the selected design and run the untouched fresh fixtures regardless of whether the
candidate already seems strong; weak outcomes remain diagnostic, not a promotion.
Do not tune again after fresh results or silently replace the selected candidate.

Fresh inputs and expectations must be byte-equivalent in canonical JSON hash to the
hashes recorded *before v1 development*. The 36 primary cases and 24 perturbations
are unchanged. The entire same model snapshot/runtime boundary also remains unchanged.

On fresh cases, B runs on all 60 inputs, with its second question order on 36 primary
cases. The v1 selected arm is a comparator on the 36 primary cases; if it remains the
preselected primary candidate, also run it on perturbations and both additional letter
mappings. Run direct D on all 60 and unchanged old R on 36. For G, one short analysis
is generated per eligible input, shared across any mapping controls; truncation policy
is unchanged. No fresh answer enters any prompt or method-selection decision.

## Separate measures and audit

Keep all v1 fresh acceptance gates and report each separately: >=11/12 per relation,
12/12 complete triples, full option-order agreement, each neutral perturbation unchanged
12/12, gain >=3 correct over D, no class worse than D, at most one harmed D-correct case.
No combined pass-rate, significance claim, automatic news promotion or model swap.

In addition to relation/end-to-end verdict and condition-type slices, report the
two binary questions' correctness separately, both overall and by expected relation;
show order sensitivity for each question and inconsistent/tied answers. These are
explicit, auditable semantic components, replacing opaque six-field check strings.
They do not establish extraction recall, span positions or independent human agreement.
The fresh G analyses can be inspected qualitatively with their raw text preserved.

Audit every binary prompt, token boundary, candidate logprob/entropy, complete sum,
YES/NO margin, Boolean answer and truth-table output; compare raw journal files and
all linked development hashes. Preserve v1's failed development in the delivered report.
The new test still uses Agent-authored fictional expectations and is not independent
human-adjudicated news evaluation. Compatibility can itself be misjudged; the Boolean
combiner does not make the underlying model reliable by construction.
