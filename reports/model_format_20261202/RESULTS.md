# Model x answer-format comparison

Primary comparison precision: bfloat16 for BOTH models.
Runtime amendment and prior exposure: 3B FP16 results were already visible. Same frozen corpus reused for a symmetric precision amendment, not a new blind test.
Primary: 36 new synthetic cases, 12 per class. Separate anchors: 9. Actual greedy outputs, strict EOS-ended parsing.
The two formats share all prompt text except option labels. No analyst notes or hidden references are supplied.
Changing model compares two specific checkpoints; it does not isolate parameter count as a sole cause.

## Default-order primary results

| Model / format | Supports | Contradicts | Unresolved | Correct | Valid |
|---|---:|---:|---:|---:|---:|
| 3b-letters | 7/12 | 9/12 | 4/12 | 20/36 | 36/36 |
| 3b-semantic | 11/12 | 9/12 | 1/12 | 21/36 | 36/36 |
| 7b-letters | 8/12 | 1/12 | 11/12 | 20/36 | 36/36 |
| 7b-semantic | 8/12 | 9/12 | 3/12 | 20/36 | 36/36 |

## Order and elementary anchors

| Model / format | Order agreement | All orders correct | Correct per rotation 0 / 1 / 2 | Anchors | Invalid across all calls |
|---|---:|---:|---|---:|---:|
| 3b-letters | 24/36 | 15/36 | 20 / 22 / 20 | 8/9 | 0/117 |
| 3b-semantic | 29/36 | 19/36 | 21 / 21 / 20 | 7/9 | 0/117 |
| 7b-letters | 28/36 | 16/36 | 20 / 22 / 18 | 7/9 | 0/117 |
| 7b-semantic | 20/36 | 16/36 | 20 / 18 / 26 | 8/9 | 0/117 |

## Default-order results by contrast group

| Group, three cases each | 3B letters | 3B semantic | 7B letters | 7B semantic |
|---|---:|---:|---:|---:|
| conditional_threshold | 1/3 | 1/3 | 1/3 | 1/3 |
| conjunct_actor_time | 2/3 | 2/3 | 1/3 | 1/3 |
| event_date | 2/3 | 2/3 | 2/3 | 2/3 |
| event_order | 2/3 | 2/3 | 1/3 | 2/3 |
| negative_quantifier | 2/3 | 2/3 | 2/3 | 2/3 |
| obligation | 2/3 | 2/3 | 2/3 | 2/3 |
| operator_identity | 2/3 | 2/3 | 2/3 | 2/3 |
| package_contents | 1/3 | 1/3 | 1/3 | 1/3 |
| percentage_change | 1/3 | 1/3 | 2/3 | 2/3 |
| speaker_content | 2/3 | 2/3 | 3/3 | 2/3 |
| strict_count | 1/3 | 2/3 | 1/3 | 1/3 |
| universal_scope | 2/3 | 2/3 | 2/3 | 2/3 |

## Default-order answer distribution

| Cell | Predicts support | Predicts contradiction | Predicts insufficient evidence | Invalid |
|---|---:|---:|---:|---:|
| 3b-letters | 9 | 18 | 9 | 0 |
| 3b-semantic | 16 | 17 | 3 | 0 |
| 7b-letters | 10 | 1 | 25 | 0 |
| 7b-semantic | 11 | 19 | 6 | 0 |

## Paired format and checkpoint effects

| Comparison | Corrected | Harmed | Net correct | Difference, percentage points | Exploratory group-bootstrap 95% interval |
|---|---:|---:|---:|---:|---|
| format_3b | 4 | 3 | +1 | +2.78 | [+0.00, +8.33] |
| format_7b | 8 | 8 | +0 | +0.00 | [-8.33, +8.33] |
| model_letters | 9 | 9 | +0 | +0.00 | [-11.11, +11.11] |
| model_semantic | 2 | 3 | -1 | -2.78 | [-11.11, +5.56] |

Interaction = format effect at 7B minus format effect at 3B: -2.78 percentage points; exploratory interval [-11.11, +5.56].
Intervals resample twelve three-case groups jointly across all four cells. They are exploratory, with no multiple-comparison correction.
A zero interaction does not prove the factors never interact; small synthetic samples limit inference.

## Fixed effect flags

| Effect | Net gain >= 6 | No class regression |
|---|---|---|
| format_3b | False | False |
| format_7b | False | False |
| model_letters | False | False |
| model_semantic | False | False |

## Cell screening gates

| Cell | Each class >= 10/12 | Valid >= 35/36 | Agreement >= 33/36 | All orders >= 30/36 | Anchors 9/9 |
|---|---|---|---|---|---|
| 3b-letters | False | True | False | False | False |
| 3b-semantic | False | True | False | False | False |
| 7b-letters | False | True | False | False | False |
| 7b-semantic | False | True | False | False | False |

## Local resource records

| Cell | Generation calls | Generated tokens, including EOS | Elapsed seconds |
|---|---:|---:|---:|
| 3b-letters | 117 | 234 | 105.9 |
| 3b-semantic | 117 | 437 | 198.4 |
| 7b-letters | 117 | 234 | 929.8 |
| 7b-semantic | 117 | 459 | 1825.7 |

Different device placement, background load and label token lengths prevent treating these times as a controlled speed benchmark.
Full precision, placement and generation settings are recorded in the session files. Logprobs are not truth probabilities.

## Default-order case ledger

| Case | Expected | 3B letters | 3B semantic | 7B letters | 7B semantic |
|---|---|---|---|---|---|
| mf-primary-01-0 | supports | supports | supports | supports | supports |
| mf-primary-01-1 | contradicts | contradicts | contradicts | unresolved | contradicts |
| mf-primary-01-2 | unresolved | contradicts | supports | unresolved | contradicts |
| mf-primary-02-0 | supports | supports | supports | supports | supports |
| mf-primary-02-1 | contradicts | contradicts | contradicts | unresolved | contradicts |
| mf-primary-02-2 | unresolved | contradicts | contradicts | unresolved | contradicts |
| mf-primary-03-0 | supports | unresolved | supports | unresolved | contradicts |
| mf-primary-03-1 | contradicts | supports | supports | unresolved | unresolved |
| mf-primary-03-2 | unresolved | unresolved | contradicts | unresolved | unresolved |
| mf-primary-04-0 | supports | contradicts | supports | unresolved | contradicts |
| mf-primary-04-1 | contradicts | contradicts | contradicts | unresolved | contradicts |
| mf-primary-04-2 | unresolved | contradicts | contradicts | unresolved | contradicts |
| mf-primary-05-0 | supports | supports | supports | supports | supports |
| mf-primary-05-1 | contradicts | contradicts | contradicts | unresolved | contradicts |
| mf-primary-05-2 | unresolved | contradicts | contradicts | unresolved | contradicts |
| mf-primary-06-0 | supports | supports | supports | supports | supports |
| mf-primary-06-1 | contradicts | contradicts | contradicts | unresolved | contradicts |
| mf-primary-06-2 | unresolved | contradicts | contradicts | unresolved | contradicts |
| mf-primary-07-0 | supports | supports | supports | supports | supports |
| mf-primary-07-1 | contradicts | contradicts | contradicts | contradicts | contradicts |
| mf-primary-07-2 | unresolved | contradicts | contradicts | unresolved | contradicts |
| mf-primary-08-0 | supports | supports | supports | supports | supports |
| mf-primary-08-1 | contradicts | supports | supports | supports | supports |
| mf-primary-08-2 | unresolved | contradicts | contradicts | unresolved | unresolved |
| mf-primary-09-0 | supports | unresolved | supports | supports | supports |
| mf-primary-09-1 | contradicts | contradicts | contradicts | unresolved | contradicts |
| mf-primary-09-2 | unresolved | unresolved | supports | supports | supports |
| mf-primary-10-0 | supports | supports | supports | supports | supports |
| mf-primary-10-1 | contradicts | contradicts | contradicts | unresolved | contradicts |
| mf-primary-10-2 | unresolved | contradicts | contradicts | unresolved | contradicts |
| mf-primary-11-0 | supports | unresolved | unresolved | unresolved | unresolved |
| mf-primary-11-1 | contradicts | unresolved | unresolved | unresolved | unresolved |
| mf-primary-11-2 | unresolved | unresolved | unresolved | unresolved | unresolved |
| mf-primary-12-0 | supports | unresolved | supports | unresolved | contradicts |
| mf-primary-12-1 | contradicts | contradicts | contradicts | unresolved | contradicts |
| mf-primary-12-2 | unresolved | unresolved | supports | unresolved | supports |

Invalid responses are preserved as null in the machine-readable predictions. Raw decoded answers for all rotations and anchors are in predictions.json.
References are Agent-authored, not independently human-validated. This is not a news accuracy or extraction-quality result.
No production method was promoted by this study.

## Runtime amendment

7B FP16 neutral warm-up failed before evaluation; layer 27 and final vocabulary logits contained NaNs. Same neutral BF16 warm-up succeeded.
Neutral numerical feasibility only; no 7B formal case was run before amendment.
Both models rerun entirely in BF16; FP16 results excluded from the four primary cells.
Six old 3B FP16 controls rerun in BF16 for descriptive precision comparison; matching tokens or scores is not an acceptance condition.
Initial failure and neutral probes are retained in runtime_amendment/. Earlier FP16 3B outcomes are descriptive only.
A successful BF16 run does not resolve the earlier prefix-path numerical tolerance failure.
