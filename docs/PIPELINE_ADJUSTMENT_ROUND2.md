# Round 2: evidence-anchored decision arbitration

Specified after the complete, audited round-1 development result and before
round-2 inference. This is the last permitted adjustment. Round 1 yielded
D=35/56, P1=36/56, P2=37/56 correct, but false positives were 4/28, 5/28 and
6/28 respectively. Both candidates failed the unchanged risk gate. In particular,
complete source preservation did not prevent a North Korea false positive or
abstentions on two statements that D judged correctly. No new test outputs have
been inspected.

## Fixed candidate definitions

Both candidates first run the exact D decision, then the exact round-1 P2 branch
(source-preserving extraction, at most two extraction attempts, claims-only final
judgment). Neither frozen implementation changes. All calls are newly executed
and recorded; no stored labels, gold, source IDs or URLs enter the prompts.

- **R2/P1:** retain a definite D answer. Only when D abstains or is invalid and
  the candidate gives a binary answer may an evidence review approve the change.
- **R2/P2:** a binary candidate that disagrees with D may be approved by the same
  evidence review. If the candidate abstains, retain D. Agreement needs no review.

Evidence review uses one feedback-role generation with the existing 64-token cap.
It must output exactly `verdict`, `evidence_id`, `quote`; all-null means abstain.
To approve, it must complete with EOS, name an existing fixed QA entry, quote a
nonempty exact substring of that entry's **answer**, and return the candidate's
actual binary label. The prompt requires material support or explicit material
contradiction, and rejects missing evidence or wording differences as sufficient
reason for FALSE. It preserves historical scope and reported-speech attribution.
The quote is at most 160 characters; short Yes/No answers are permitted because
their associated question is already in the fixed packet. No external retrieval.

This guard proves provenance/format only, not that the quoted evidence actually
entails the label. The model's semantic review can still be wrong. Rejected,
truncated, malformed, unsupported or abstaining review retains the exact recorded
D answer. The accepted output reuses the actual candidate label generation;
there is no invented final label, extra generation retry or post-hoc score.
The final trace explicitly records which actual call supplied its label and score.
All discarded calls count toward total computation.

## Reporting and semantic scope

Report extraction-failure fallback separately from choosing D during arbitration.
`fallback_to_D` retains its extraction-failure meaning. `direct_retained` records
decision choice even when a valid candidate branch ran. Valid extraction is used
to construct the candidate judgment in both methods; Agent semantic assessment
measures that candidate branch's extraction, even if the final decision policy
retains D. Do not claim those facts caused the final answer or that every final
answer used the candidate. Invalid extraction receives no consumed-fact credit.

This is a combined direct-anchor/evidence-review policy comparison, not an
equal-compute test or independent-model ensemble. Source completeness guards
remain mechanical: they cover letters/digits and can miss punctuation-dependent
semantics, or accept a compound assertion. No additional claim-quality guarantee
is introduced in this round. D/F, data, model revision, precision, generation
parameters, selection thresholds and final targets remain unchanged.

Select only after all 56 samples and audits finish. If neither candidate meets
all four selection conditions, stop after this round and leave 120 unrun. If a
candidate qualifies, freeze it and run the new 120 and old-60 Agent semantic
regression once, without a third adjustment or test-based reselection.
