---
id: lost-in-the-middle-position-bias
statement: "Long-context language models can use relevant information less reliably when it appears in the middle of the prompt than near the beginning or end."
topic: phenomena/lost-in-the-middle
status: established
tags: [long-context, retrieval, position-bias, evaluation]
evidence:
  - source: arxiv:2307.03172
    stance: supports
    quote: "performance is often highest when relevant information occurs at the beginning or end"
    note: "The abstract summarizes the recurring primacy/recency pattern."
  - source: arxiv:2307.03172
    stance: supports
    quote: "significantly degrades when models must access relevant information in the middle"
    note: "The paper reports this trend in multi-document QA and key-value retrieval."
resolution:
  state: resolved
  summary: >
    Lost-in-the-middle behavior is a position-dependent degradation observed in
    long-context evaluations. In the Liu et al. experiments, several models used
    answer-bearing context more reliably near the prompt boundaries than in the
    middle, even when the relevant content was inside the nominal context
    window.
  open_questions:
    - "Which architectural changes, training objectives, or serving-time retrieval orderings most reliably reduce middle-position degradation?"
    - "How much of the effect remains in later long-context models under matched prompts, context lengths, and retrieval difficulty?"
  would_resolve: "Controlled evaluations showing flat performance across answer positions for comparable long-context QA and retrieval tasks."
related: []
---

## Discussion

The claim is about usable context rather than advertised context length. A model
may accept a long prompt while still assigning disproportionate practical value
to information near the beginning or end. This matters for retrieval-augmented
generation because simply adding more retrieved documents can push useful
evidence into weaker positions.
