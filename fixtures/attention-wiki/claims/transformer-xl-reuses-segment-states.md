---
id: transformer-xl-reuses-segment-states
statement: "Transformer-XL extends usable attention context by caching previous-segment hidden states as memory for later segments."
topic: positional/context-extension
status: established
tags: [transformer-xl, recurrence, context-extension, long-context]
evidence:
  - source: arxiv:1901.02860
    stance: supports
    quote: "the hidden state sequence computed for the previous segment is fixed and cached"
    note: "Section 3.2 describes stop-gradient state reuse from the previous segment."
  - source: arxiv:1901.02860
    stance: supports
    quote: "the effective context being utilized can go way beyond just two segments"
    note: "The recurrence is applied across consecutive corpus segments, increasing effective context."
resolution:
  state: resolved
  summary: >
    Transformer-XL's segment-level recurrence is explicitly designed to let a
    Transformer language model use hidden states from previous segments as
    memory. This extends the information available to attention beyond a single
    fixed segment, while retaining truncated training through stop-gradient
    memory.
  open_questions:
    - "How should Transformer-XL-style recurrent memory be compared with modern KV-cache reuse in decoder-only LLM serving?"
    - "Which later long-context evaluations separate recurrence benefits from retrieval-position biases such as lost-in-the-middle?"
  would_resolve: "Later sources that evaluate recurrent memory, KV cache policies, and long-context retrieval under matched model and context budgets."
related: []
---

## Discussion

The claim is about the architecture, not about all long-context behavior. The
paper's recurrence mechanism gives attention access to cached hidden states from
earlier segments. Its relative positional formulation is the companion mechanism
that keeps those reused states distinguishable by distance rather than by reused
absolute segment positions.
