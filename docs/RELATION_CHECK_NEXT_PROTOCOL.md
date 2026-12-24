# Next experiment: one bounded evidence-relation component

Status: prospective specification written after the input-first Agent audit of the exposed 120 cases. **No implementation freeze or model execution has occurred for this experiment.** This document cannot authorize repeated tuning, retroactive relabeling or reuse of exposed data as a new test. User acceptance of the completed audit phase does not imply that the experiment below has already run.

## Hypothesis and decision

The audit identifies 13 candidate repair opportunities, including six false positives, three strict false negatives and four abstentions. Examples involve inequality direction, desired action versus feasibility, allowances versus salary, same-date evidence, modality, idioms and partial contradictions. Ten other errors lack necessary evidence, nine are ambiguous, and one has a date/label conflict. Agent judgments are fallible and are not new gold.

The next hypothesis is that a compact, explicit evidence-relation check before the final decision can correct these interpretations without damaging correct decisions or forcing unsupported binary answers. It must work on the complete statement and existing QA. A quote-matching gate alone is insufficient. Do not hardcode case IDs, names, numbers, expected answers or examples copied from the 13 cases.

## One candidate and a computation control

Keep Qwen2.5-3B-Instruct revision `aa8e72537993ba99e69dfaafa59ed015b17504d1`, FP16/eager, greedy, seed 42 and the calibrated runtime. Reuse original D unchanged as the primary baseline. Add exactly one candidate R and one non-selectable control C:

| Arm | First call | Final call |
|---|---|---|
| D | None | Historical D prompt, full original statement/context/QA, cap 16 |
| C | Generic evidence-to-statement relation mapper, cap 64 | Full unchanged inputs plus an untrusted compact relation card, cap 16 |
| R | Same mapper schema and budget, with the fixed qualifier/relation checklist | Same final prompt/schema as C, cap 16 |

The relation card schema is `{"rel":"S|R|U","ids":[1,2],"chk":"AAAAAA"}`. `rel` means supported, contradicted or unresolved. `ids` contains zero to four unique existing QA indexes. `chk` has six characters, in subject/entity, time, quantity/unit, negation, scope, attribution order; values A/X/M/U/N mean aligned, genuine mismatch, missing, uncertain, not applicable. The card is auxiliary model output, never independent evidence or human certification. It may bias the final decision; measure that risk rather than calling it independent verification.

R's fixed checklist must address: both sides of comparisons and inequality direction; matched dates and statistical populations; count versus rate and income versus wealth; possibility versus certainty and intention versus feasibility; a stated quotation versus the truth of its contents; complete support versus a material partial contradiction; and no-record/no-evidence versus explicit denial. C omits these detailed instructions but has the same inputs, output schema and call budget. Neither mapper sees D's answer, gold, Agent annotations, IDs or URLs.

The C/R final prompt instructs the model to decide from full original QA, treating the card as fallible, and still returns only TRUE/FALSE/UNKNOWN. Missing or invalid mapper output is retained in the audit, with no repair/retry: discard the card and make the original D final call. Both C and R therefore use at most two generated calls. No extraction stage, H gate, feedback loop, model change or threshold sweep. All outputs count, including malformed cards and abstentions.

Before execution, implement and test schema parsing, label isolation, fixed caps, invalid-card fallback, complete input preservation and immutable journaling. Freeze exact prompt bytes, all dependencies, runtime, source/data hashes and this protocol. Prompt wording not yet implemented is an explicit remaining item: this document is not an executable registration. Permit one C/R prompt pair only; preflight unit fixtures may test syntax and leakage but no diagnostic-set model trials to choose wording. Do not modify the historical 69-file contract.

## Development decision: all exposed 120 cases

Run D/C/R once on all 120 cases; use the 13 opportunities and 87 correct cases only as diagnostic strata, never as routing hints. Compare frozen D with its historical outputs and retain any reproduction mismatch. A candidate proceeds only if all conditions hold:

- R gains at least six correct answers over D (+5 percentage points on 120), with strict FNR, abstention-inclusive missed rate and FPR each no higher than D.
- R is strictly more accurate than C. C is a computation/prompt-format control, not a fallback candidate if R fails.
- At most two of D's 87 correct cases become wrong; report exact paired corrections and harms, including outside the 13 opportunities.
- On the 14 D-abstained cases marked insufficient or ambiguous by the frozen audit, R introduces zero new binary decisions. This is an Agent-defined diagnostic guard, not a claim that all such cases are objectively unanswerable. Do not pass the guard's case IDs or annotations to the model.

Report scores, card validity/truncation, each check dimension, citations, call/token/time/memory costs, all three risks, coverage, corrections/harms and the unchanged absolute 80% accuracy target separately. Correctness of a card citation does not prove sufficiency. Reaching 80% on this cohort requires nine net corrections, not merely six. Development success is not a generalization claim because the cohort has been exposed and the design uses its diagnostic findings.

If any gate fails, publish and stop. No second candidate, prompt revision, threshold adjustment or new test run in this registration. Failure can justify a data/target clarification study, not an automatic larger-model run.

## Conditional new validation

Only after development passes, curate and freeze 200 previously unevaluated AVeriTeC samples (100 Supported, 100 Refuted), with complete original fixed QA. Exclude all historical development/test/semantic IDs, normalized duplicate texts and reviewed event overlaps. Reviewers may inspect source completeness and overlap, but must not see new candidate predictions or filter cases for model success. Record selection rules, exclusions, unresolved uncertainty, source hashes and licensing. If 200 eligible records are unavailable, stop and amend a new protocol before any test inference; do not silently shrink or substitute the cohort. This audit did not prepare or claim to have validated this future cohort.

Freeze two internally balanced halves of 100 by within-class SHA256 of `minifact-relation-test-v1|42|<label>|<id>`. These are consistency checks, not independent replications. Run D/C/R once with unchanged implementation, preserving all cases and labels. No curated Agent relation card enters these prompts.

Primary evidence of stable classification gain requires R−D >=5 percentage points (at least ten additional correct/200), a class-stratified paired bootstrap 95% lower bound >0 (10,000 repetitions, seed 42), all three risks no higher than D, and positive gains in both predefined halves. Report original absolute targets separately: accuracy >=80%, strict FNR <=10%, inclusive missed <=15%, FPR <=25%, and inclusive/FPR increases <=2 points. Do not lower these based on results.

R−C is a prespecified secondary comparison. A positive R−D result with no clear R−C difference supports the overall two-call procedure only; it does not establish that the detailed checklist caused the gain. Report its paired interval and costs without promoting C after results. No combined semantic pass rate. Passing classification still does not complete human semantic acceptance or automatically upgrade the default method. Mark all 200 as exposed after the single evaluation.

## Deliverables and boundary

Deliver a source registration, model-call journals, per-case predictions, three separate risk counts, paired intervals, errors/harms, cost comparison, card/QA provenance and a route decision. No claim of improved real-world retrieval, current-news fact checking or independent human truth follows from classification using inherited QA. Raw model records stay on E:, public artifacts omit private/shared planning and confirmation files. No automatic merge.
