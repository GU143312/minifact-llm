# Runtime-ceiling correction, before development outcomes

2026-12-02. Initial run `news_structure_dev_20261202` failed at the first extraction
audit: `Extraction generation params differ`. The inherited backend uses
`min(config.max_new_tokens, call.max_new_tokens)`. The selected baseline config had
ceiling 16, so an extraction request for 2048 was actually capped at 16.

Keep the original registration, sources, failure and saved first direct call. The
failed extraction was rejected before the old runner wrote its journal; its exact
raw output was not persisted and is NOT presented as audited evidence. No complete
development case result or accuracy metric existed. This is an implementation
correction to the already declared cap, not selection on development correctness.

The amended runner loads a runtime ceiling of 2048, while every direct decision
explicitly requests and audits cap16. Extraction explicitly requests and audits
cap2048. Check both actual parameter records on neutral unrelated text before the
12-case run. Input, prompt, references, model revision, BF16, eager and greedy stay
identical. Persist each future call BEFORE audit so an audit failure retains raw
evidence. Full rerun goes to a new directory; the first attempt is not overwritten.
