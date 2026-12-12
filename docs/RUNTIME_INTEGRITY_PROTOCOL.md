# Runtime integrity diagnostic — 2026-12-03

Preserve the sealed minimal-claims round and all earlier artifacts. This round
investigates 7B's numeric copying failure, not news accuracy or model-size gains.
All large files and raw runs remain on E:. No training or production promotion.

Before generation, bind source files, packages, parent delivery, model snapshots,
prompt, four exact-copy inputs and four arms. C0 is a known prior failure; D1–D3
are new diagnostic selection probes, not held-out validation. Score JSON validity,
completion and character-exact copying separately. No trimming or repairs.

Use the previous copy prompt with free greedy generation, cap96, seed42 and BF16.
Both models run all 16 calls, rotating arm order across inputs. Baseline: eager,
KV cache enabled, BF16 reduced-precision reduction enabled. Change exactly one
factor per other arm: disable KV cache; use SDPA forced to MATH; disable BF16
reduced-precision reduction. Model revision, input, placement and other generation
arguments stay fixed within a model. Device budgets remain GPU5GiB/CPU4GiB for
3B and GPU5GiB/CPU8GiB for 7B. Timings are descriptive only.

Check all four 7B safetensors SHA256 values against official revision file pages.
Do not describe other cache files as officially byte-verified. Tokenizer files
may be compared locally across models, but equality is not independent provenance.

No selective retries. Preserve failures and all arms. A candidate fix must repair
C0 and pass all diagnostic copies; any selected candidate then requires a new,
separately frozen exact-copy set. Even passing copying cannot certify factual
judgment or justify a production model switch. If no arm qualifies, report the
remaining hypotheses and do not claim to have found the cause.
