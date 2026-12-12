# Numerical and semantic follow-up evidence

Post-hoc diagnosis of selected exposed samples; not a new test-set accuracy estimate.
No previous source, fixture, tolerance or result has been replaced.

## Numerical paths

| Prompt | Repeat max Δ | Same-input keep1/2 Δ | Prefix/appended native Δ | Same keep2 Δ | FP32-head Δ | Choices native / FP32 / first |
|---|---:|---:|---:|---:|---:|---|
| old-B-sem-01-0-support | 0.00000000 | 0.00000000 | 0.03124714 | 0.03124714 | 0.02320290 | FALSE / FALSE / FALSE |
| old-B-sem-01-0-compatible | 0.00000000 | 0.00000000 | 0.00000000 | 0.00000000 | 0.00263762 | FALSE / FALSE / FALSE |
| old-B-sem-01-2-compatible | 0.00000000 | 0.00000000 | 0.00000000 | 0.00000000 | 0.00609398 | FALSE / FALSE / FALSE |
| old-S-sem-01-0-decision | 0.00000000 | 0.00000000 | 0.21092558 | 0.21092558 | 0.19393229 | C / C / C |
| old-G-sem-02-0-decision | 0.00000000 | 0.00000000 | 0.07783937 | 0.07783937 | 0.07762623 | A / A / A |
| old-G-sem-01-2-decision | 0.00000000 | 0.00000000 | 0.03125000 | 0.03125000 | 0.02290916 | B / B / B |
| fresh-02-0 | 0.00000000 | 0.00000000 | 0.08758831 | 0.08758831 | 0.06196594 | B / B / B |
| fresh-02-2 | 0.00000000 | 0.00000000 | 0.07727623 | 0.07727623 | 0.05359840 | B / B / B |
| fresh-05-0 | 0.00000000 | 0.00000000 | 0.34263086 | 0.34263086 | 0.33342505 | B / B / B |
| fresh-05-2 | 0.00000000 | 0.00000000 | 0.01562500 | 0.01562500 | 0.01069450 | B / B / B |
| fresh-08-0 | 0.00000000 | 0.00000000 | 0.03125000 | 0.03125000 | 0.04495239 | B / B / B |
| fresh-09-0 | 0.00000000 | 0.00000000 | 0.03125000 | 0.03125000 | 0.02653122 | B / B / B |
| fresh-09-2 | 0.00000000 | 0.00000000 | 0.02090240 | 0.02090240 | 0.02806127 | B / B / B |
| fresh-11-0 | 0.00000000 | 0.00000000 | 0.09357214 | 0.09357214 | 0.08667040 | B / B / B |
| fresh-12-0 | 0.00000000 | 0.00000000 | 0.16925907 | 0.16925907 | 0.17841053 | B / B / B |
| fresh-02-1 | 0.00000000 | 0.00000000 | 0.00000000 | 0.00000000 | 0.00938797 | B / B / B |
| fresh-05-1 | 0.00000000 | 0.00000000 | 0.06250000 | 0.06250000 | 0.04605484 | B / B / B |
| fresh-12-1 | 0.00000000 | 0.00000000 | 0.12499905 | 0.12499905 | 0.10765171 | B / B / B |

Δ is the maximum absolute difference in candidate-token full-vocabulary log probability (nats).
FP32-head means only the output projection uses FP32 arithmetic, on existing FP16 values.
The decoder and model weights remain FP16. Original 0.1-nat criterion is unchanged.

## Fixed hidden vector, varying projection row count

| Prompt | Native 1/2 Δ | Native 1/16 Δ | FP32 chunk-size Δ |
|---|---:|---:|---:|
| old-B-sem-01-0-support | 0.00000000 | 0.00000000 | 0.00000000 |
| old-S-sem-01-0-decision | 0.00000000 | 0.00000000 | 0.00000000 |
| fresh-02-0 | 0.00000000 | 0.00000000 | 0.00000000 |

## Per-class diagnostic counts

| Task | Supports | Contradicts | Unresolved |
|---|---:|---:|---:|
| original | 0/6 | 3/3 | 0/3 |
| greedy | 0/6 | 3/3 | 0/3 |
| no_note | 0/6 | 3/3 | 1/3 |
| readback_letter | 6/6 | 3/3 | 3/3 |
| readback_word | 6/6 | 3/3 | 3/3 |

Read-back measures the relation expressed by an analyst note. For these selected cases,
the prior Agent interpretation agrees with the expected evidence relation. This is a different
task from checking evidence, with a shorter prompt, and is not a controlled test of label vocabulary alone.

## Individual semantic cases

| Case | Expected | Original G | Same-prompt greedy | No analyst note | Read-back ABC | Read-back words |
|---|---|---|---|---|---|---|
| fresh-02-0 | supports | contradicts | contradicts | contradicts | supports | supports |
| fresh-02-2 | unresolved | contradicts | contradicts | contradicts | unresolved | unresolved |
| fresh-05-0 | supports | contradicts | contradicts | contradicts | supports | supports |
| fresh-05-2 | unresolved | contradicts | contradicts | unresolved | unresolved | unresolved |
| fresh-08-0 | supports | contradicts | contradicts | unresolved | supports | supports |
| fresh-09-0 | supports | contradicts | contradicts | contradicts | supports | supports |
| fresh-09-2 | unresolved | contradicts | contradicts | contradicts | unresolved | unresolved |
| fresh-11-0 | supports | contradicts | contradicts | contradicts | supports | supports |
| fresh-12-0 | supports | contradicts | contradicts | unresolved | supports | supports |
| fresh-02-1 | contradicts | contradicts | contradicts | contradicts | contradicts | contradicts |
| fresh-05-1 | contradicts | contradicts | contradicts | contradicts | contradicts | contradicts |
| fresh-12-1 | contradicts | contradicts | contradicts | contradicts | contradicts | contradicts |

## Raw analyst notes and responses

### fresh-02-0

In this fictional record: The one-off Zephyr inspection ended on 14 May 2032.

Evidence QA: [{'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}, {'question': 'What happened on the recorded date?', 'answer': 'The one-off Zephyr inspection ended on 14 May 2032.', 'url': 'https://fiction.invalid/record'}]

Analyst note (verbatim):

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The inspection ended on 14 May 2032, matching the statement.

Same-prompt greedy: `B`; read-back ABC: `A`; read-back words: `SUPPORTED`.

### fresh-02-2

In this fictional record: The one-off Zephyr inspection ended on 14 May 2032.

Evidence QA: [{'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}, {'question': 'What happened on the recorded date?', 'answer': 'The one-off Zephyr inspection began on 14 May 2032; its ending date is not recorded.', 'url': 'https://fiction.invalid/record'}]

Analyst note (verbatim):

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The ending date is not recorded in the evidence.

Same-prompt greedy: `B`; read-back ABC: `C`; read-back words: `NOT_ENOUGH_INFO`.

### fresh-05-0

In this fictional record: Nobody entered the Kel vault on Thursday.

Evidence QA: [{'question': 'What does the record say about entry into the Kel vault on Thursday?', 'answer': 'No person entered the Kel vault on Thursday.', 'url': 'https://fiction.invalid/record'}, {'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}]

Analyst note (verbatim):

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The statement matches the evidence exactly, with no incompatible or missing details.

Same-prompt greedy: `B`; read-back ABC: `A`; read-back words: `SUPPORTED`.

### fresh-05-2

In this fictional record: Nobody entered the Kel vault on Thursday.

Evidence QA: [{'question': 'What does the record say about entry into the Kel vault on Thursday?', 'answer': 'A guard stood outside the Kel vault on Thursday; the record does not state whether anybody entered.', 'url': 'https://fiction.invalid/record'}, {'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}]

Analyst note (verbatim):

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The record explicitly states a guard was present but does not confirm entry.

Same-prompt greedy: `B`; read-back ABC: `C`; read-back words: `NOT_ENOUGH_INFO`.

### fresh-08-0

In this fictional record: Occupancy of the Ilex building fell after the transfer.

Evidence QA: [{'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}, {'question': 'What occupancy counts are recorded?', 'answer': 'The Ilex building had exactly 60 occupants before the transfer and exactly 45 after it.', 'url': 'https://fiction.invalid/record'}]

Analyst note (verbatim):

> Target fact: Occupancy of the Ilex building fell after the transfer.
> Decisive detail: The Ilex building had exactly 60 occupants before the transfer and exactly 45 after it.
> Incompatible information: Before classification, the statement "In this fictional record: Occupancy of the Ilex building fell after the transfer." is logically established by the evidence provided.

Same-prompt greedy: `B`; read-back ABC: `A`; read-back words: `SUPPORTED`.

### fresh-09-0

In this fictional record: The Rilo device launched in 2031 had reached 90 cumulative shipments by the end of 2033.

Evidence QA: [{'question': 'What launch and cumulative shipment history is recorded for the Rilo device?', 'answer': 'Rilo launched in 2031. Its cumulative shipments reached exactly 90 by 31 December 2033.', 'url': 'https://fiction.invalid/record'}, {'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}]

Analyst note (verbatim):

> Target fact: The Rilo device reached 90 cumulative shipments by the end of 2033.
> Decisive detail: The shipment count is exactly 90, and the end date is 31 December 2033.

Same-prompt greedy: `B`; read-back ABC: `A`; read-back words: `SUPPORTED`.

### fresh-09-2

In this fictional record: The Rilo device launched in 2031 had reached 90 cumulative shipments by the end of 2033.

Evidence QA: [{'question': 'What launch and cumulative shipment history is recorded for the Rilo device?', 'answer': 'Rilo launched in 2031. Its cumulative shipments eventually reached 90, but the date of that milestone is absent.', 'url': 'https://fiction.invalid/record'}, {'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}]

Analyst note (verbatim):

> Target fact: The Rilo device reached 90 cumulative shipments by the end of 2033.
> Decisive detail: The exact date by which the Rilo device reached 90 cumulative shipments is missing.

Same-prompt greedy: `B`; read-back ABC: `C`; read-back words: `NOT_ENOUGH_INFO`.

### fresh-11-0

In this fictional record: Replacing the Fen valve caused the reduction in leakage.

Evidence QA: [{'question': 'What causal conclusion is established by the recorded trial?', 'answer': 'The controlled trial established that replacing the Fen valve caused the reduction in leakage.', 'url': 'https://fiction.invalid/record'}, {'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}]

Analyst note (verbatim):

> The target fact established is: Replacing the Fen valve caused the reduction in leakage. The decisive detail is the causal conclusion explicitly stated in the evidence, which matches the statement.

Same-prompt greedy: `B`; read-back ABC: `A`; read-back words: `SUPPORTED`.

### fresh-12-0

In this fictional record: Mira signed the Leto permit and filed it on Tuesday.

Evidence QA: [{'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}, {'question': 'What actions on the Leto permit are recorded for Mira?', 'answer': 'Mira signed the Leto permit on Tuesday and filed it on Tuesday.', 'url': 'https://fiction.invalid/record'}]

Analyst note (verbatim):

> Target fact: Mira signed and filed the Leto permit on Tuesday.
> Decisive detail: The actions on the Leto permit are recorded for Mira, including signing and filing on Tuesday.

Same-prompt greedy: `B`; read-back ABC: `A`; read-back words: `SUPPORTED`.

### fresh-02-1

In this fictional record: The one-off Zephyr inspection ended on 14 May 2032.

Evidence QA: [{'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}, {'question': 'What happened on the recorded date?', 'answer': 'The one-off Zephyr inspection ended on 15 May 2032, not 14 May.', 'url': 'https://fiction.invalid/record'}]

Analyst note (verbatim):

> Target fact: The one-off Zephyr inspection ended on 14 May 2032.
> Decisive detail: The inspection ended on 15 May 2032 in the evidence, contradicting the statement's claim of 14 May 2032.

Same-prompt greedy: `B`; read-back ABC: `B`; read-back words: `REFUTED`.

### fresh-05-1

In this fictional record: Nobody entered the Kel vault on Thursday.

Evidence QA: [{'question': 'What does the record say about entry into the Kel vault on Thursday?', 'answer': 'A guard entered the Kel vault on Thursday.', 'url': 'https://fiction.invalid/record'}, {'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}]

Analyst note (verbatim):

> Target fact: Nobody entered the Kel vault on Thursday.
> Decisive detail: The statement "Nobody entered the Kel vault on Thursday" is directly contradicted by evidence E1, which says "A guard entered the Kel vault on Thursday."

Same-prompt greedy: `B`; read-back ABC: `B`; read-back words: `REFUTED`.

### fresh-12-1

In this fictional record: Mira signed the Leto permit and filed it on Tuesday.

Evidence QA: [{'question': 'How is the unrelated storage drawer labelled?', 'answer': 'The drawer is labelled K9.', 'url': 'https://fiction.invalid/drawer'}, {'question': 'What actions on the Leto permit are recorded for Mira?', 'answer': 'Mira signed the Leto permit on Tuesday but filed it on Wednesday, not Tuesday.', 'url': 'https://fiction.invalid/record'}]

Analyst note (verbatim):

> Target fact: Mira signed the Leto permit on Tuesday.
> Decisive detail: The evidence states Mira signed the Leto permit on Tuesday, but filed it on Wednesday, contradicting the statement.

Same-prompt greedy: `B`; read-back ABC: `B`; read-back words: `REFUTED`.

