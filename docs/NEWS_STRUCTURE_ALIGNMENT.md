# Extraction alignment and failure scoring

Prepared before either development interface finishes. Review the complete
registered corpus; never pick only successful model outputs. References and
candidate structures are both visible to the same Agent. This is a nonblind
exploratory alignment, not independent human semantic gold. Original human
confirmation of EB12/29 relations does not confirm this new structural matching.

Match each reference typed constraint at most once to a generated fact with
the same core entity/event and value/proposition. Separately mark preserved
comparison, unit, time, location, attribution and calculation qualifiers. Missed
facts retain all their qualifiers in the denominator. Report fully faithful
matches too. Numbers, entities or core events that are wrong do not count as
matched facts. Review every unmatched generated fact as unsupported/wrong,
duplicate, valid extra exposing a reference gap, or irrelevant true evidence.
Do not automatically call every extra evidence fact a hallucination.

Typed rows are not automatically independent claims. Analysis-only grouping keeps
launch date/place, allowance newness, before/after/change amounts, and rearrangement
purpose with their underlying events. Development has 22 claim constraints but
17 draft independent fact groups. Identify a group's core event separately from
preserving all its constraints. Modifier-row values also enter qualifier scoring.
A single richer generated record may match multiple constraints of the SAME group
only with an explicit composite-match rationale; never count it as several events.
Validation groupings are drafted before its model outputs. These semantic choices
remain subject to human review, and are never supplied to the model or router.

Invalid JSON, invalid full schema/citations, and truncated output yield zero
accepted usable facts for that packet. Keep raw text for error analysis; do not
silently repair it into an accepted candidate. Valid structure with ambiguity or
conflict can still have correct extracted facts, even if it requires review.
The calculation engine's citation checks certify literal locations, not semantic
interpretation. Keep accepted span counts alongside rejected packet counts.

The initial v1 summary code groups all null relations under the action label
needs_review. That coarse action summary cannot credit a JSON failure as detection
of an ambiguous-reference case. Preserve the original summary, and use the
separate corrected projection for all comparison/selection/delivery: execution
failure is its own outcome, distinct from justified semantic review. This correction
is defined before full development results and does not change any prediction.

Pilot gates remain separate: claim fact coverage >=90%, qualifier retention >=95%,
accepted literal spans 100%, no unsupported numerical facts, and nonzero correctly
routed natural packets. Draft agreement cannot establish the existing formal
news/production acceptance gates. Review facts/notes can later be independently
confirmed or corrected without overwriting the original Agent alignment.
