# Minimal claims diagnostic, 2026-12-03

Exploratory synthetic capability study, no training or production promotion.
Prior source-isolation artifacts remain byte-frozen. Large runtime artifacts on E:.

Before outputs, freeze four neutral probes and eight new fictional packets plus
Agent references, prompts, code and model revisions. Neutral3B factorial: old
claim-only prompt with empty-array template versus descriptive shape wording;
context present versus absent. Only those factors differ.16calls,cap512,free
greedy. Context contains publication metadata unrelated to asserted event details.
Report empty output, completion and observed scope injection; no causal claim
about all prompts or real news. Four cases are too few for significance claims.

Separate predeclared minimal interface, not chosen from probe results: facts with
only text and exact quote. Original claim is isolated; evidence receives only its
own QA, never the original claim or generated facts. Evidence may use question
context to interpret a responsive answer, must cite an answer substring. Program
attaches the question context and finds all exact quote occurrences. One occurrence
resolves to start/end; repeats remain ambiguous, absent quotes fail. No fuzzy
matching, guessed indexes, semantic repair, or silent choice of first occurrence.
The model can return empty facts; those count as omissions, not successes.

Eight fresh fictional packets cover conjuncts/shared subject, negation, event and
publication dates, attribution, repeated identical quotes, pronouns, doses versus
people, and a quantified exception. They are controlled constructs, not news and
not independent human gold. Each model gets two extraction calls(cap384 each)
and a direct3way control(cap16) per packet.48calls plus16neutral=64task calls.
Minimal prompt/schema/caps identical between models. The JSON constraint enforces
two string fields, not truth.3B/7B BF16/eager,seed42,greedy,TF32off.3B revision
aa8e72537993ba99e69dfaafa59ed015b17504d1;7B revision
a09a35458c702b33eeacc393d103063234e8bc28. Same GPU5GiB;CPU4/8GiB and disk placement
differ for feasibility, so wall time is descriptive, not hardware-controlled.

Separate outcomes: independently represented facts, retained qualifiers, introduced
wrong assertions, atomicity, quote existence, unique resolved positions, ambiguity,
format/truncation, raw logprob and cost, direct labels per reference class. Whole
source quotes alone do not credit facts. Same-Agent nonblind review after inference;
human-confirmed accuracy remains null. Do not feed minimal outputs to the old typed
engine, so this study cannot establish improved end-to-end accuracy.

Acceptance to proceed to new natural-news validation: core recall>=90%, qualifiers
>=95%, no added wrong assertion, every accepted source slice exact, all repeated
quote ambiguities surfaced. Human confirmation and broader generalization remain
outstanding even if synthetic gates pass. No post-output tuning or selected retries.
