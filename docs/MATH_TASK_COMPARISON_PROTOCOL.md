# Unified MATH task comparison — 2026-12-03

Authorized rerun after the runtime precision diagnosis. No training, production
promotion, new prompt search or replacement of prior failures. All old deliveries
remain byte-frozen. Large runtime data, logs and offload stay on E:.

Freeze before inference: the old eight T packets exactly as registered, eight new
fictional F packets and Agent references, all inference and scoring code, models,
packages, snapshots, prompt/schema, caps and this protocol. F packets explicitly
resolve T6's actor and T7's total-count limitations. They remain synthetic and
same-Agent authored, not independent human gold or a random sample of news.

Both models use the same opt-in runtime_sdpa_math.load context: BF16 weights,
SDPA MATH only, FP32 attention intermediate computation, TF32 off, seed 42,
greedy, cache on. Revisions and generation parameters remain pinned to the prior
study. Both get identical messages and prompt token IDs. GPU budget is 5 GiB;
CPU budgets remain 4/8 GiB for 3B/7B; compare device maps with the old runs within
each model. Timing is local cost, not equal-resource performance ranking.

Per model: two pre-run copy checks, 16 packets x (claim extraction, evidence
extraction, direct relation), then repeat the numeric copy check. Total 51 calls
per model, 102 overall (96 task calls, six health calls). Pre-run health failure
stops task execution without changing prompts; post-run failure invalidates the
healthy-runtime interpretation. All completed generations, including failures,
are retained without selective retry. A resume may reuse only byte-bound journals.
No overlapping GPU inference runs. Three copy checks are controls, not new task
accuracy evidence. Caps remain extraction 384, direct 16, copy 96.

The claim extractor sees only source; evidence extractor sees only its own QA.
Reference facts, labels, reasons and cohort IDs never enter prompts. Direct
relation is the unchanged independent control on raw claim plus QA: it does NOT
consume extracted facts. This comparison cannot establish end-to-end pipeline
accuracy. Semantic review occurs after outputs, by the same Agent, nonblind;
human-confirmed accuracy is null. Both models use identical frozen criteria.

Report separately, never combine into a pass rate:

- Fact coverage: matched events/relations divided by all reference facts;
  separately report independently emitted matches and fully faithful content.
  A wrong value can match an event but must lose its qualifier and be marked
  erroneous. Multiple reference facts in one item are covered but not independent.
- Qualifiers: retained reference conditions divided by all reference conditions;
  evaluate normalized text, not its quote. Quotes do not rescue false assertions.
- Positions: unique, ambiguous and missing exact quotes over generated items,
  claim/evidence separately. All candidate slices must equal the quote; repeated
  occurrences remain unresolved. No guessing or fuzzy repairs. Empty outputs and
  malformed/truncated packets stay in reference-fact and packet denominators.
- Evidence relation: direct agreement per supports/contradicts/unresolved class,
  with failures retained; not merged with extraction or location outcomes.
- Also retain new wrong assertions, unsplit items, format/truncation, token cost,
  time, peak GPU memory and actual generated-token raw mean log-probability.
  Log-probability is not a truth probability.

Two separate comparisons: T rerun vs its historical eager outputs within model
(runtime-policy change only, not simultaneous randomized runs); fresh F MATH
3B vs 7B. Do not use different cohorts to claim an accuracy gain. Retain full T
results but prespecify sensitivity excluding T6 for extraction and T6/T7 for
direct relation. Old T references remain untouched; F is the primary capability
check with explicit sources, not an unseen news generalization test.

Proceed-to-news gates reported separately on F: independently identified facts
>=90%, qualifiers>=95%, zero introduced wrong assertions; all generated claim
and evidence quotes must exist (repeats allowed only as flagged ambiguous), no
empty claim packet, every accepted slice exact. Direct class agreement >=90%
in each class is a separate gate (small denominators effectively require all).
These operational gates are not statistical proof or permission to upgrade the
production model. If any gate fails, report failure without tuning on F. Next
implementation must be evaluated on another frozen set. Formal human review,
long-context resource validation and real-news accuracy remain outstanding.
