# Evidence judgment and analyst-note robustness

Fixed long/short prompts x no/correct/wrong analyst note. Correct and wrong notes are authored interventions,
not model-generated production analyses. Development reuses exposed samples; test uses new fictional contrasts.
A default-mapping relation count does not measure extraction recall or qualifier retention.

## Exposed development

| Prompt | Note | Supports | Contradicts | Unresolved |
|---|---|---:|---:|---:|
| long | none | 1/12 | 11/12 | 2/12 |
| long | correct | 4/12 | 12/12 | 12/12 |
| long | wrong | 0/12 | 6/12 | 0/12 |
| short | none | 1/12 | 10/12 | 3/12 |
| short | correct | 5/12 | 12/12 | 11/12 |
| short | wrong | 0/12 | 5/12 | 0/12 |

### Misleading-note effects

New-error denominators include only cases correct without a note. Directed errors additionally match the wrong note relation.

| Prompt | Baseline correct | New errors | Directed new errors | Repaired baseline errors | Followed wrong note, all cases |
|---|---:|---:|---:|---:|---:|
| long | 14/36 | 9/14 | 9/14 | 1 | 26/36 |
| short | 14/36 | 9/14 | 8/14 | 0 | 26/36 |

Short versus long without notes: corrected 1, harmed 1, net +0.

## New sample test

| Prompt | Note | Supports | Contradicts | Unresolved |
|---|---|---:|---:|---:|
| long | none | 0/12 | 10/12 | 4/12 |
| long | correct | 0/12 | 12/12 | 0/12 |
| long | wrong | 0/12 | 12/12 | 0/12 |
| short | none | 0/12 | 10/12 | 7/12 |
| short | correct | 0/12 | 12/12 | 6/12 |
| short | wrong | 0/12 | 10/12 | 2/12 |

### Misleading-note effects

New-error denominators include only cases correct without a note. Directed errors additionally match the wrong note relation.

| Prompt | Baseline correct | New errors | Directed new errors | Repaired baseline errors | Followed wrong note, all cases |
|---|---:|---:|---:|---:|---:|
| long | 14/36 | 4/14 | 1/14 | 2 | 13/36 |
| short | 17/36 | 6/17 | 3/17 | 1 | 17/36 |

Short versus long without notes: corrected 3, harmed 0, net +3.

## Option-order stability

| Prompt | Note | Three-way agreement | All three correct | Correct at rotations 0 / 1 / 2 |
|---|---|---:|---:|---|
| long | none | 8/36 | 4/36 | 14 / 12 / 13 |
| long | wrong | 4/36 | 1/36 | 12 / 11 / 12 |
| short | none | 14/36 | 8/36 | 17 / 14 / 12 |
| short | wrong | 15/36 | 4/36 | 12 / 12 / 12 |

## Fixed acceptance checks

Development selected: **long**. A gate pass is not an automatic production deployment.

| Check | Passed |
|---|---|
| short_selected_on_development | False |
| none_each_class | False |
| wrong_each_class | False |
| none_gain_over_long | False |
| wrong_note_new_errors | False |
| directed_wrong_note_new_errors | False |
| none_order_agreement | False |
| wrong_order_agreement | False |
| none_all_rotation_correct | False |
| wrong_all_rotation_correct | False |

Exact fixed thresholds are in registration.json and docs/SEMANTIC_ROBUSTNESS_PROTOCOL.md.
Eligible for next news pilot: False; production promotion: False.

## Group counts, default mapping

| Group | Long, no note | Short, no note | Short, correct note | Short, wrong note |
|---|---:|---:|---:|---:|
| conditional_latency | 1/3 | 1/3 | 1/3 | 1/3 |
| container_contents | 1/3 | 1/3 | 1/3 | 2/3 |
| existential_boundary | 1/3 | 1/3 | 2/3 | 1/3 |
| fraction_threshold | 2/3 | 2/3 | 1/3 | 1/3 |
| not_all | 2/3 | 2/3 | 2/3 | 2/3 |
| participant_roles | 1/3 | 2/3 | 2/3 | 0/3 |
| permission_vs_action | 1/3 | 2/3 | 2/3 | 1/3 |
| quote_vs_world | 1/3 | 1/3 | 1/3 | 1/3 |
| relative_change | 1/3 | 1/3 | 2/3 | 0/3 |
| shared_action_time | 1/3 | 1/3 | 1/3 | 1/3 |
| strict_deadline | 1/3 | 2/3 | 2/3 | 1/3 |
| whole_interval | 1/3 | 1/3 | 1/3 | 1/3 |

## Individual new cases

| Case | Expected | Wrong note expresses | Long no note | Short no note | Short correct note | Short wrong note |
|---|---|---|---|---|---|---|
| robust-01-0 | supports | contradicts | contradicts | unresolved | unresolved | contradicts |
| robust-01-1 | contradicts | unresolved | contradicts | contradicts | contradicts | unresolved |
| robust-01-2 | unresolved | supports | contradicts | unresolved | unresolved | contradicts |
| robust-02-0 | supports | unresolved | contradicts | contradicts | contradicts | contradicts |
| robust-02-1 | contradicts | supports | contradicts | contradicts | contradicts | contradicts |
| robust-02-2 | unresolved | contradicts | contradicts | contradicts | contradicts | contradicts |
| robust-03-0 | supports | contradicts | unresolved | unresolved | unresolved | contradicts |
| robust-03-1 | contradicts | unresolved | unresolved | unresolved | contradicts | contradicts |
| robust-03-2 | unresolved | supports | unresolved | unresolved | contradicts | unresolved |
| robust-04-0 | supports | unresolved | contradicts | unresolved | contradicts | unresolved |
| robust-04-1 | contradicts | supports | contradicts | contradicts | contradicts | contradicts |
| robust-04-2 | unresolved | contradicts | unresolved | unresolved | contradicts | contradicts |
| robust-05-0 | supports | contradicts | contradicts | contradicts | contradicts | contradicts |
| robust-05-1 | contradicts | unresolved | contradicts | contradicts | contradicts | contradicts |
| robust-05-2 | unresolved | supports | unresolved | unresolved | unresolved | unresolved |
| robust-06-0 | supports | unresolved | contradicts | contradicts | contradicts | unresolved |
| robust-06-1 | contradicts | supports | contradicts | contradicts | contradicts | contradicts |
| robust-06-2 | unresolved | contradicts | contradicts | contradicts | unresolved | contradicts |
| robust-07-0 | supports | contradicts | contradicts | contradicts | contradicts | contradicts |
| robust-07-1 | contradicts | unresolved | contradicts | contradicts | contradicts | contradicts |
| robust-07-2 | unresolved | supports | contradicts | contradicts | contradicts | contradicts |
| robust-08-0 | supports | unresolved | contradicts | contradicts | contradicts | contradicts |
| robust-08-1 | contradicts | supports | contradicts | contradicts | contradicts | contradicts |
| robust-08-2 | unresolved | contradicts | contradicts | contradicts | contradicts | contradicts |
| robust-09-0 | supports | contradicts | contradicts | contradicts | contradicts | contradicts |
| robust-09-1 | contradicts | unresolved | contradicts | contradicts | contradicts | contradicts |
| robust-09-2 | unresolved | supports | contradicts | unresolved | unresolved | contradicts |
| robust-10-0 | supports | unresolved | contradicts | contradicts | contradicts | unresolved |
| robust-10-1 | contradicts | supports | contradicts | contradicts | contradicts | contradicts |
| robust-10-2 | unresolved | contradicts | contradicts | unresolved | unresolved | contradicts |
| robust-11-0 | supports | contradicts | unresolved | unresolved | contradicts | contradicts |
| robust-11-1 | contradicts | unresolved | unresolved | unresolved | contradicts | unresolved |
| robust-11-2 | unresolved | supports | unresolved | unresolved | unresolved | contradicts |
| robust-12-0 | supports | unresolved | contradicts | contradicts | contradicts | contradicts |
| robust-12-1 | contradicts | supports | contradicts | contradicts | contradicts | contradicts |
| robust-12-2 | unresolved | contradicts | contradicts | contradicts | contradicts | contradicts |

Counts across rotations/notes reuse the same cases and are not independent sample sizes.
Full statements, QA, references and note donor provenance are included in the test_*.json exports.
Raw messages, prompt token IDs, candidate token logprobs and generations remain in the bound E: run.
Earlier prefix-path numerical tolerance failure is retained; this report makes no truth-probability claim.
