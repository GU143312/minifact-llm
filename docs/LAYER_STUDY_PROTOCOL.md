# Layer diagnosis and prospective H validation — 2026-12-01

This is a new study after the completed S1 negative stop. S1's S remains rejected and H remains a control in that historical registration. This study explicitly selects the already observed H as its **only automatic candidate**, using the known 56-case development results (37 correct versus D's 35, with all three risks no higher). It is an exploratory development selection followed by prospective validation, not a claim that H was originally prespecified for promotion. No further candidate or prompt tuning is allowed in this study.

## Questions and fixed implementation

1. On exposed diagnostic cases, how does replacing automatic claim representations or selected evidence with Agent-checked inputs change the final judgment? Does clarifying the verification target change it further?
2. Does unchanged H improve over D on the previously unrun 120 cases, without increasing the three separate risks, and with a consistent direction in two predefined halves?

H, D and F use the exact implementations in the existing 65-file contract. Preserve those files and all published results. The fixed model is Qwen/Qwen2.5-3B-Instruct revision aa8e72537993ba99e69dfaafa59ed015b17504d1, FP16/eager, greedy, seed 42, calibrated placement, extraction 256 / selection-feedback 64 / decision-verification 16 generated tokens. No training, new retrieval, changed thresholds, extra retries or candidate substitution.

## Diagnostic cohort and references

Use all seven prior H-triggered development cases plus four Supported and one Refuted agreement controls, giving 12 cases (6/6). Among eligible remaining prior-H agreement cases, choose each class's controls by ascending SHA256 of `minifact-layer-v1|42|<id>`. This is a purposive mechanism sample, not an unbiased accuracy estimate. Do not replace cases after outcomes.

Automatic claims are the actually accepted extractions from original F in the completed S1 run; invalid/rejected outputs yield an empty list. Agent-checked propositions, complete QA ID selections, verification-target clarifications and ambiguity flags are written to `data/layer_diagnostic_v1/agent_reference.json` and frozen before new model calls. They preserve source assertions, including qualifiers; source quotes may cover the entire sentence as non-minimal provenance. The Agent has seen inherited labels, upstream justifications and historical results. These references are therefore privileged, label-aware diagnostic assistance, not blind human gold and not a deployable method. Do not pass labels, justifications, judgments of sufficiency, ambiguity flags, IDs or source URLs to the model.

A new diagnostic-only selector receives the original statement/context and all fixed QA, without any candidate verdict or claim list. It returns at most four unique QA IDs within 64 tokens, or an empty list. Retain invalid output and consume no evidence for it; no repair/retry. This selector runs on all 12 cases and is not the historical S selector or an eligible candidate.

Then run five judgment conditions on every case, with one common prompt and 16-token cap:

| Arm | Claim representation | Evidence | Target |
|---|---|---|---|
| AA | historical automatic F | new diagnostic automatic selection | original statement |
| RA | Agent-checked | same automatic selection | original statement |
| AR | historical automatic F | Agent-selected complete QA | original statement |
| RR | Agent-checked | Agent-selected complete QA | original statement |
| T | same as RR | same as RR | explicit Agent-written verification target |

The original statement and context remain present in every cell. Thus changes measure the effect of auxiliary representations/evidence under this common judge, not the exact causal effect of removing an old F pipeline stage. T versus RR additionally changes target wording/input structure; unchanged-target controls expose prompt-format effects. Do not describe this five-cell experiment as a full three-factor factorial design. No new facts or verdict rationale enter the checked propositions/target. Primary diagnostic agreement always retains the inherited labels and all 12 cases. Report ambiguity flags and a prespecified clear-case sensitivity view separately; never relabel or remove inconvenient outcomes from the primary comparison.

Report AA→RA, AR→RR, AA→AR, RA→RR and RR→T paired changes, both helpful and harmful; list residual RR/T errors rather than assigning every error a single cause. A residual can reflect model interpretation, inadequate QA, ambiguous target or an imperfect Agent reference. It does not prove a model-size ceiling. Fact completeness, qualifier/attribution retention, positions and evidence sufficiency are separate Agent assessments and provenance counts, not one pass rate. No human sign-off is claimed.

## Prospective 120-case validation and stability criteria

After the diagnostic stage completes, run **D/F/H once on all 120 original held-out inputs**; no curated diagnostic representations or target hints enter any test prompt. Candidate H is locked before diagnostics, so diagnostics cannot select/tune it. Existing development H qualification must be revalidated from the immutable S1 run. Freeze all source/config/data/reference hashes and the test split before the first new model call; bind intermediate selection/diagnostic outputs before subsequent stages. Save each completed generation and arm once, resume only by exact journal-prefix replay, and preserve all failures. Large artifacts stay on E:.

Primary comparison is H−D; H−F is secondary. Accuracy includes abstentions/invalid outputs as wrong. Strict FNR = Supported / gold Refuted; inclusive missed = all non-Refuted / gold Refuted; FPR = Refuted / gold Supported. All risks retain separate denominators (60 each on the full test). Report 10,000-repetition class-stratified paired bootstrap, seed 42, discordant correctness counts, coverage, parse/truncation failures, final-label log probability, token/call/time/memory costs.

Before outputs, divide each gold class into two groups of 30 by SHA256 of `minifact-h-validation-v1|42|<label>|<id>`; combine corresponding groups into two balanced halves of 60. These are consistency checks within one test cohort, **not two independent external replications**. Report their separate counts even when they disagree.

Evidence of stable gain in this study requires all of: full-test accuracy gain >=5 percentage points, paired 95% lower bound >0, each of strict FNR/inclusive missed/FPR no higher than D, and strictly positive accuracy gain in each predefined half. Report every component. Failure to meet them means stable gain has not been established; distinguish a negative point estimate, a risk tradeoff and statistical uncertainty. Do not turn an inconclusive result into proof of no effect.

Report the original absolute classification targets separately: accuracy >=80%, strict FNR <=10%, inclusive missed <=15%, FPR <=25%, inclusive missed and FPR increases <=2 points versus D. Passing the study's stability checks alone is not comprehensive method acceptance. The old-60 candidate semantic regression and original human semantic acceptance are outside this bounded classification/diagnostic study and remain unclaimed. No default-method upgrade or merge follows automatically.

After the one test run, mark the 120 cases as exposed for future development decisions. Do not rerun/tune to pass. Publish the result even if H fails; preserve original labels, protocols and history. Update the existing PR with project code, compact results, Agent provenance, audits and an explicit route recommendation; exclude private/shared documents, identity files, large raw traces and model weights.
