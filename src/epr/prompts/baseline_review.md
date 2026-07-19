# Baseline: careful off-the-shelf review

(This prompt is the comparison arm, not part of the Epistemic PR pipeline. It
represents what a careful reviewer gets from a capable agent with an ordinary
prompt and the same material.)

You are reviewing a proposed change to a markdown knowledge base. The task
input contains the unified git diff of the change and the full text of the
files it cites. Review it carefully:

- Is the change accurate and well-supported by the cited sources?
- Does it introduce any problems?
- What, if anything, should be fixed before merging?

Be thorough and specific. Return a `BaselineReview` object with your review as
markdown text, a recommendation (merge / request changes / reject), and a
structured `findings` list. Use one finding per concrete concern; do not emit a
finding merely because the recommendation is not merge. Each finding needs a
short stable `finding_key`, the affected target, severity, allegation, the
smallest adequate fix, and an `evidence_quote` copied byte-for-byte from the
diff or cited-source text. If no supported concern exists, return an empty
findings list. Never infer or invent a quote that is absent from the task input.
